from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.db.models import F
from rest_framework import serializers

from catalog.models import Product
from catalog.serializers import ProductListSerializer
from vendors.models import Vendor

from .models import Cart, CartItem, Order, OrderItem


class CartItemSerializer(serializers.ModelSerializer):
    product_detail = ProductListSerializer(source="product", read_only=True)
    line_total = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = CartItem
        fields = ["id", "product", "product_detail", "quantity", "line_total", "added_at"]
        read_only_fields = ["id", "added_at"]

    def validate(self, attrs):
        product = attrs.get("product") or getattr(self.instance, "product", None)
        quantity = attrs.get("quantity", getattr(self.instance, "quantity", 1))
        if product and product.vendor.status != Vendor.Status.APPROVED:
            raise serializers.ValidationError(
                {"product": "This shop is not currently selling."}
            )
        if product and quantity > product.stock:
            raise serializers.ValidationError(
                {"quantity": "Only %d left in stock." % product.stock}
            )
        return attrs


def compute_totals(subtotal):
    """Single source of truth for shipping/tax/total, used by cart and checkout alike."""
    subtotal = Decimal(subtotal or 0)
    shipping = (
        Decimal("0.00")
        if subtotal == 0 or subtotal >= Decimal(str(settings.FREE_SHIPPING_THRESHOLD))
        else Decimal(str(settings.SHIPPING_FLAT_RATE))
    )
    tax = (subtotal * Decimal(str(settings.TAX_RATE)) / Decimal("100")).quantize(Decimal("0.01"))
    return {
        "subtotal": str(subtotal.quantize(Decimal("0.01"))),
        "shipping_fee": str(shipping.quantize(Decimal("0.01"))),
        "tax": str(tax),
        "total": str((subtotal + shipping + tax).quantize(Decimal("0.01"))),
        "free_shipping_threshold": str(settings.FREE_SHIPPING_THRESHOLD),
    }


class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    subtotal = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    item_count = serializers.IntegerField(read_only=True)
    totals = serializers.SerializerMethodField()

    class Meta:
        model = Cart
        fields = ["id", "items", "subtotal", "item_count", "totals", "updated_at"]

    def get_totals(self, obj):
        return compute_totals(obj.subtotal)


class OrderItemSerializer(serializers.ModelSerializer):
    vendor_name = serializers.CharField(source="vendor.shop_name", read_only=True)
    vendor_slug = serializers.CharField(source="vendor.slug", read_only=True)
    product_slug = serializers.CharField(source="product.slug", read_only=True)
    line_total = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = OrderItem
        fields = [
            "id", "product", "product_slug", "title", "image_url", "unit_price",
            "quantity", "line_total", "status", "vendor", "vendor_name", "vendor_slug",
        ]


class VendorOrderItemSerializer(OrderItemSerializer):
    """Vendor-facing line: adds the money split and who to ship to."""

    order_number = serializers.CharField(source="order.order_number", read_only=True)
    order_status = serializers.CharField(source="order.status", read_only=True)
    placed_at = serializers.DateTimeField(source="order.created_at", read_only=True)
    customer_name = serializers.CharField(source="order.ship_full_name", read_only=True)
    ship_to = serializers.CharField(source="order.ship_address_line", read_only=True)

    class Meta(OrderItemSerializer.Meta):
        fields = OrderItemSerializer.Meta.fields + [
            "order", "order_number", "order_status", "placed_at",
            "customer_name", "ship_to", "commission_rate",
            "commission_amount", "vendor_earning",
        ]


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    item_count = serializers.IntegerField(read_only=True)
    ship_address_line = serializers.CharField(read_only=True)
    customer_email = serializers.EmailField(source="user.email", read_only=True)

    class Meta:
        model = Order
        fields = [
            "id", "order_number", "status", "payment_status", "payment_method",
            "subtotal", "shipping_fee", "tax", "total", "items", "item_count",
            "ship_full_name", "ship_phone", "ship_line1", "ship_line2", "ship_city",
            "ship_state", "ship_postal_code", "ship_country", "ship_address_line",
            "note", "customer_email", "created_at", "updated_at",
        ]


class CheckoutSerializer(serializers.Serializer):
    """Turns the cart of the signed-in user into an order, splitting each line by vendor."""

    address_id = serializers.IntegerField(required=False)
    ship_full_name = serializers.CharField(max_length=120, required=False)
    ship_phone = serializers.CharField(max_length=20, required=False)
    ship_line1 = serializers.CharField(max_length=200, required=False)
    ship_line2 = serializers.CharField(max_length=200, required=False, allow_blank=True)
    ship_city = serializers.CharField(max_length=80, required=False)
    ship_state = serializers.CharField(max_length=80, required=False)
    ship_postal_code = serializers.CharField(max_length=12, required=False)
    ship_country = serializers.CharField(max_length=80, required=False, default="India")
    payment_method = serializers.ChoiceField(
        choices=["COD", "CARD", "UPI", "NETBANKING"], default="COD"
    )
    note = serializers.CharField(max_length=255, required=False, allow_blank=True)

    REQUIRED_ADDRESS_FIELDS = [
        "ship_full_name", "ship_phone", "ship_line1",
        "ship_city", "ship_state", "ship_postal_code",
    ]

    def validate(self, attrs):
        request = self.context["request"]
        cart = getattr(request.user, "cart", None)
        if cart is None or not cart.items.exists():
            raise serializers.ValidationError({"cart": "Your cart is empty."})

        # Resolve the shipping address: either a saved one, or inline fields.
        if attrs.get("address_id"):
            address = request.user.addresses.filter(id=attrs["address_id"]).first()
            if not address:
                raise serializers.ValidationError({"address_id": "Address not found."})
            attrs.update(
                ship_full_name=address.full_name,
                ship_phone=address.phone,
                ship_line1=address.line1,
                ship_line2=address.line2,
                ship_city=address.city,
                ship_state=address.state,
                ship_postal_code=address.postal_code,
                ship_country=address.country,
            )
        else:
            missing = [f for f in self.REQUIRED_ADDRESS_FIELDS if not attrs.get(f)]
            if missing:
                raise serializers.ValidationError(
                    {f: "This field is required." for f in missing}
                )

        # Stock check before we touch anything.
        for item in cart.items.select_related("product", "product__vendor"):
            if not item.product.is_active or item.product.status != "PUBLISHED":
                raise serializers.ValidationError(
                    {"cart": "%s is no longer available." % item.product.title}
                )
            if item.product.vendor.status != Vendor.Status.APPROVED:
                raise serializers.ValidationError(
                    {"cart": "%s is from a shop that is no longer active."
                             % item.product.title}
                )
            if item.quantity > item.product.stock:
                raise serializers.ValidationError(
                    {"cart": "%s only has %d left." % (item.product.title, item.product.stock)}
                )
        attrs["_cart"] = cart
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        request = self.context["request"]
        cart = validated_data.pop("_cart")
        validated_data.pop("address_id", None)
        method = validated_data.get("payment_method", "COD")

        items = list(cart.items.select_related("product", "product__vendor"))
        subtotal = sum((i.line_total for i in items), Decimal("0.00"))
        totals = compute_totals(subtotal)

        order = Order.objects.create(
            user=request.user,
            subtotal=Decimal(totals["subtotal"]),
            shipping_fee=Decimal(totals["shipping_fee"]),
            tax=Decimal(totals["tax"]),
            total=Decimal(totals["total"]),
            payment_method=method,
            note=validated_data.get("note", ""),
            status=Order.Status.CONFIRMED,
            payment_status=(
                Order.PaymentStatus.UNPAID if method == "COD" else Order.PaymentStatus.PAID
            ),
            ship_full_name=validated_data["ship_full_name"],
            ship_phone=validated_data["ship_phone"],
            ship_line1=validated_data["ship_line1"],
            ship_line2=validated_data.get("ship_line2", ""),
            ship_city=validated_data["ship_city"],
            ship_state=validated_data["ship_state"],
            ship_postal_code=validated_data["ship_postal_code"],
            ship_country=validated_data.get("ship_country", "India"),
        )

        # Two lines from the same shop each carry their own Vendor instance, so
        # incrementing and saving per line would let the second write clobber the
        # first. Total the earnings per vendor and apply one F() update each.
        earnings = {}

        for item in items:
            product, vendor = item.product, item.product.vendor
            line = OrderItem(
                order=order,
                product=product,
                vendor=vendor,
                title=product.title,
                image_url=product.image_display or "",
                unit_price=product.price,
                quantity=item.quantity,
                commission_rate=vendor.commission_rate,
                status=Order.Status.CONFIRMED,
            )
            line.compute_split()
            line.save()

            Product.objects.filter(pk=product.pk).update(
                stock=F("stock") - item.quantity,
                sold_count=F("sold_count") + item.quantity,
            )
            earnings[vendor.pk] = earnings.get(vendor.pk, Decimal("0.00")) + line.vendor_earning

        for vendor_id, amount in earnings.items():
            Vendor.objects.filter(pk=vendor_id).update(
                total_sales=F("total_sales") + amount
            )

        cart.items.all().delete()
        return order

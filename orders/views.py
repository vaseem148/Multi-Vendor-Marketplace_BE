from django.db.models import Sum
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.money import money
from core.permissions import IsAdmin, IsVendor

from .models import Cart, CartItem, Order, OrderItem
from .services import cancel_order, cancel_order_line
from .serializers import (
    CartItemSerializer,
    CartSerializer,
    CheckoutSerializer,
    OrderSerializer,
    VendorOrderItemSerializer,
)


def get_or_create_cart(user):
    cart, _ = Cart.objects.get_or_create(user=user)
    return cart


class CartView(APIView):
    """The whole cart in one call — items plus computed totals."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        cart = get_or_create_cart(request.user)
        return Response(CartSerializer(cart, context={"request": request}).data)

    def delete(self, request):
        get_or_create_cart(request.user).items.all().delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class CartItemViewSet(viewsets.ModelViewSet):
    serializer_class = CartItemSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        return CartItem.objects.filter(cart__user=self.request.user).select_related(
            "product", "product__vendor", "product__category"
        )

    def create(self, request, *args, **kwargs):
        """Adding a product already in the cart bumps its quantity instead of erroring."""
        cart = get_or_create_cart(request.user)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        product = serializer.validated_data["product"]
        quantity = serializer.validated_data.get("quantity", 1)

        item = CartItem.objects.filter(cart=cart, product=product).first()
        if item:
            new_quantity = item.quantity + quantity
            if new_quantity > product.stock:
                raise ValidationError({"quantity": "Only %d left in stock." % product.stock})
            item.quantity = new_quantity
            item.save(update_fields=["quantity"])
        else:
            item = CartItem.objects.create(cart=cart, product=product, quantity=quantity)

        return Response(
            CartSerializer(cart, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        super().update(request, *args, **kwargs)
        cart = get_or_create_cart(request.user)
        return Response(CartSerializer(cart, context={"request": request}).data)

    def partial_update(self, request, *args, **kwargs):
        return self.update(request, *args, partial=True, **kwargs)

    def destroy(self, request, *args, **kwargs):
        super().destroy(request, *args, **kwargs)
        cart = get_or_create_cart(request.user)
        return Response(CartSerializer(cart, context={"request": request}).data)


class CheckoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = CheckoutSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        order = serializer.save()
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


class OrderViewSet(viewsets.ReadOnlyModelViewSet):
    """Order history for the signed-in customer."""

    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]
    lookup_field = "order_number"
    filterset_fields = ["status", "payment_status"]
    ordering = ["-created_at"]

    def get_queryset(self):
        return (
            Order.objects.filter(user=self.request.user)
            .prefetch_related("items", "items__vendor", "items__product")
        )

    @action(detail=True, methods=["post"])
    def cancel(self, request, order_number=None):
        order = self.get_object()
        if order.status in (Order.Status.SHIPPED, Order.Status.DELIVERED, Order.Status.CANCELLED):
            raise ValidationError({"detail": "This order can no longer be cancelled."})

        cancel_order(order)
        order.refresh_from_db()
        return Response(OrderSerializer(order).data)


class VendorOrderViewSet(viewsets.ReadOnlyModelViewSet):
    """Vendor-facing order lines — a vendor only ever sees their own lines."""

    serializer_class = VendorOrderItemSerializer
    permission_classes = [IsVendor]
    filterset_fields = ["status", "order__payment_status"]
    search_fields = ["order__order_number", "title", "order__ship_full_name"]
    ordering_fields = ["order__created_at", "quantity", "vendor_earning"]
    ordering = ["-order__created_at"]

    def get_queryset(self):
        return OrderItem.objects.filter(vendor=self.request.user.vendor).select_related(
            "order", "product", "vendor"
        )

    @action(detail=True, methods=["post"])
    def set_status(self, request, pk=None):
        line = self.get_object()
        new_status = request.data.get("status")
        if new_status not in Order.Status.values:
            raise ValidationError({"status": "Unknown status."})
        if line.status == Order.Status.CANCELLED:
            raise ValidationError({"status": "A cancelled line cannot be re-opened."})

        if new_status == Order.Status.CANCELLED:
            # Goes through the service so stock and earnings are unwound too.
            cancel_order_line(line)
        else:
            line.status = new_status
            line.save(update_fields=["status"])

        self._sync_parent_order(line.order)
        line.refresh_from_db()
        return Response(self.get_serializer(line).data)

    @staticmethod
    def _sync_parent_order(order):
        """Roll the per-vendor line statuses up into one order-level status."""
        statuses = set(order.items.values_list("status", flat=True))
        if not statuses:
            return
        if statuses == {Order.Status.CANCELLED}:
            rolled = Order.Status.CANCELLED
        elif statuses <= {Order.Status.DELIVERED, Order.Status.CANCELLED}:
            rolled = Order.Status.DELIVERED
        elif Order.Status.SHIPPED in statuses:
            rolled = Order.Status.SHIPPED
        elif Order.Status.PROCESSING in statuses:
            rolled = Order.Status.PROCESSING
        else:
            rolled = Order.Status.CONFIRMED
        if order.status != rolled:
            order.status = rolled
            order.save(update_fields=["status"])


class VendorEarningsView(APIView):
    """Earnings breakdown for the vendor payouts screen."""

    permission_classes = [IsVendor]

    def get(self, request):
        lines = OrderItem.objects.filter(vendor=request.user.vendor).exclude(
            status=Order.Status.CANCELLED
        )
        totals = lines.aggregate(
            gross=Sum("vendor_earning"), fees=Sum("commission_amount"), units=Sum("quantity")
        )
        settled = lines.filter(status=Order.Status.DELIVERED).aggregate(
            n=Sum("vendor_earning")
        )["n"] or 0

        by_month = {}
        for line in lines.select_related("order"):
            key = line.order.created_at.strftime("%Y-%m")
            by_month[key] = by_month.get(key, 0) + float(line.vendor_earning)

        return Response(
            {
                "earnings_total": money(totals["gross"]),
                "commission_paid": money(totals["fees"]),
                "units_sold": totals["units"] or 0,
                "settled": money(settled),
                "pending": money((totals["gross"] or 0) - settled),
                "by_month": [
                    {"month": m, "amount": round(v, 2)} for m, v in sorted(by_month.items())
                ],
            }
        )


class AdminOrderViewSet(viewsets.ReadOnlyModelViewSet):
    """Every order on the marketplace, for admin support."""

    serializer_class = OrderSerializer
    permission_classes = [IsAdmin]
    lookup_field = "order_number"
    filterset_fields = ["status", "payment_status", "payment_method"]
    search_fields = ["order_number", "user__email", "ship_full_name"]
    ordering_fields = ["created_at", "total"]
    ordering = ["-created_at"]

    def get_queryset(self):
        return Order.objects.select_related("user").prefetch_related("items", "items__vendor")

    @action(detail=True, methods=["post"])
    def set_status(self, request, order_number=None):
        order = self.get_object()
        new_status = request.data.get("status")
        if new_status not in Order.Status.values:
            raise ValidationError({"status": "Unknown status."})
        if order.status == Order.Status.CANCELLED:
            raise ValidationError({"status": "A cancelled order cannot be re-opened."})

        if new_status == Order.Status.CANCELLED:
            cancel_order(order)
        else:
            order.status = new_status
            order.items.update(status=new_status)
            order.save(update_fields=["status"])

        order.refresh_from_db()
        return Response(OrderSerializer(order).data)

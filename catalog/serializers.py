from rest_framework import serializers

from vendors.serializers import VendorListSerializer

from .models import Category, Product, ProductImage, Wishlist


class CategorySerializer(serializers.ModelSerializer):
    product_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Category
        fields = [
            "id", "name", "slug", "description", "parent",
            "image_url", "icon", "is_active", "sort_order", "product_count",
        ]


class ProductImageSerializer(serializers.ModelSerializer):
    image_display = serializers.CharField(read_only=True)

    class Meta:
        model = ProductImage
        fields = ["id", "image", "image_url", "image_display", "alt", "sort_order"]


class ProductListSerializer(serializers.ModelSerializer):
    image_display = serializers.CharField(read_only=True)
    discount_percent = serializers.IntegerField(read_only=True)
    in_stock = serializers.BooleanField(read_only=True)
    vendor_name = serializers.CharField(source="vendor.shop_name", read_only=True)
    vendor_slug = serializers.CharField(source="vendor.slug", read_only=True)
    category_name = serializers.CharField(source="category.name", read_only=True)
    category_slug = serializers.CharField(source="category.slug", read_only=True)

    class Meta:
        model = Product
        fields = [
            "id", "title", "slug", "short_description", "brand", "price",
            "compare_at_price", "discount_percent", "stock", "in_stock",
            "image_display", "is_featured", "rating_avg", "rating_count",
            "sold_count", "vendor", "vendor_name", "vendor_slug",
            "category", "category_name", "category_slug", "created_at",
        ]


class ProductDetailSerializer(ProductListSerializer):
    vendor_detail = VendorListSerializer(source="vendor", read_only=True)
    images = ProductImageSerializer(many=True, read_only=True)
    is_wishlisted = serializers.SerializerMethodField()

    class Meta(ProductListSerializer.Meta):
        fields = ProductListSerializer.Meta.fields + [
            "description", "sku", "status", "is_active", "image_url",
            "view_count", "images", "vendor_detail", "is_wishlisted", "updated_at",
        ]

    def get_is_wishlisted(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return False
        return Wishlist.objects.filter(user=request.user, product=obj).exists()


class ProductWriteSerializer(serializers.ModelSerializer):
    """Used by the vendor dashboard. Vendor is set from the request, never the payload."""

    class Meta:
        model = Product
        fields = [
            "id", "title", "short_description", "description", "brand", "sku",
            "category", "price", "compare_at_price", "stock",
            "image", "image_url", "status", "is_active", "is_featured",
        ]
        # is_featured drives the homepage carousel — only an admin may set it,
        # via AdminProductViewSet.toggle_featured.
        read_only_fields = ["id", "is_featured"]

    def validate(self, attrs):
        price = attrs.get("price", getattr(self.instance, "price", None))
        compare = attrs.get("compare_at_price", getattr(self.instance, "compare_at_price", None))
        if price is not None and compare and compare <= price:
            raise serializers.ValidationError(
                {"compare_at_price": "Compare-at price must be higher than the selling price."}
            )
        return attrs


class WishlistSerializer(serializers.ModelSerializer):
    product_detail = ProductListSerializer(source="product", read_only=True)

    class Meta:
        model = Wishlist
        fields = ["id", "product", "product_detail", "created_at"]
        read_only_fields = ["id", "created_at"]


class AdminProductWriteSerializer(ProductWriteSerializer):
    """Admin product editing — may also set the featured flag."""

    class Meta(ProductWriteSerializer.Meta):
        read_only_fields = ["id"]

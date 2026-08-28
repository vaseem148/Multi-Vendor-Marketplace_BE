from rest_framework import serializers

from accounts.serializers import UserSerializer

from .models import Vendor


class VendorListSerializer(serializers.ModelSerializer):
    logo_display = serializers.CharField(read_only=True)
    banner_display = serializers.CharField(read_only=True)
    product_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Vendor
        fields = [
            "id", "shop_name", "slug", "tagline", "logo_display", "banner_display",
            "city", "state", "rating_avg", "rating_count", "product_count", "status",
        ]


class VendorDetailSerializer(VendorListSerializer):
    owner = UserSerializer(source="user", read_only=True)

    class Meta(VendorListSerializer.Meta):
        fields = VendorListSerializer.Meta.fields + [
            "description", "contact_email", "contact_phone",
            "commission_rate", "total_sales", "owner", "created_at",
        ]


class VendorApplySerializer(serializers.ModelSerializer):
    """Payload a signed-in customer submits to open a shop."""

    class Meta:
        model = Vendor
        fields = [
            "shop_name", "tagline", "description", "logo_url", "banner_url",
            "contact_email", "contact_phone", "city", "state",
        ]

    def validate_shop_name(self, value):
        if Vendor.objects.filter(shop_name__iexact=value).exists():
            raise serializers.ValidationError("That shop name is taken.")
        return value


class VendorUpdateSerializer(serializers.ModelSerializer):
    """What a vendor may edit about their own shop."""

    class Meta:
        model = Vendor
        fields = [
            "shop_name", "tagline", "description", "logo", "logo_url",
            "banner", "banner_url", "contact_email", "contact_phone", "city", "state",
        ]


class VendorAdminSerializer(serializers.ModelSerializer):
    """Admin-side view — exposes the moderation and commission levers."""

    owner_email = serializers.EmailField(source="user.email", read_only=True)
    product_count = serializers.IntegerField(source="live_product_count", read_only=True)

    class Meta:
        model = Vendor
        fields = [
            "id", "shop_name", "slug", "owner_email", "status", "rejection_reason",
            "commission_rate", "total_sales", "product_count", "city", "state",
            "contact_email", "contact_phone", "created_at",
        ]
        read_only_fields = ["id", "slug", "owner_email", "total_sales", "created_at"]

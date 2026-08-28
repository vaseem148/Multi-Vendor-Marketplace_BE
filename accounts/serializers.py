from django.contrib.auth import password_validation
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import Address, User


class UserSerializer(serializers.ModelSerializer):
    display_name = serializers.CharField(read_only=True)
    initials = serializers.CharField(read_only=True)
    vendor_id = serializers.SerializerMethodField()
    vendor_status = serializers.SerializerMethodField()
    vendor_slug = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id", "email", "full_name", "display_name", "initials", "role",
            "phone", "avatar", "is_staff", "created_at",
            "vendor_id", "vendor_status", "vendor_slug",
        ]
        read_only_fields = ["id", "email", "role", "is_staff", "created_at"]

    def get_vendor_id(self, obj):
        v = getattr(obj, "vendor", None)
        return v.id if v else None

    def get_vendor_status(self, obj):
        v = getattr(obj, "vendor", None)
        return v.status if v else None

    def get_vendor_slug(self, obj):
        v = getattr(obj, "vendor", None)
        return v.slug if v else None


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8, style={"input_type": "password"})
    password2 = serializers.CharField(write_only=True, style={"input_type": "password"})

    class Meta:
        model = User
        fields = ["email", "full_name", "phone", "password", "password2"]

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value.lower()

    def validate(self, attrs):
        if attrs["password"] != attrs.pop("password2"):
            raise serializers.ValidationError({"password2": "Passwords do not match."})
        password_validation.validate_password(attrs["password"])
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=8)

    def validate_old_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def validate_new_password(self, value):
        password_validation.validate_password(value, self.context["request"].user)
        return value


class MVMTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Returns the user payload alongside the token pair so the SPA can hydrate in one call."""

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["role"] = user.role
        token["email"] = user.email
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        data["user"] = UserSerializer(self.user).data
        return data


class AddressSerializer(serializers.ModelSerializer):
    one_line = serializers.CharField(read_only=True)

    class Meta:
        model = Address
        fields = [
            "id", "label", "full_name", "phone", "line1", "line2", "city",
            "state", "postal_code", "country", "is_default", "one_line", "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class AdminUserSerializer(serializers.ModelSerializer):
    """Admin-side customer row with lifetime order figures."""

    orders_count = serializers.IntegerField(read_only=True)
    total_spent = serializers.SerializerMethodField()
    shop_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id", "email", "full_name", "display_name", "initials", "role",
            "phone", "is_active", "orders_count", "total_spent", "shop_name", "created_at",
        ]

    def get_total_spent(self, obj):
        from core.money import money

        return money(getattr(obj, "total_spent", 0))

    def get_shop_name(self, obj):
        v = getattr(obj, "vendor", None)
        return v.shop_name if v else None

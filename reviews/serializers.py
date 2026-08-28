from rest_framework import serializers

from orders.models import OrderItem

from .models import Review


class ReviewSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source="user.display_name", read_only=True)
    user_initials = serializers.CharField(source="user.initials", read_only=True)
    product_title = serializers.CharField(source="product.title", read_only=True)

    class Meta:
        model = Review
        fields = [
            "id", "product", "product_title", "rating", "title", "comment",
            "is_verified_purchase", "user", "user_name", "user_initials",
            "created_at", "updated_at",
        ]
        read_only_fields = ["id", "user", "is_verified_purchase", "created_at", "updated_at"]

    def validate(self, attrs):
        request = self.context["request"]
        product = attrs.get("product") or getattr(self.instance, "product", None)
        if self.instance is None and Review.objects.filter(
            product=product, user=request.user
        ).exists():
            raise serializers.ValidationError(
                {"product": "You have already reviewed this product."}
            )
        return attrs

    def create(self, validated_data):
        request = self.context["request"]
        product = validated_data["product"]
        validated_data["is_verified_purchase"] = OrderItem.objects.filter(
            order__user=request.user, product=product
        ).exists()
        return Review.objects.create(user=request.user, **validated_data)

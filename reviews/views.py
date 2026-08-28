from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticatedOrReadOnly

from core.permissions import IsOwnerOrReadOnly

from .models import Review
from .serializers import ReviewSerializer


class ReviewViewSet(viewsets.ModelViewSet):
    """Product reviews. Anyone can read; only the author can edit their own."""

    serializer_class = ReviewSerializer
    permission_classes = [IsAuthenticatedOrReadOnly, IsOwnerOrReadOnly]
    filterset_fields = ["product", "rating", "is_verified_purchase"]
    ordering_fields = ["created_at", "rating"]
    ordering = ["-created_at"]

    def get_queryset(self):
        qs = Review.objects.select_related("user", "product")
        product_slug = self.request.query_params.get("product_slug")
        if product_slug:
            qs = qs.filter(product__slug=product_slug)
        if self.request.query_params.get("mine") and self.request.user.is_authenticated:
            qs = qs.filter(user=self.request.user)
        return qs

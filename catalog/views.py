from django.db.models import Count, F, Q
from django.shortcuts import get_object_or_404
from django_filters import rest_framework as filters
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from core.permissions import IsAdmin, IsVendor, IsVendorOwnerOrReadOnly
from vendors.models import Vendor

from .models import Category, Product, ProductImage, Wishlist
from .serializers import (
    AdminProductWriteSerializer,
    CategorySerializer,
    ProductDetailSerializer,
    ProductListSerializer,
    ProductWriteSerializer,
    WishlistSerializer,
)


class ProductFilter(filters.FilterSet):
    """Storefront filters: price band, category/vendor slug, rating, stock, discount."""

    min_price = filters.NumberFilter(field_name="price", lookup_expr="gte")
    max_price = filters.NumberFilter(field_name="price", lookup_expr="lte")
    category = filters.CharFilter(field_name="category__slug", lookup_expr="iexact")
    vendor = filters.CharFilter(field_name="vendor__slug", lookup_expr="iexact")
    brand = filters.CharFilter(field_name="brand", lookup_expr="iexact")
    min_rating = filters.NumberFilter(field_name="rating_avg", lookup_expr="gte")
    in_stock = filters.BooleanFilter(method="filter_in_stock")
    on_sale = filters.BooleanFilter(method="filter_on_sale")

    class Meta:
        model = Product
        fields = ["category", "vendor", "brand", "is_featured"]

    def filter_in_stock(self, queryset, name, value):
        return queryset.filter(stock__gt=0) if value else queryset

    def filter_on_sale(self, queryset, name, value):
        if not value:
            return queryset
        return queryset.filter(
            compare_at_price__isnull=False, compare_at_price__gt=F("price")
        )


class ProductViewSet(viewsets.ReadOnlyModelViewSet):
    """Public catalog. Only live products from approved shops."""

    permission_classes = [AllowAny]
    lookup_field = "slug"
    filterset_class = ProductFilter
    search_fields = ["title", "short_description", "description", "brand", "vendor__shop_name"]
    ordering_fields = ["price", "created_at", "rating_avg", "sold_count", "title"]
    ordering = ["-created_at"]

    def get_queryset(self):
        return (
            Product.objects.filter(
                is_active=True,
                status=Product.Status.PUBLISHED,
                vendor__status=Vendor.Status.APPROVED,
            )
            .select_related("vendor", "category")
            .prefetch_related("images")
        )

    def get_serializer_class(self):
        return ProductDetailSerializer if self.action == "retrieve" else ProductListSerializer

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        Product.objects.filter(pk=instance.pk).update(view_count=F("view_count") + 1)
        return Response(self.get_serializer(instance).data)

    @action(detail=False, methods=["get"])
    def featured(self, request):
        qs = self.filter_queryset(self.get_queryset()).filter(is_featured=True)[:8]
        return Response(self.get_serializer(qs, many=True).data)

    @action(detail=False, methods=["get"])
    def trending(self, request):
        qs = self.filter_queryset(self.get_queryset()).order_by("-sold_count", "-view_count")[:8]
        return Response(self.get_serializer(qs, many=True).data)

    @action(detail=True, methods=["get"])
    def related(self, request, slug=None):
        product = self.get_object()
        qs = (
            self.get_queryset()
            .filter(Q(category=product.category) | Q(vendor=product.vendor))
            .exclude(pk=product.pk)[:8]
        )
        return Response(ProductListSerializer(qs, many=True).data)

    @action(detail=False, methods=["get"])
    def facets(self, request):
        """Brands + price bounds for the filter sidebar, scoped to the current query."""
        qs = self.filter_queryset(self.get_queryset())
        brands = (
            qs.exclude(brand="")
            .values("brand")
            .annotate(n=Count("id"))
            .order_by("-n")[:20]
        )
        prices = qs.order_by("price").values_list("price", flat=True)
        return Response(
            {
                "brands": [{"name": b["brand"], "count": b["n"]} for b in brands],
                "price_min": str(prices.first() or 0),
                "price_max": str(prices.last() or 0),
                "total": qs.count(),
            }
        )


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Category.objects.filter(is_active=True)
    serializer_class = CategorySerializer
    permission_classes = [AllowAny]
    lookup_field = "slug"
    pagination_class = None
    search_fields = ["name", "description"]


class VendorProductViewSet(viewsets.ModelViewSet):
    """The vendor dashboard CRUD. Scoped to the shop of the signed-in vendor."""

    permission_classes = [IsVendor, IsVendorOwnerOrReadOnly]
    filterset_fields = ["status", "is_active", "category", "is_featured"]
    search_fields = ["title", "sku", "brand"]
    ordering_fields = ["created_at", "price", "stock", "sold_count", "title"]
    ordering = ["-created_at"]

    def get_queryset(self):
        return (
            Product.objects.filter(vendor=self.request.user.vendor)
            .select_related("category", "vendor")
            .prefetch_related("images")
        )

    def get_serializer_class(self):
        if self.action in ("list", "retrieve"):
            return ProductDetailSerializer
        return ProductWriteSerializer

    def perform_create(self, serializer):
        serializer.save(vendor=self.request.user.vendor)

    @action(detail=True, methods=["post"])
    def add_image(self, request, pk=None):
        product = self.get_object()
        image = ProductImage.objects.create(
            product=product,
            image=request.data.get("image"),
            image_url=request.data.get("image_url", ""),
            alt=request.data.get("alt", product.title),
        )
        return Response(
            {"id": image.id, "image_display": image.image_display},
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"])
    def toggle_status(self, request, pk=None):
        product = self.get_object()
        product.status = (
            Product.Status.DRAFT
            if product.status == Product.Status.PUBLISHED
            else Product.Status.PUBLISHED
        )
        product.save(update_fields=["status"])
        return Response(ProductDetailSerializer(product, context={"request": request}).data)


class WishlistViewSet(viewsets.ModelViewSet):
    serializer_class = WishlistSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None
    http_method_names = ["get", "post", "delete"]

    def get_queryset(self):
        return Wishlist.objects.filter(user=self.request.user).select_related(
            "product", "product__vendor", "product__category"
        )

    def create(self, request, *args, **kwargs):
        # Resolve the product first — passing an unknown id straight to the ORM
        # turned a bad request into an IntegrityError 500.
        product = get_object_or_404(Product, pk=request.data.get("product"))
        entry, created = Wishlist.objects.get_or_create(user=request.user, product=product)
        return Response(
            self.get_serializer(entry).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    @action(detail=False, methods=["post"], url_path="toggle")
    def toggle(self, request):
        product = get_object_or_404(Product, pk=request.data.get("product"))
        entry = Wishlist.objects.filter(user=request.user, product=product).first()
        if entry:
            entry.delete()
            return Response({"wishlisted": False})
        Wishlist.objects.create(user=request.user, product=product)
        return Response({"wishlisted": True}, status=status.HTTP_201_CREATED)


class AdminCategoryViewSet(viewsets.ModelViewSet):
    """Admin CRUD over the category tree."""

    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [IsAdmin]
    lookup_field = "pk"
    pagination_class = None


class AdminProductViewSet(viewsets.ModelViewSet):
    """Admin oversight of every product on the marketplace."""

    permission_classes = [IsAdmin]
    filterset_fields = ["status", "is_active", "is_featured", "vendor", "category"]
    search_fields = ["title", "vendor__shop_name", "brand", "sku"]
    ordering_fields = ["created_at", "price", "sold_count"]
    ordering = ["-created_at"]

    def get_queryset(self):
        return Product.objects.select_related("vendor", "category")

    def get_serializer_class(self):
        if self.action in ("list", "retrieve"):
            return ProductDetailSerializer
        return AdminProductWriteSerializer

    @action(detail=True, methods=["post"])
    def toggle_featured(self, request, pk=None):
        product = self.get_object()
        product.is_featured = not product.is_featured
        product.save(update_fields=["is_featured"])
        return Response({"is_featured": product.is_featured})

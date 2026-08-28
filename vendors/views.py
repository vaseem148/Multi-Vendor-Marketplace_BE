from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.generics import RetrieveUpdateAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from core.money import money
from core.permissions import IsAdmin, IsVendor

from .models import Vendor
from .serializers import (
    VendorAdminSerializer,
    VendorApplySerializer,
    VendorDetailSerializer,
    VendorListSerializer,
    VendorOwnerSerializer,
    VendorUpdateSerializer,
)


class VendorViewSet(viewsets.ReadOnlyModelViewSet):
    """Public shop directory — only approved shops are visible."""

    queryset = Vendor.objects.filter(status=Vendor.Status.APPROVED).select_related("user")
    permission_classes = [AllowAny]
    lookup_field = "slug"
    search_fields = ["shop_name", "tagline", "city", "description"]
    ordering_fields = ["created_at", "rating_avg", "shop_name"]
    ordering = ["-rating_avg", "-created_at"]

    def get_serializer_class(self):
        return VendorDetailSerializer if self.action == "retrieve" else VendorListSerializer


class VendorApplyView(APIView):
    """A signed-in customer opens a shop. Lands in PENDING for admin review."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        if hasattr(request.user, "vendor"):
            raise ValidationError({"detail": "You already have a vendor account."})
        serializer = VendorApplySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        vendor = serializer.save(user=request.user, contact_email=request.user.email)
        request.user.role = User.Role.VENDOR
        request.user.save(update_fields=["role"])
        return Response(VendorOwnerSerializer(vendor).data, status=status.HTTP_201_CREATED)


class MyShopView(RetrieveUpdateAPIView):
    """The signed-in vendor reading/editing their own shop, whatever its status."""

    permission_classes = [IsAuthenticated]

    def get_object(self):
        vendor = getattr(self.request.user, "vendor", None)
        if vendor is None:
            raise ValidationError({"detail": "You do not have a vendor account yet."})
        return vendor

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return VendorUpdateSerializer
        return VendorOwnerSerializer

    def update(self, request, *args, **kwargs):
        """Respond with the full shop, not the 11 writable fields.

        The dashboard does setState(response), so returning the write
        serializer blanked status, slug, commission and lifetime sales.
        """
        super().update(request, *args, **kwargs)
        return Response(
            VendorOwnerSerializer(self.get_object(), context=self.get_serializer_context()).data
        )


class VendorStatsView(APIView):
    """Numbers behind the vendor dashboard."""

    permission_classes = [IsVendor]

    def get(self, request):
        from catalog.models import Product
        from orders.models import Order, OrderItem

        vendor = request.user.vendor
        lines = OrderItem.objects.filter(vendor=vendor)
        products = Product.objects.filter(vendor=vendor)

        revenue = lines.exclude(status=Order.Status.CANCELLED).aggregate(
            gross=Sum("unit_price"), net=Sum("vendor_earning"), fees=Sum("commission_amount")
        )
        month_start = timezone.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        return Response(
            {
                "products_total": products.count(),
                "products_published": products.filter(
                    status="PUBLISHED", is_active=True
                ).count(),
                "products_out_of_stock": products.filter(stock=0).count(),
                "orders_total": lines.values("order").distinct().count(),
                "orders_pending": lines.filter(
                    status__in=[Order.Status.CONFIRMED, Order.Status.PROCESSING]
                ).count(),
                "units_sold": lines.exclude(status=Order.Status.CANCELLED).aggregate(
                    n=Sum("quantity")
                )["n"] or 0,
                "earnings_total": money(revenue["net"]),
                "commission_paid": money(revenue["fees"]),
                "earnings_this_month": money(
                    lines.filter(order__created_at__gte=month_start)
                    .exclude(status=Order.Status.CANCELLED)
                    .aggregate(n=Sum("vendor_earning"))["n"]
                ),
                "rating_avg": str(vendor.rating_avg),
                "commission_rate": str(vendor.commission_rate),
                "status": vendor.status,
            }
        )


class AdminVendorViewSet(viewsets.ModelViewSet):
    """Admin moderation queue for shops."""

    serializer_class = VendorAdminSerializer
    permission_classes = [IsAdmin]
    filterset_fields = ["status"]
    search_fields = ["shop_name", "user__email", "city"]
    ordering_fields = ["created_at", "total_sales", "shop_name"]

    def get_queryset(self):
        # Annotated under a distinct name: Vendor.product_count is a read-only
        # property, and Django assigns annotations onto the instance.
        return Vendor.objects.select_related("user").annotate(
            live_product_count=Count("products", filter=Q(products__is_active=True))
        )

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        vendor = self.get_object()
        vendor.status = Vendor.Status.APPROVED
        vendor.rejection_reason = ""
        vendor.save(update_fields=["status", "rejection_reason"])
        return Response(self.get_serializer(vendor).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        vendor = self.get_object()
        vendor.status = Vendor.Status.REJECTED
        vendor.rejection_reason = request.data.get("reason", "")
        vendor.save(update_fields=["status", "rejection_reason"])
        return Response(self.get_serializer(vendor).data)

    @action(detail=True, methods=["post"])
    def suspend(self, request, pk=None):
        vendor = self.get_object()
        vendor.status = Vendor.Status.SUSPENDED
        vendor.rejection_reason = request.data.get("reason", "")
        vendor.save(update_fields=["status", "rejection_reason"])
        return Response(self.get_serializer(vendor).data)


class AdminStatsView(APIView):
    """Top-level marketplace numbers for the admin dashboard."""

    permission_classes = [IsAdmin]

    def get(self, request):
        from catalog.models import Product
        from orders.models import Order, OrderItem

        orders = Order.objects.exclude(status=Order.Status.CANCELLED)
        gmv = orders.aggregate(n=Sum("total"))["n"] or 0
        commission = OrderItem.objects.exclude(status=Order.Status.CANCELLED).aggregate(
            n=Sum("commission_amount")
        )["n"] or 0

        by_status = dict(
            Vendor.objects.values_list("status").annotate(n=Count("id"))
        )
        recent = (
            # Same exclusion as gmv and platform_revenue above, so the admin and
            # vendor dashboards report the same number for the same shop.
            OrderItem.objects.exclude(status=Order.Status.CANCELLED)
            .values("vendor__shop_name")
            .annotate(revenue=Sum("vendor_earning"), units=Sum("quantity"))
            .order_by("-revenue")[:5]
        )

        return Response(
            {
                "gmv": money(gmv),
                "platform_revenue": money(commission),
                "orders_total": Order.objects.count(),
                "customers_total": User.objects.filter(role=User.Role.CUSTOMER).count(),
                "products_total": Product.objects.count(),
                "vendors_total": Vendor.objects.count(),
                "vendors_pending": by_status.get(Vendor.Status.PENDING, 0),
                "vendors_approved": by_status.get(Vendor.Status.APPROVED, 0),
                "vendors_rejected": by_status.get(Vendor.Status.REJECTED, 0),
                "vendors_suspended": by_status.get(Vendor.Status.SUSPENDED, 0),
                "orders_by_status": dict(
                    Order.objects.values_list("status").annotate(n=Count("id"))
                ),
                "top_vendors": [
                    {
                        "shop_name": r["vendor__shop_name"] or "Removed shop",
                        "revenue": money(r["revenue"]),
                        "units": r["units"] or 0,
                    }
                    for r in recent
                ],
            }
        )

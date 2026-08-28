from django.db.models import Count, Sum
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response


@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):
    return Response({"status": "ok", "service": "mvm-backend"})


@api_view(["GET"])
@permission_classes([AllowAny])
def storefront_stats(request):
    """Public counters used by the marketing sections of the storefront."""
    from catalog.models import Product
    from orders.models import Order
    from vendors.models import Vendor

    return Response(
        {
            "products": Product.objects.filter(status="PUBLISHED", is_active=True).count(),
            "vendors": Vendor.objects.filter(status="APPROVED").count(),
            "orders": Order.objects.count(),
            "categories": Product.objects.values("category").distinct().count(),
        }
    )

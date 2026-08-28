from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AdminStatsView,
    AdminVendorViewSet,
    MyShopView,
    VendorApplyView,
    VendorStatsView,
    VendorViewSet,
)

router = DefaultRouter()
router.register("admin/shops", AdminVendorViewSet, basename="admin-vendor")
router.register("", VendorViewSet, basename="vendor")

urlpatterns = [
    path("apply/", VendorApplyView.as_view(), name="vendor-apply"),
    path("me/shop/", MyShopView.as_view(), name="my-shop"),
    path("me/stats/", VendorStatsView.as_view(), name="vendor-stats"),
    path("admin/stats/", AdminStatsView.as_view(), name="admin-stats"),
    path("", include(router.urls)),
]

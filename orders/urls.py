from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AdminOrderViewSet,
    CartItemViewSet,
    CartView,
    CheckoutView,
    OrderViewSet,
    VendorEarningsView,
    VendorOrderViewSet,
)

router = DefaultRouter()
router.register("cart/items", CartItemViewSet, basename="cart-item")
router.register("orders", OrderViewSet, basename="order")
router.register("vendor/orders", VendorOrderViewSet, basename="vendor-order")
router.register("admin/orders", AdminOrderViewSet, basename="admin-order")

urlpatterns = [
    path("cart/", CartView.as_view(), name="cart"),
    path("checkout/", CheckoutView.as_view(), name="checkout"),
    path("vendor/earnings/", VendorEarningsView.as_view(), name="vendor-earnings"),
    path("", include(router.urls)),
]

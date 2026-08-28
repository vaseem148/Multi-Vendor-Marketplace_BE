from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AdminCategoryViewSet,
    AdminProductViewSet,
    CategoryViewSet,
    ProductViewSet,
    VendorProductViewSet,
    WishlistViewSet,
)

router = DefaultRouter()
router.register("categories", CategoryViewSet, basename="category")
router.register("wishlist", WishlistViewSet, basename="wishlist")
router.register("vendor/products", VendorProductViewSet, basename="vendor-product")
router.register("admin/categories", AdminCategoryViewSet, basename="admin-category")
router.register("admin/products", AdminProductViewSet, basename="admin-product")
router.register("products", ProductViewSet, basename="product")

urlpatterns = [path("", include(router.urls))]

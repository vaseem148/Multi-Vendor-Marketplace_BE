from django.contrib import admin

from .models import Category, Product, ProductImage, Wishlist


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "parent", "sort_order", "is_active")
    list_filter = ("is_active", "parent")
    search_fields = ("name",)
    prepopulated_fields = {"slug": ("name",)}
    list_editable = ("sort_order", "is_active")


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        "title", "vendor", "category", "price", "stock",
        "status", "is_featured", "sold_count", "rating_avg",
    )
    list_filter = ("status", "is_active", "is_featured", "category", "vendor")
    search_fields = ("title", "brand", "sku", "vendor__shop_name")
    prepopulated_fields = {"slug": ("title",)}
    list_editable = ("price", "stock", "status", "is_featured")
    readonly_fields = ("sold_count", "view_count", "rating_avg", "rating_count")
    inlines = [ProductImageInline]
    list_select_related = ("vendor", "category")


@admin.register(Wishlist)
class WishlistAdmin(admin.ModelAdmin):
    list_display = ("user", "product", "created_at")
    search_fields = ("user__email", "product__title")

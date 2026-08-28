from django.contrib import admin

from .models import Cart, CartItem, Order, OrderItem


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("commission_amount", "vendor_earning")


class CartItemInline(admin.TabularInline):
    model = CartItem
    extra = 0


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ("user", "item_count", "subtotal", "updated_at")
    search_fields = ("user__email",)
    inlines = [CartItemInline]


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "order_number", "user", "status", "payment_status",
        "payment_method", "total", "created_at",
    )
    list_filter = ("status", "payment_status", "payment_method", "created_at")
    search_fields = ("order_number", "user__email", "ship_full_name", "ship_phone")
    readonly_fields = ("order_number", "subtotal", "shipping_fee", "tax", "total", "created_at")
    list_editable = ("status", "payment_status")
    inlines = [OrderItemInline]
    date_hierarchy = "created_at"


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ("order", "title", "vendor", "quantity", "unit_price", "vendor_earning", "status")
    list_filter = ("status", "vendor")
    search_fields = ("title", "order__order_number", "vendor__shop_name")

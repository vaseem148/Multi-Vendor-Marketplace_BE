from django.contrib import admin

from .models import Vendor


@admin.register(Vendor)
class VendorAdmin(admin.ModelAdmin):
    list_display = ("shop_name", "user", "status", "commission_rate", "total_sales", "created_at")
    list_filter = ("status", "state", "created_at")
    search_fields = ("shop_name", "user__email", "city", "contact_email")
    prepopulated_fields = {"slug": ("shop_name",)}
    list_editable = ("status", "commission_rate")
    readonly_fields = ("total_sales", "rating_avg", "rating_count", "created_at", "updated_at")
    actions = ["approve_shops", "suspend_shops"]

    @admin.action(description="Approve selected shops")
    def approve_shops(self, request, queryset):
        n = queryset.update(status=Vendor.Status.APPROVED, rejection_reason="")
        self.message_user(request, f"{n} shop(s) approved.")

    @admin.action(description="Suspend selected shops")
    def suspend_shops(self, request, queryset):
        n = queryset.update(status=Vendor.Status.SUSPENDED)
        self.message_user(request, f"{n} shop(s) suspended.")

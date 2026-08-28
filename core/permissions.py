from rest_framework.permissions import SAFE_METHODS, BasePermission


class IsVendor(BasePermission):
    """Allows access only to authenticated users owning an approved vendor shop."""

    message = "You need an approved vendor account to do this."

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        vendor = getattr(user, "vendor", None)
        return vendor is not None and vendor.status == "APPROVED"


class IsAdmin(BasePermission):
    message = "Admin access required."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and (user.is_staff or user.role == "ADMIN"))


class IsOwnerOrReadOnly(BasePermission):
    """Object-level: only the creating user may modify."""

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        return getattr(obj, "user_id", None) == request.user.id


class IsVendorOwnerOrReadOnly(BasePermission):
    """Object-level: only the vendor that owns the object may modify it."""

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        user = request.user
        if user.is_staff or getattr(user, "role", None) == "ADMIN":
            return True
        vendor = getattr(user, "vendor", None)
        return vendor is not None and getattr(obj, "vendor_id", None) == vendor.id

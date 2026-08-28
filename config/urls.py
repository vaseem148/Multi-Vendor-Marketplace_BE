from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from core.views import health, storefront_stats

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health, name="health"),
    path("api/stats/", storefront_stats, name="storefront-stats"),
    path("api/auth/", include("accounts.urls")),
    path("api/vendors/", include("vendors.urls")),
    path("api/catalog/", include("catalog.urls")),
    path("api/", include("orders.urls")),
    path("api/reviews/", include("reviews.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

admin.site.site_header = "MVM — Marketplace Control"
admin.site.site_title = "MVM Admin"
admin.site.index_title = "Marketplace administration"

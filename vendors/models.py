from django.conf import settings
from django.db import models
from django.utils.text import slugify


class Vendor(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending review"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        SUSPENDED = "SUSPENDED", "Suspended"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, related_name="vendor", on_delete=models.CASCADE
    )
    shop_name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    tagline = models.CharField(max_length=160, blank=True)
    description = models.TextField(blank=True)

    logo = models.ImageField(upload_to="vendors/logos/", blank=True, null=True)
    logo_url = models.URLField(blank=True)
    banner = models.ImageField(upload_to="vendors/banners/", blank=True, null=True)
    banner_url = models.URLField(blank=True)

    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=20, blank=True)
    city = models.CharField(max_length=80, blank=True)
    state = models.CharField(max_length=80, blank=True)

    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    rejection_reason = models.CharField(max_length=255, blank=True)
    commission_rate = models.DecimalField(max_digits=5, decimal_places=2, default=10.00)

    rating_avg = models.DecimalField(max_digits=3, decimal_places=2, default=0)
    rating_count = models.PositiveIntegerField(default=0)
    total_sales = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.shop_name

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.shop_name) or "shop"
            slug, n = base, 2
            while Vendor.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{n}"
                n += 1
            self.slug = slug
        super().save(*args, **kwargs)

    @property
    def is_approved(self):
        return self.status == self.Status.APPROVED

    @property
    def logo_display(self):
        if self.logo:
            return self.logo.url
        return self.logo_url

    @property
    def banner_display(self):
        if self.banner:
            return self.banner.url
        return self.banner_url

    @property
    def product_count(self):
        return self.products.filter(is_active=True, status="PUBLISHED").count()

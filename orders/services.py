"""Compensating actions for orders.

Cancellation has to unwind three things that checkout moved: product stock,
the product's sold_count, and the vendor's denormalised total_sales. There are
three ways to cancel (customer, vendor, admin), so the logic lives here once
rather than being half-implemented in each view.
"""
from django.db import transaction
from django.db.models import F, Value
from django.db.models.functions import Greatest

from catalog.models import Product
from vendors.models import Vendor

from .models import Order


@transaction.atomic
def cancel_order_line(line):
    """Cancel a single order line and give back what it took.

    Idempotent: a line that is already CANCELLED is left untouched, so a
    customer cancel followed by an admin cancel cannot restock twice.
    Returns True if this call was the one that cancelled the line.
    """
    if line.status == Order.Status.CANCELLED:
        return False

    if line.product_id:
        # F() expressions so concurrent cancellations cannot lose an update,
        # and Greatest() so sold_count never goes negative on a stale row.
        Product.objects.filter(pk=line.product_id).update(
            stock=F("stock") + line.quantity,
            sold_count=Greatest(F("sold_count") - line.quantity, Value(0)),
        )

    if line.vendor_id:
        Vendor.objects.filter(pk=line.vendor_id).update(
            total_sales=F("total_sales") - line.vendor_earning
        )

    line.status = Order.Status.CANCELLED
    line.save(update_fields=["status"])
    return True


@transaction.atomic
def cancel_order(order):
    """Cancel every line on an order, then close the order itself."""
    # A list, not a generator — every line must be visited, not short-circuited.
    cancelled = [cancel_order_line(line) for line in order.items.select_related("product")]

    if order.status != Order.Status.CANCELLED:
        order.status = Order.Status.CANCELLED
        order.save(update_fields=["status"])

    return any(cancelled)

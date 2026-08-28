"""Populate the marketplace with a realistic demo dataset.

    python manage.py seed          # top up, keeps existing rows
    python manage.py seed --fresh  # wipe marketplace data first
"""
import random
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from accounts.models import Address, User
from catalog.models import Category, Product, ProductImage
from orders.models import Cart, Order, OrderItem
from reviews.models import Review
from vendors.models import Vendor

IMG = "https://images.unsplash.com/photo-{}?auto=format&fit=crop&w=900&q=80"

CATEGORIES = [
    ("Electronics", "Laptop", "1498049794561-7780e7231661", "Phones, laptops and gadgets"),
    ("Fashion", "Shirt", "1445205170230-053b83016050", "Clothing, footwear and accessories"),
    ("Home & Living", "Sofa", "1555041469-a586c61ea9bc", "Furniture, decor and kitchen"),
    ("Beauty", "Sparkles", "1596462502278-27bfdc403348", "Skincare, makeup and grooming"),
    ("Sports", "Dumbbell", "1517836357463-d25dfeac3438", "Fitness gear and outdoor kit"),
    ("Books", "BookOpen", "1512820790803-83ca734da794", "Fiction, non-fiction and study"),
    ("Toys & Baby", "Baby", "1515488042361-ee00e0ddd4e4", "Toys, games and baby care"),
    ("Grocery", "ShoppingBasket", "1542838132-92c53300491e", "Everyday essentials and staples"),
]

VENDORS = [
    ("TechNova Store", "Chennai", "Tamil Nadu", "Gadgets that keep up with you",
     "1441986300917-64674bd600d8", 8.0),
    ("Urban Threads", "Bengaluru", "Karnataka", "Everyday fashion, honestly priced",
     "1489987707025-afc232f7ea0f", 12.0),
    ("Casa Living", "Mumbai", "Maharashtra", "Furniture and decor for real homes",
     "1556228453-efd6c1ff04f6", 10.0),
    ("GlowRitual", "Hyderabad", "Telangana", "Clean beauty, dermat tested",
     "1522335789203-aabd1fc54bc9", 15.0),
    ("PeakFit Gear", "Pune", "Maharashtra", "Train hard, gear harder",
     "1517836357463-d25dfeac3438", 10.0),
    ("Paper & Ink", "Kochi", "Kerala", "An independent bookshop, now online",
     "1507842217343-583bb7270b66", 7.0),
]

PRODUCTS = {
    "TechNova Store": [
        ("Aurora 14 Ultrabook", "Apex", 74999, 89999, "1496181133206-80ce9b88a853",
         "14-inch 2.8K OLED, 16GB RAM, 512GB SSD. Built for long days on battery."),
        ("PulseBuds Pro ANC", "Apex", 4499, 6999, "1590658268037-6bf12165a8df",
         "Hybrid active noise cancellation with 32 hours of total playback."),
        ("Nimbus 27\" 4K Monitor", "Nimbus", 28999, 34999, "1527443224154-c4a3942d3acf",
         "27-inch 4K IPS panel, 99% sRGB, USB-C single cable docking."),
        ("SwiftKey Mechanical KB", "Apex", 5999, 7499, "1541140532154-b024d705b90a",
         "Hot-swappable switches, PBT keycaps, wireless and wired."),
        ("VoltCore 20K Power Bank", "VoltCore", 2299, 2999, "1609091839311-d5365f9ff1c5",
         "20,000mAh with 65W PD output. Charges a laptop, not just a phone."),
        ("Orbit Smartwatch S3", "Orbit", 8999, 12999, "1523275335684-37898b6baf30",
         "AMOLED always-on display, 14-day battery, 100+ sport modes."),
    ],
    "Urban Threads": [
        ("Everyday Oxford Shirt", "Threads", 1499, 2299, "1596755094514-f87e34085b2c",
         "Breathable cotton oxford with a relaxed, non-boxy fit."),
        ("Relaxed Denim Jacket", "Threads", 2799, 3999, "1543076447-215ad9ba6923",
         "Mid-weight denim, garment washed so it is soft from day one."),
        ("Merino Crew Sweater", "Northline", 3299, 4499, "1576871337622-98d48d1cf531",
         "Fine-gauge merino that layers under a jacket without bulk."),
        ("Canvas Court Sneakers", "Stride", 1999, 2999, "1595950653106-6c9ebd614d3a",
         "Vulcanised rubber sole, cotton canvas upper, all-day comfort."),
        ("Linen Summer Trousers", "Threads", 1899, 2599, "1473966968600-fa801b869a1a",
         "100% washed linen with an elasticated back waist."),
    ],
    "Casa Living": [
        ("Nordic Oak Coffee Table", "Casa", 12999, 17999, "1555041469-a586c61ea9bc",
         "Solid oak top on tapered legs. Assembles in under ten minutes."),
        ("Cloud Lounge Chair", "Casa", 18999, 24999, "1567538096630-e0c55bd6374c",
         "Deep foam seat with a bouclé cover and solid wood frame."),
        ("Ceramic Planter Set (3)", "Terra", 1899, 2499, "1485955900006-10f4d324d411",
         "Matte glazed stoneware with drainage holes and saucers."),
        ("Ambient Floor Lamp", "Lumen", 4599, 5999, "1507473885765-e6ed057f782c",
         "Dimmable warm LED on a slim brushed brass stand."),
        ("Cotton Weave Throw", "Casa", 1299, 1899, "1616486338812-3dadae4b4ace",
         "Stonewashed cotton throw that gets softer with every wash."),
    ],
    "GlowRitual": [
        ("Vitamin C Glow Serum", "GlowRitual", 899, 1299, "1620916566398-39f1143ab7be",
         "10% stabilised vitamin C with ferulic acid. Dermatologist tested."),
        ("Hydra Barrier Moisturiser", "GlowRitual", 749, 999, "1556228720-195a672e8a03",
         "Ceramide and squalane cream for a compromised moisture barrier."),
        ("Mineral Sunscreen SPF 50", "GlowRitual", 649, 899, "1556228578-8c89e6adf883",
         "Non-greasy zinc oxide SPF 50 PA++++ with no white cast."),
        ("Gentle Foaming Cleanser", "GlowRitual", 499, 699, "1571781926291-c477ebfd024b",
         "pH-balanced, sulphate free, safe for twice-daily use."),
    ],
    "PeakFit Gear": [
        ("Hex Dumbbell Pair 10kg", "PeakFit", 3499, 4499, "1638536532686-d610adfc8e5c",
         "Rubber-coated hex heads with a knurled chrome handle."),
        ("Pro Yoga Mat 6mm", "PeakFit", 1299, 1799, "1592432678016-e910b452f9a2",
         "Closed-cell TPE, non-slip on both faces, 6mm cushioning."),
        ("Adjustable Kettlebell 16kg", "PeakFit", 5499, 6999, "1584735935682-2f2b69dff9d2",
         "Swaps between 8, 12 and 16kg without changing your grip."),
        ("Resistance Band Set", "PeakFit", 899, 1299, "1517838277536-f5f99be501cd",
         "Five latex loops from light to extra heavy, with a carry bag."),
    ],
    "Paper & Ink": [
        ("The Long Quiet", "Vantage", 449, 599, "1544947950-fa07a98d237f",
         "A slow-burn literary novel about memory and small towns."),
        ("Systems That Scale", "Vantage", 799, 1099, "1532012197267-da84d127e765",
         "A practical field guide to designing software that survives growth."),
        ("The Cartographer's Notes", "Inkwell", 549, 749, "1512820790803-83ca734da794",
         "Travel essays from twelve years of walking unfamiliar cities."),
        ("Hardbound Dot Grid Journal", "Inkwell", 699, 899, "1531346878377-a5be20888e57",
         "160gsm bleed-resistant paper, lay-flat binding, 240 pages."),
    ],
}

REVIEW_TEXT = [
    (5, "Exactly as described", "Shipping was quick and the quality is better than I expected for the price."),
    (4, "Good, small niggles", "Really happy overall. Packaging could be a bit sturdier."),
    (5, "Would buy again", "Second time ordering from this shop and it has not disappointed."),
    (4, "Solid value", "Does what it promises. Nothing flashy, but well made."),
    (3, "Decent but pricey", "Works fine, though I have seen similar for less elsewhere."),
    (5, "Great seller", "Had a question before ordering and got a reply the same day."),
]


class Command(BaseCommand):
    help = "Seed the marketplace with demo vendors, products, orders and reviews."

    def add_arguments(self, parser):
        parser.add_argument(
            "--fresh", action="store_true", help="Delete existing marketplace data first."
        )

    @transaction.atomic
    def handle(self, *args, **options):
        random.seed(42)

        if options["fresh"]:
            self.stdout.write("Clearing existing marketplace data...")
            Review.objects.all().delete()
            OrderItem.objects.all().delete()
            Order.objects.all().delete()
            Cart.objects.all().delete()
            ProductImage.objects.all().delete()
            Product.objects.all().delete()
            Category.objects.all().delete()
            Vendor.objects.all().delete()
            Address.objects.all().delete()
            User.objects.filter(is_superuser=False).delete()

        admin = self._seed_admin()
        categories = self._seed_categories()
        vendors = self._seed_vendors()
        products = self._seed_products(vendors, categories)
        customers = self._seed_customers()
        self._seed_reviews(products, customers)
        self._seed_orders(products, customers)

        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS("Marketplace seeded."))
        self.stdout.write("")
        self.stdout.write("  Admin     admin@mvm.com     / admin123")
        self.stdout.write("  Vendor    vendor@mvm.com    / vendor123   (TechNova Store)")
        self.stdout.write("  Customer  customer@mvm.com  / customer123")
        self.stdout.write("")
        self.stdout.write(
            "  %d categories, %d vendors, %d products, %d orders"
            % (
                Category.objects.count(),
                Vendor.objects.count(),
                Product.objects.count(),
                Order.objects.count(),
            )
        )

    def _seed_admin(self):
        admin, created = User.objects.get_or_create(
            email="admin@mvm.com",
            defaults={
                "full_name": "Marketplace Admin",
                "role": User.Role.ADMIN,
                "is_staff": True,
                "is_superuser": True,
            },
        )
        if created:
            admin.set_password("admin123")
            admin.save()
        self.stdout.write("Admin ready.")
        return admin

    def _seed_categories(self):
        categories = {}
        for i, (name, icon, photo, description) in enumerate(CATEGORIES):
            category, _ = Category.objects.get_or_create(
                name=name,
                defaults={
                    "icon": icon,
                    "image_url": IMG.format(photo),
                    "description": description,
                    "sort_order": i,
                },
            )
            categories[name] = category
        self.stdout.write("Categories ready (%d)." % len(categories))
        return categories

    def _seed_vendors(self):
        vendors = {}
        for i, (shop, city, state, tagline, photo, commission) in enumerate(VENDORS):
            email = "vendor@mvm.com" if i == 0 else "vendor%d@mvm.com" % (i + 1)
            password = "vendor123"
            user, created = User.objects.get_or_create(
                email=email,
                defaults={"full_name": shop + " Owner", "role": User.Role.VENDOR},
            )
            if created:
                user.set_password(password)
                user.save()

            vendor, _ = Vendor.objects.get_or_create(
                user=user,
                defaults={
                    "shop_name": shop,
                    "tagline": tagline,
                    "description": (
                        "%s is an independent shop on the MVM marketplace, based in %s. "
                        "We ship across India and stand behind everything we list."
                        % (shop, city)
                    ),
                    "city": city,
                    "state": state,
                    "contact_email": email,
                    "contact_phone": "+91 90000 0%04d" % (i + 100),
                    "status": Vendor.Status.APPROVED,
                    "commission_rate": Decimal(str(commission)),
                    "logo_url": IMG.format(photo),
                    "banner_url": IMG.format(photo),
                    "rating_avg": Decimal(str(round(random.uniform(4.1, 4.9), 2))),
                    "rating_count": random.randint(24, 480),
                },
            )
            vendors[shop] = vendor

        # One shop left pending so the admin approval queue is not empty.
        pending_user, created = User.objects.get_or_create(
            email="pending@mvm.com",
            defaults={"full_name": "Spice Route Owner", "role": User.Role.VENDOR},
        )
        if created:
            pending_user.set_password("vendor123")
            pending_user.save()
        Vendor.objects.get_or_create(
            user=pending_user,
            defaults={
                "shop_name": "Spice Route Organics",
                "tagline": "Single-estate spices, ground to order",
                "city": "Madurai",
                "state": "Tamil Nadu",
                "contact_email": "pending@mvm.com",
                "status": Vendor.Status.PENDING,
            },
        )
        self.stdout.write("Vendors ready (%d approved + 1 pending)." % len(vendors))
        return vendors

    def _seed_products(self, vendors, categories):
        pairing = {
            "TechNova Store": "Electronics",
            "Urban Threads": "Fashion",
            "Casa Living": "Home & Living",
            "GlowRitual": "Beauty",
            "PeakFit Gear": "Sports",
            "Paper & Ink": "Books",
        }
        products = []
        for shop, rows in PRODUCTS.items():
            vendor = vendors[shop]
            category = categories[pairing[shop]]
            for i, (title, brand, price, mrp, photo, description) in enumerate(rows):
                product, created = Product.objects.get_or_create(
                    title=title,
                    vendor=vendor,
                    defaults={
                        "category": category,
                        "brand": brand,
                        "sku": "%s-%03d" % (shop[:3].upper(), i + 1),
                        "short_description": description.split(".")[0] + ".",
                        "description": description,
                        "price": Decimal(str(price)),
                        "compare_at_price": Decimal(str(mrp)),
                        "stock": random.randint(4, 90),
                        "image_url": IMG.format(photo),
                        "status": Product.Status.PUBLISHED,
                        "is_featured": i < 2,
                        "sold_count": random.randint(0, 320),
                        "view_count": random.randint(40, 3200),
                    },
                )
                if created:
                    ProductImage.objects.create(
                        product=product, image_url=IMG.format(photo), alt=title, sort_order=0
                    )
                products.append(product)
        self.stdout.write("Products ready (%d)." % len(products))
        return products

    def _seed_customers(self):
        rows = [
            ("customer@mvm.com", "Demo Customer", "customer123"),
            ("aarthi@example.com", "Aarthi Raman", "customer123"),
            ("kiran@example.com", "Kiran Menon", "customer123"),
            ("sneha@example.com", "Sneha Pillai", "customer123"),
            ("rahul@example.com", "Rahul Verma", "customer123"),
        ]
        customers = []
        for email, name, password in rows:
            user, created = User.objects.get_or_create(
                email=email, defaults={"full_name": name, "role": User.Role.CUSTOMER}
            )
            if created:
                user.set_password(password)
                user.save()
                Address.objects.create(
                    user=user,
                    label="Home",
                    full_name=name,
                    phone="+91 98%08d" % random.randint(0, 99999999),
                    line1="%d, %s Street" % (random.randint(1, 120), name.split()[0]),
                    city=random.choice(["Chennai", "Bengaluru", "Kochi", "Pune"]),
                    state=random.choice(["Tamil Nadu", "Karnataka", "Kerala", "Maharashtra"]),
                    postal_code="%06d" % random.randint(600001, 699999),
                    is_default=True,
                )
            customers.append(user)
        self.stdout.write("Customers ready (%d)." % len(customers))
        return customers

    def _seed_reviews(self, products, customers):
        made = 0
        for product in products:
            for user in random.sample(customers, k=random.randint(1, 3)):
                rating, title, comment = random.choice(REVIEW_TEXT)
                _, created = Review.objects.get_or_create(
                    product=product,
                    user=user,
                    defaults={
                        "rating": rating,
                        "title": title,
                        "comment": comment,
                        "is_verified_purchase": random.random() > 0.4,
                    },
                )
                made += int(created)
        for product in products:
            product.refresh_rating()
        self.stdout.write("Reviews ready (%d new)." % made)

    def _seed_orders(self, products, customers):
        if Order.objects.exists():
            self.stdout.write("Orders already present, skipping.")
            return

        statuses = [
            Order.Status.DELIVERED, Order.Status.DELIVERED, Order.Status.SHIPPED,
            Order.Status.PROCESSING, Order.Status.CONFIRMED, Order.Status.CANCELLED,
        ]
        now = timezone.now()
        made = 0
        earnings = {}

        for _ in range(24):
            user = random.choice(customers)
            address = user.addresses.first()
            if not address:
                continue
            picks = random.sample(products, k=random.randint(1, 4))
            status = random.choice(statuses)

            subtotal = Decimal("0.00")
            lines = []
            for product in picks:
                quantity = random.randint(1, 3)
                subtotal += product.price * quantity
                lines.append((product, quantity))

            shipping = Decimal("0.00") if subtotal >= 999 else Decimal("49.00")
            tax = (subtotal * Decimal("5") / Decimal("100")).quantize(Decimal("0.01"))

            order = Order.objects.create(
                user=user,
                status=status,
                payment_status=(
                    Order.PaymentStatus.PAID
                    if status != Order.Status.CANCELLED
                    else Order.PaymentStatus.REFUNDED
                ),
                payment_method=random.choice(["COD", "UPI", "CARD"]),
                subtotal=subtotal,
                shipping_fee=shipping,
                tax=tax,
                total=subtotal + shipping + tax,
                ship_full_name=address.full_name,
                ship_phone=address.phone,
                ship_line1=address.line1,
                ship_city=address.city,
                ship_state=address.state,
                ship_postal_code=address.postal_code,
            )
            # Spread the demo orders across the last few months.
            Order.objects.filter(pk=order.pk).update(
                created_at=now - timezone.timedelta(days=random.randint(1, 150))
            )

            for product, quantity in lines:
                line = OrderItem(
                    order=order,
                    product=product,
                    vendor=product.vendor,
                    title=product.title,
                    image_url=product.image_url,
                    unit_price=product.price,
                    quantity=quantity,
                    commission_rate=product.vendor.commission_rate,
                    status=status,
                )
                line.compute_split()
                line.save()
                if status != Order.Status.CANCELLED:
                    # Totalled per vendor and applied once at the end — saving a
                    # per-line Vendor copy here would lose every earlier increment.
                    earnings[product.vendor_id] = (
                        earnings.get(product.vendor_id, Decimal("0.00")) + line.vendor_earning
                    )
            made += 1

        for vendor_id, amount in earnings.items():
            Vendor.objects.filter(pk=vendor_id).update(
                total_sales=F("total_sales") + amount
            )

        self.stdout.write("Orders ready (%d)." % made)

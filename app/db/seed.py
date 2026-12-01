import random
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select

from app.core.security import get_password_hash
from app.db.database import SessionLocal
from app.models.address import Address
from app.models.catalog import Category, Product, ProductImage, ProductVariant
from app.models.enums import ProductStatus, SellerStatus, StockReason, UserRole
from app.models.inventory import StockMovement
from app.models.seller import Seller
from app.models.user import User

DIVISIONS = ["Dhaka", "Chattogram", "Sylhet", "Rajshahi", "Khulna"]
BRANDS = ["Waylo Basics", "Apex", "Aarong", "Samsung", "Xiaomi", "Nike", "LocalCraft"]
COLORS = ["Black", "White", "Navy", "Olive", "Red"]
SIZES = ["S", "M", "L", "XL"]

CATEGORIES = [
    (
        "Electronics",
        "electronics",
        [("Smartphones", "smartphones"), ("Audio", "audio")],
    ),
    (
        "Fashion",
        "fashion",
        [("Men's Wear", "mens-wear"), ("Women's Wear", "womens-wear")],
    ),
    ("Home & Living", "home-living", [("Kitchen", "kitchen"), ("Decor", "decor")]),
]


def run_seed(
    num_customers: int = 20,
    num_sellers: int = 5,
    products_per_seller: int = 20,
) -> None:
    db = SessionLocal()
    try:
        # Skip if admin already exists
        if db.execute(
            select(User).where(User.email == "admin@waylo.com")
        ).scalar_one_or_none():
            print("Seed data already exists. Skipping.")
            return

        default_pw = get_password_hash("Password123!")

        # 1. Admin
        admin = User(
            email="admin@waylo.com",
            phone="01700000000",
            password_hash=default_pw,
            full_name="Waylo Admin",
            role=UserRole.admin,
        )
        db.add(admin)
        db.flush()

        # 2. Categories (parents + children)
        leaf_categories: list[Category] = []
        for idx, (name, slug, children) in enumerate(CATEGORIES):
            parent = Category(
                name=name, slug=slug, sort_order=idx, commission_rate=Decimal("5.00")
            )
            db.add(parent)
            db.flush()
            for c_idx, (c_name, c_slug) in enumerate(children):
                child = Category(
                    parent_id=parent.id,
                    name=c_name,
                    slug=c_slug,
                    sort_order=c_idx,
                    commission_rate=Decimal("7.50"),
                )
                db.add(child)
                db.flush()
                leaf_categories.append(child)

        # 3. Customers + Default Addresses
        for i in range(1, num_customers + 1):
            customer = User(
                email=f"customer{i}@waylo.com",
                phone=f"0171{i:07d}",
                password_hash=default_pw,
                full_name=f"Customer {i}",
                role=UserRole.customer,
            )
            db.add(customer)
            db.flush()

            division = random.choice(DIVISIONS)
            db.add(
                Address(
                    user_id=customer.id,
                    recipient_name=customer.full_name,
                    phone=customer.phone,
                    division=division,
                    district=division,
                    upazila_area=f"Sector {random.randint(1, 14)}",
                    address_line=f"House {random.randint(1, 99)}, Road {random.randint(1, 30)}",
                    postal_code=f"{random.randint(1000, 9999)}",
                    is_default=True,
                )
            )

        # 4. Sellers + Products + Variants + Images + Initial StockMovements
        now = datetime.now(timezone.utc)
        for s in range(1, num_sellers + 1):
            owner = User(
                email=f"seller{s}@waylo.com",
                phone=f"0181{s:07d}",
                password_hash=default_pw,
                full_name=f"Seller Owner {s}",
                role=UserRole.customer,
            )
            db.add(owner)
            db.flush()

            seller = Seller(
                user_id=owner.id,
                store_name=f"Waylo Store {s}",
                slug=f"waylo-store-{s}",
                description=f"Official storefront for Waylo Store {s}",
                contact_phone=owner.phone,
                pickup_address=f"Warehouse {s}, Dhaka",
                status=SellerStatus.approved,
                approved_at=now,
                delivery_fee=Decimal(str(random.choice([60, 80, 100, 120]))),
            )
            db.add(seller)
            db.flush()

            for p in range(1, products_per_seller + 1):
                cat = random.choice(leaf_categories)
                brand = random.choice(BRANDS)
                base_price = Decimal(str(random.randint(250, 15000)))
                title = f"{brand} {cat.name} Item {s}-{p}"

                product = Product(
                    seller_id=seller.id,
                    category_id=cat.id,
                    title=title,
                    slug=f"item-{s}-{p}-{random.randint(1000, 9999)}",
                    description=f"High quality {title} available for fast COD delivery.",
                    brand=brand,
                    status=ProductStatus.active,
                    base_price=base_price,
                )
                db.add(product)
                db.flush()

                db.add(
                    ProductImage(
                        product_id=product.id,
                        image_url=f"https://picsum.photos/seed/{product.slug}/600/600",
                        alt_text=title,
                        sort_order=0,
                    )
                )

                for v in range(1, 3):
                    stock = random.randint(10, 100)
                    variant = ProductVariant(
                        product_id=product.id,
                        sku=f"WL-{s:02d}-{p:03d}-{v}",
                        option_values={
                            "color": random.choice(COLORS),
                            "size": random.choice(SIZES),
                        },
                        price=base_price + Decimal(str((v - 1) * 100)),
                        stock_quantity=stock,
                    )
                    db.add(variant)
                    db.flush()

                    db.add(
                        StockMovement(
                            variant_id=variant.id,
                            delta=stock,
                            reason=StockReason.restock,
                            actor_id=owner.id,
                        )
                    )

        db.commit()
        print(
            f"Seeded: 1 admin, {num_customers} customers, {num_sellers} sellers, "
            f"{num_sellers * products_per_seller} products."
        )
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    run_seed()

# app/models/catalog.py
import uuid
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Computed,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, SoftDeleteMixin, TimestampMixin, UUIDMixin
from app.models.engagement import Question
from app.models.enums import ProductStatus, pg_enum
from app.models.inventory import StockMovement
from app.models.seller import Seller


class Category(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "categories"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_categories_slug"),
        Index("ix_categories_parent", "parent_id"),
    )

    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), nullable=False)
    commission_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 2), nullable=True
    )
    sort_order: Mapped[int] = mapped_column(default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(nullable=False, default=True)

    # Self‑referential relationship – convenient for ORM traversal.
    children: Mapped[list["Category"]] = relationship(
        back_populates="parent",
        lazy="selectin",
        cascade="all, delete-orphan",
    )
    parent: Mapped["Category | None"] = relationship(
        back_populates="children",
        remote_side="Category.id",
        lazy="joined",
    )
    products: Mapped[list["Product"]] = relationship(
        back_populates="category", lazy="selectin"
    )


class Product(UUIDMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "products"
    __table_args__ = (
        Index("ix_products_search", "search_vector", postgresql_using="gin"),
        Index("ix_products_status_category", "status", "category_id"),
        Index("ix_products_seller_status", "seller_id", "status"),
        UniqueConstraint("slug", name="uq_products_slug"),
    )
    seller_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sellers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(220), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    brand: Mapped[str | None] = mapped_column(String(100), nullable=True)
    status: Mapped[ProductStatus] = mapped_column(
        pg_enum(ProductStatus), nullable=False, default=ProductStatus.draft, index=True
    )
    base_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="BDT")
    rating_avg: Mapped[Decimal] = mapped_column(
        Numeric(3, 2), nullable=False, default=Decimal("0")
    )
    rating_count: Mapped[int] = mapped_column(nullable=False, default=0)
    # Full‑text search column – generated and stored.
    search_vector: Mapped[str] = mapped_column(
        TSVECTOR,
        Computed(
            """
            setweight(to_tsvector('simple', coalesce(title,'')), 'A') ||
            setweight(to_tsvector('simple', coalesce(brand,'')), 'B') ||
            setweight(to_tsvector('simple', coalesce(description,'')), 'C')
            """,
            persisted=True,
        ),
    )
    # ------------------------------------------------------------------ #
    # Relationships
    # ------------------------------------------------------------------ #
    seller: Mapped["Seller"] = relationship(back_populates="products", lazy="joined")
    category: Mapped["Category"] = relationship(
        back_populates="products", lazy="joined"
    )
    variants: Mapped[list["ProductVariant"]] = relationship(
        back_populates="product",
        lazy="selectin",
        cascade="all, delete-orphan",
    )
    images: Mapped[list["ProductImage"]] = relationship(
        back_populates="product",
        lazy="selectin",
        order_by="ProductImage.sort_order",
        cascade="all, delete-orphan",
    )
    questions: Mapped[list["Question"]] = relationship(
        back_populates="product", lazy="selectin", cascade="all, delete-orphan"
    )
    # ------------------------------------------------------------------ #


class ProductVariant(UUIDMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "product_variants"
    __table_args__ = (
        CheckConstraint("stock_quantity >= 0", name="ck_variant_stock_nonneg"),
        CheckConstraint("price >= 0", name="ck_variant_price_nonneg"),
        UniqueConstraint(
            "product_id",
            "sku",
            name="uq_variant_sku",
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sku: Mapped[str] = mapped_column(String(64), nullable=False)
    # JSONB for arbitrary option key/value pairs (size, color, etc.)
    option_values: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    stock_quantity: Mapped[int] = mapped_column(nullable=False, default=0)
    low_stock_threshold: Mapped[int] = mapped_column(nullable=False, default=5)
    is_active: Mapped[bool] = mapped_column(nullable=False, default=True)
    product: Mapped["Product"] = relationship(back_populates="variants", lazy="joined")
    stock_movements: Mapped[list["StockMovement"]] = relationship(
        back_populates="variant", lazy="selectin", cascade="all, delete-orphan"
    )


class ProductImage(UUIDMixin, Base):
    __tablename__ = "product_images"
    __table_args__ = (
        Index("ix_product_images_product", "product_id"),
        UniqueConstraint("product_id", "sort_order", name="uq_product_image_order"),
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True
    )
    image_url: Mapped[str] = mapped_column(String(500), nullable=False)
    alt_text: Mapped[str | None] = mapped_column(String(200), nullable=True)
    sort_order: Mapped[int] = mapped_column(nullable=False, default=0)
    product: Mapped["Product"] = relationship(back_populates="images", lazy="joined")

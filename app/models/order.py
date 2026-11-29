# app/models/order.py
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    CheckConstraint,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin
from app.models.catalog import Product, ProductVariant
from app.models.checkout import Checkout
from app.models.enums import OrderStatus, PaymentMethod, PaymentStatus, pg_enum
from app.models.seller import Seller
from app.models.user import User


class Order(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "orders"
    __table_args__ = (
        Index(
            "ix_orders_seller_status",
            "seller_id",
            "status",
            text("created_at DESC"),
        ),
        Index("ix_orders_customer", "customer_id", text("created_at DESC")),
        Index(
            "ix_orders_expiry",
            "confirm_deadline",
            postgresql_where=text("status = 'pending'"),
        ),
        UniqueConstraint("order_number", name="uq_orders_order_number"),
    )

    order_number: Mapped[str] = mapped_column(String(24), nullable=False)
    checkout_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("checkouts.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    seller_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sellers.id", ondelete="RESTRICT"), nullable=False, index=True
    )

    status: Mapped[OrderStatus] = mapped_column(
        pg_enum(OrderStatus), nullable=False, default=OrderStatus.pending, index=True
    )
    payment_method: Mapped[PaymentMethod] = mapped_column(
        pg_enum(PaymentMethod), nullable=False, default=PaymentMethod.cod
    )
    payment_status: Mapped[PaymentStatus] = mapped_column(
        pg_enum(PaymentStatus), nullable=False, default=PaymentStatus.pending
    )
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    delivery_fee: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="BDT")
    shipping_address: Mapped[dict] = mapped_column(JSON, nullable=False)

    confirm_deadline: Mapped[datetime] = mapped_column(nullable=False)
    cancelled_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    cancel_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(nullable=True)

    # ------------------------------------------------------------------ #
    # Relationships
    # ------------------------------------------------------------------ #
    checkout: Mapped["Checkout"] = relationship(back_populates="orders", lazy="joined")
    customer: Mapped["User"] = relationship(lazy="joined")
    seller: Mapped["Seller"] = relationship(lazy="joined")
    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order", lazy="selectin", cascade="all, delete-orphan"
    )
    history: Mapped[list["OrderStatusHistory"]] = relationship(
        back_populates="order", lazy="selectin", cascade="all, delete-orphan"
    )
    # ------------------------------------------------------------------ #


class OrderItem(UUIDMixin, Base):
    __tablename__ = "order_items"
    __table_args__ = (CheckConstraint("quantity > 0", name="ck_order_item_qty"),)

    order_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    variant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("product_variants.id", ondelete="RESTRICT"), nullable=False
    )
    product_title: Mapped[str] = mapped_column(String(200), nullable=False)  # snapshot
    variant_label: Mapped[str | None] = mapped_column(String(200))
    sku: Mapped[str] = mapped_column(String(64), nullable=False)  # snapshot
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    quantity: Mapped[int] = mapped_column(nullable=False)
    line_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    order: Mapped["Order"] = relationship(back_populates="items", lazy="joined")
    product: Mapped["Product"] = relationship(lazy="joined")
    variant: Mapped["ProductVariant"] = relationship(lazy="joined")


class OrderStatusHistory(UUIDMixin, Base):
    __tablename__ = "order_status_history"
    __table_args__ = (Index("ix_order_status_history_order", "order_id"),)

    order_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    to_status: Mapped[str] = mapped_column(String(20), nullable=False)
    changed_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), nullable=False
    )

    order: Mapped["Order"] = relationship(back_populates="history", lazy="joined")

# app/models/seller.py
import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, SoftDeleteMixin, TimestampMixin, UUIDMixin
from app.models.catalog import Product
from app.models.enums import SellerStatus, pg_enum
from app.models.order import Order
from app.models.user import User


class Seller(UUIDMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "sellers"
    __table_args__ = (
        UniqueConstraint("store_name", name="uq_sellers_store_name"),
        UniqueConstraint("slug", name="uq_sellers_slug"),
        Index("ix_sellers_user", "user_id", unique=True),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    store_name: Mapped[str] = mapped_column(String(150), nullable=False)
    slug: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    logo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    contact_phone: Mapped[str] = mapped_column(String(20), nullable=False)
    pickup_address: Mapped[str] = mapped_column(Text, nullable=False)

    status: Mapped[SellerStatus] = mapped_column(
        pg_enum(SellerStatus), nullable=False, default=SellerStatus.pending, index=True
    )
    status_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(nullable=True)
    delivery_fee: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False, default=Decimal("0.00")
    )

    # Cached reliability fields – null until the seller has enough orders
    reliability_score: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 2), nullable=True
    )
    completion_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 2), nullable=True
    )
    cancellation_rate: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 2), nullable=True
    )
    avg_response_minutes: Mapped[int | None] = mapped_column(nullable=True)
    score_updated_at: Mapped[datetime | None] = mapped_column(nullable=True)

    user: Mapped["User"] = relationship(back_populates="seller", lazy="joined")
    products: Mapped[list["Product"]] = relationship(
        back_populates="seller", lazy="selectin", cascade="all, delete-orphan"
    )
    orders: Mapped[list["Order"]] = relationship(
        back_populates="seller", lazy="selectin"
    )

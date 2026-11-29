# app/models/inventory.py
import uuid
from datetime import datetime

from sqlalchemy import Enum, ForeignKey, Index, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, UUIDMixin
from app.models.enums import StockReason


class StockMovement(UUIDMixin, Base):
    __tablename__ = "stock_movements"
    __table_args__ = (Index("ix_stock_movements_variant", "variant_id"),)

    variant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("product_variants.id", ondelete="RESTRICT"),
        nullable=False,
    )
    delta: Mapped[int] = mapped_column(nullable=False)  # +ve = restock, -ve = sale
    reason: Mapped[StockReason] = mapped_column(Enum(StockReason), nullable=False)
    order_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("orders.id", ondelete="SET NULL"), nullable=True, index=True
    )
    actor_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), nullable=False
    )

    variant: Mapped["ProductVariant"] = relationship(
        back_populates="stock_movements", lazy="joined"
    )
    order: Mapped["Order | None"] = relationship(lazy="joined")
    actor: Mapped["User | None"] = relationship(lazy="joined")

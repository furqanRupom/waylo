from sqlalchemy import Index, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, SoftDeleteMixin, TimestampMixin, UUIDMixin
from app.models.address import Address
from app.models.cart import Cart
from app.models.enums import UserRole, pg_enum
from app.models.notification import Notification
from app.models.order import Order
from app.models.seller import Seller


class User(UUIDMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        # case‑insensitive unique e‑mail
        Index("uq_users_email_lower", text("lower(email)"), unique=True),
        UniqueConstraint("phone", name="uq_users_phone"),
    )

    email: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    avatar_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    role: Mapped[UserRole] = mapped_column(
        pg_enum(UserRole), nullable=False, default=UserRole.customer, index=True
    )
    is_active: Mapped[bool] = mapped_column(nullable=False, default=True)
    seller: Mapped["Seller | None"] = relationship(
        back_populates="user", uselist=False, lazy="selectin"
    )
    addresses: Mapped[list["Address"]] = relationship(
        back_populates="user", lazy="selectin"
    )

    notifications: Mapped[list["Notification"]] = relationship(
        back_populates="user", lazy="selectin"
    )
    carts: Mapped[list["Cart"]] = relationship(back_populates="user", lazy="selectin")
    orders: Mapped[list["Order"]] = relationship(
        back_populates="customer", lazy="selectin"
    )

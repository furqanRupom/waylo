from enum import StrEnum

from sqlalchemy import Enum


def pg_enum(enum_cls: type[StrEnum]) -> Enum:
    return Enum(
        enum_cls,
        name=enum_cls.__name__.lower(),
        values_callable=lambda e: [member.value for member in e],
    )


class UserRole(StrEnum):
    customer = "CUSTOMER"
    admin = "ADMIN"


class SellerStatus(StrEnum):
    pending = "PENDING"
    approved = "APPROVED"
    rejected = "REJECTED"
    suspended = "SUSPENDED"


class ProductStatus(StrEnum):
    draft = "DRAFT"
    active = "ACTIVE"
    archived = "ARCHIVED"
    hidden = "HIDDEN"


class OrderStatus(StrEnum):
    pending = "PENDING"
    confirmed = "CONFIRMED"
    processing = "PROCESSING"
    shipped = "SHIPPED"
    delivered = "DELIVERED"
    cancelled = "CANCELLED"
    rejected = "REJECTED"
    returned = "RETURNED"


class PaymentMethod(StrEnum):
    cod = "COD"


class PaymentStatus(StrEnum):
    pending = "PENDING"
    collected = "COLLECTED"
    not_collected = "NOT_COLLECTED"
    refunded = "REFUNDED"


class StockReason(StrEnum):
    sale = "SALE"
    cancellation = "CANCELLATION"
    restock = "RESTOCK"
    adjustment = "ADJUSTMENT"
    return_ = "RETURN"

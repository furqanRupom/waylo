from enum import StrEnum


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

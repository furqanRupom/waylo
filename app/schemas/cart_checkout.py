from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import OrderStatus, PaymentMethod, PaymentStatus


class CartItemAdd(BaseModel):
    variant_id: UUID
    quantity: int = Field(gt=0)


class CartItemUpdate(BaseModel):
    quantity: int = Field(gt=0)


class CartItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    variant_id: UUID
    quantity: int
    unit_price_at_add: Decimal


class CartRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    items: list[CartItemRead] = []


class CheckoutRequest(BaseModel):
    idempotency_key: str = Field(min_length=1, max_length=100)
    address_id: UUID


class OrderItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    product_id: UUID
    variant_id: UUID
    product_title: str
    variant_label: str | None
    sku: str
    unit_price: Decimal
    quantity: int
    line_total: Decimal


class OrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    order_number: str
    checkout_id: UUID
    customer_id: UUID
    seller_id: UUID
    status: OrderStatus
    payment_method: PaymentMethod
    payment_status: PaymentStatus
    subtotal: Decimal
    delivery_fee: Decimal
    total: Decimal
    currency: str
    shipping_address: dict
    confirm_deadline: datetime
    cancel_reason: str | None
    delivered_at: datetime | None
    items: list[OrderItemRead] = []
    created_at: datetime


class CheckoutRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    customer_id: UUID
    idempotency_key: str
    shipping_address: dict
    subtotal: Decimal
    delivery_total: Decimal
    grand_total: Decimal
    currency: str
    orders: list[OrderRead] = []
    created_at: datetime

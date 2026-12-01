from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import ProductStatus, StockReason


class VariantCreate(BaseModel):
    sku: str = Field(min_length=1, max_length=64)
    option_values: dict = Field(default_factory=dict)
    price: Decimal = Field(ge=0)
    stock_quantity: int = Field(default=0, ge=0)
    low_stock_threshold: int = Field(default=5, ge=0)
    is_active: bool = True


class VariantUpdate(BaseModel):
    sku: str | None = Field(default=None, min_length=1, max_length=64)
    option_values: dict | None = None
    price: Decimal | None = Field(default=None, ge=0)
    low_stock_threshold: int | None = Field(default=None, ge=0)
    is_active: bool | None = None


class VariantRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    product_id: UUID
    sku: str
    option_values: dict
    price: Decimal
    stock_quantity: int
    low_stock_threshold: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ProductImageCreate(BaseModel):
    image_url: str = Field(min_length=1, max_length=500)
    alt_text: str | None = Field(default=None, max_length=200)
    sort_order: int = 0


class ProductImageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    product_id: UUID
    image_url: str
    alt_text: str | None
    sort_order: int


class ProductRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    seller_id: UUID
    category_id: UUID
    title: str
    slug: str
    description: str
    brand: str | None
    status: ProductStatus
    base_price: Decimal
    currency: str
    rating_avg: Decimal
    rating_count: int
    created_at: datetime
    updated_at: datetime


class ProductCreate(BaseModel):
    category_id: UUID
    title: str = Field(min_length=1, max_length=200)
    slug: str = Field(min_length=1, max_length=220)
    description: str = Field(min_length=1)
    brand: str | None = Field(default=None, max_length=100)
    status: ProductStatus = ProductStatus.draft
    base_price: Decimal = Field(ge=0)
    currency: str = Field(default="BDT", min_length=3, max_length=3)


class ProductUpdate(BaseModel):
    category_id: UUID | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    slug: str | None = Field(default=None, min_length=1, max_length=220)
    description: str | None = Field(default=None, min_length=1)
    brand: str | None = Field(default=None, max_length=100)
    status: ProductStatus | None = None
    base_price: Decimal | None = Field(default=None, ge=0)
    currency: str | None = Field(
        default=None,
        min_length=3,
        max_length=3,
    )


class ProductVariantRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    product_id: UUID
    sku: str
    option_values: dict[str, Any]
    price: Decimal
    stock_quantity: int
    low_stock_threshold: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ProductVariantCreate(BaseModel):
    sku: str = Field(min_length=1, max_length=64)
    option_values: dict[str, Any] = Field(default_factory=dict)
    price: Decimal = Field(ge=0)
    stock_quantity: int = Field(default=0, ge=0)
    low_stock_threshold: int = Field(default=5, ge=0)
    is_active: bool = True


class ProductVariantUpdate(BaseModel):
    sku: str | None = Field(default=None, min_length=1, max_length=64)
    option_values: dict[str, Any] | None = None
    price: Decimal | None = Field(default=None, ge=0)
    stock_quantity: int | None = Field(default=None, ge=0)
    low_stock_threshold: int | None = Field(default=None, ge=0)
    is_active: bool | None = None


class ProductImageUpdate(BaseModel):
    image_url: str | None = Field(default=None, min_length=1, max_length=500)
    alt_text: str | None = Field(default=None, max_length=200)
    sort_order: int | None = Field(default=None, ge=0)


class StockAdjustRequest(BaseModel):
    delta: int  # +ve = restock/add, -ve = adjustment/remove
    reason: StockReason = StockReason.restock


class StockMovementRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    variant_id: UUID
    delta: int
    reason: StockReason
    order_id: UUID | None
    actor_id: UUID | None
    created_at: datetime

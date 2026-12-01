from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import SellerStatus


class SellerApply(BaseModel):
    store_name: str = Field(min_length=2, max_length=150)
    slug: str = Field(min_length=2, max_length=160)
    description: str | None = None
    logo_url: str | None = Field(default=None, max_length=500)
    contact_phone: str = Field(min_length=1, max_length=20)
    pickup_address: str = Field(min_length=1)
    delivery_fee: Decimal = Field(default=Decimal("0.00"), ge=0)


class SellerUpdate(BaseModel):
    store_name: str | None = Field(default=None, min_length=2, max_length=150)
    description: str | None = None
    logo_url: str | None = Field(default=None, max_length=500)
    contact_phone: str | None = Field(default=None, min_length=1, max_length=20)
    pickup_address: str | None = Field(default=None, min_length=1)
    delivery_fee: Decimal | None = Field(default=None, ge=0)


class SellerStatusUpdate(BaseModel):
    status: SellerStatus
    status_reason: str | None = None


class SellerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    store_name: str
    slug: str
    description: str | None
    logo_url: str | None
    contact_phone: str
    pickup_address: str
    status: SellerStatus
    status_reason: str | None
    approved_at: datetime | None
    delivery_fee: Decimal
    reliability_score: Decimal | None
    completion_rate: Decimal | None
    cancellation_rate: Decimal | None
    avg_response_minutes: int | None
    created_at: datetime
    updated_at: datetime

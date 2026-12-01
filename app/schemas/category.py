from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CategoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    parent_id: UUID | None
    name: str
    slug: str
    commission_rate: Decimal | None
    sort_order: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class CategoryCreate(BaseModel):
    parent_id: UUID | None = None
    name: str = Field(min_length=1, max_length=100)
    slug: str = Field(min_length=1, max_length=120)
    commission_rate: Decimal | None = Field(
        default=None,
        ge=0,
        le=100,
    )
    sort_order: int = 0
    is_active: bool = True


class CategoryUpdate(BaseModel):
    parent_id: UUID | None = None
    name: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
    )
    slug: str | None = Field(
        default=None,
        min_length=1,
        max_length=120,
    )
    commission_rate: Decimal | None = Field(
        default=None,
        ge=0,
        le=100,
    )
    sort_order: int | None = None
    is_active: bool | None = None

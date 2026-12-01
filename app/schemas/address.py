from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AddressCreate(BaseModel):
    recipient_name: str = Field(min_length=1, max_length=150)
    phone: str = Field(min_length=1, max_length=20)
    division: str = Field(min_length=1, max_length=50)
    district: str = Field(min_length=1, max_length=50)
    upazila_area: str = Field(min_length=1, max_length=100)
    address_line: str = Field(min_length=1)
    postal_code: str | None = Field(default=None, max_length=10)
    is_default: bool = False


class AddressUpdate(BaseModel):
    recipient_name: str | None = Field(default=None, min_length=1, max_length=150)
    phone: str | None = Field(default=None, min_length=1, max_length=20)
    division: str | None = Field(default=None, min_length=1, max_length=50)
    district: str | None = Field(default=None, min_length=1, max_length=50)
    upazila_area: str | None = Field(default=None, min_length=1, max_length=100)
    address_line: str | None = Field(default=None, min_length=1)
    postal_code: str | None = Field(default=None, max_length=10)
    is_default: bool | None = None


class AddressRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    recipient_name: str
    phone: str
    division: str
    district: str
    upazila_area: str
    address_line: str
    postal_code: str | None
    is_default: bool
    created_at: datetime
    updated_at: datetime

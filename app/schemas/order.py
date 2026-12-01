from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models.enums import OrderStatus


class OrderCancelRequest(BaseModel):
    reason: str | None = None


class OrderStatusTransitionRequest(BaseModel):
    status: OrderStatus
    reason: str | None = None


class OrderHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    from_status: str | None
    to_status: str
    changed_by: UUID | None
    reason: str | None
    created_at: datetime

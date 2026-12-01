from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ReviewCreate(BaseModel):
    order_item_id: UUID
    rating: int = Field(ge=1, le=5)
    title: str | None = Field(default=None, max_length=150)
    comment: str | None = None


class ReviewReplyRequest(BaseModel):
    reply: str = Field(min_length=1)


class ReviewRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    order_item_id: UUID
    product_id: UUID
    customer_id: UUID
    rating: int
    title: str | None
    comment: str | None
    seller_reply: str | None
    seller_replied_at: datetime | None
    created_at: datetime


class QuestionCreate(BaseModel):
    body: str = Field(min_length=1)


class AnswerCreate(BaseModel):
    body: str = Field(min_length=1)


class AnswerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    question_id: UUID
    author_id: UUID
    body: str
    helpful_count: int
    created_at: datetime


class QuestionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    product_id: UUID
    seller_id: UUID
    customer_id: UUID
    body: str
    first_answered_at: datetime | None
    answers: list[AnswerRead] = []
    created_at: datetime

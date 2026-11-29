# app/models/engagement.py
import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDMixin
from app.models.catalog import Product
from app.models.order import OrderItem
from app.models.seller import Seller
from app.models.user import User


class Review(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "reviews"
    __table_args__ = (
        UniqueConstraint("order_item_id", name="uq_review_order_item"),
        CheckConstraint("rating BETWEEN 1 AND 5", name="ck_review_rating"),
        Index("ix_reviews_product", "product_id"),
        Index("ix_reviews_customer", "customer_id"),
    )

    order_item_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("order_items.id", ondelete="CASCADE"), nullable=False
    )
    product_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    rating: Mapped[int] = mapped_column(nullable=False)
    title: Mapped[str | None] = mapped_column(String(150), nullable=True)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_hidden: Mapped[bool] = mapped_column(nullable=False, default=False)
    seller_reply: Mapped[str | None] = mapped_column(Text, nullable=True)
    seller_replied_at: Mapped[datetime | None] = mapped_column(nullable=True)

    order_item: Mapped["OrderItem"] = relationship(lazy="joined")
    product: Mapped["Product"] = relationship(lazy="joined")
    customer: Mapped["User"] = relationship(lazy="joined")


class Question(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "questions"
    __table_args__ = (
        Index("ix_questions_product", "product_id"),
        Index("ix_questions_seller", "seller_id"),
    )

    product_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    seller_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sellers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    body: Mapped[str] = mapped_column(Text, nullable=False)
    is_hidden: Mapped[bool] = mapped_column(nullable=False, default=False)
    first_answered_at: Mapped[datetime | None] = mapped_column(nullable=True)

    answers: Mapped[list["Answer"]] = relationship(
        back_populates="question", lazy="selectin", cascade="all, delete-orphan"
    )
    product: Mapped["Product"] = relationship(lazy="joined")
    seller: Mapped["Seller"] = relationship(lazy="joined")
    customer: Mapped["User"] = relationship(lazy="joined")


class Answer(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "answers"
    __table_args__ = (
        Index("ix_answers_question", "question_id"),
        Index("ix_answers_author", "author_id"),
    )

    question_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    author_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    body: Mapped[str] = mapped_column(Text, nullable=False)
    helpful_count: Mapped[int] = mapped_column(nullable=False, default=0)
    is_hidden: Mapped[bool] = mapped_column(nullable=False, default=False)

    question: Mapped["Question"] = relationship(back_populates="answers", lazy="joined")
    author: Mapped["User"] = relationship(lazy="joined")
    votes: Mapped[list["AnswerVote"]] = relationship(
        back_populates="answer", lazy="selectin", cascade="all, delete-orphan"
    )


class AnswerVote(UUIDMixin, Base):
    __tablename__ = "answer_votes"
    __table_args__ = (
        UniqueConstraint("answer_id", "user_id", name="uq_answer_vote"),
        Index("ix_answer_votes_answer", "answer_id"),
    )

    answer_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("answers.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), nullable=False
    )

    answer: Mapped["Answer"] = relationship(back_populates="votes", lazy="joined")
    user: Mapped["User"] = relationship(lazy="joined")

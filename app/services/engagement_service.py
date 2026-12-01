from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.catalog import Product
from app.models.engagement import Answer, AnswerVote, Question, Review
from app.models.enums import OrderStatus, ProductStatus
from app.models.order import Order, OrderItem
from app.schemas.engagement import AnswerCreate, QuestionCreate, ReviewCreate


class EngagementService:
    def __init__(self, db: Session):
        self.db = db

    def create_review(self, customer_id: UUID, payload: ReviewCreate) -> Review:
        order_item = self.db.execute(
            select(OrderItem)
            .join(Order)
            .where(
                OrderItem.id == payload.order_item_id,
                Order.customer_id == customer_id,
                Order.status == OrderStatus.delivered,
            )
        ).scalar_one_or_none()

        if order_item is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Review allowed only for your delivered order items",
            )

        review = Review(
            order_item_id=order_item.id,
            product_id=order_item.product_id,
            customer_id=customer_id,
            rating=payload.rating,
            title=payload.title,
            comment=payload.comment,
        )

        try:
            self.db.add(review)
            self.db.flush()
        except IntegrityError:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Order item already reviewed",
            )

        avg_rating, count = self.db.execute(
            select(func.avg(Review.rating), func.count(Review.id)).where(
                Review.product_id == order_item.product_id,
                Review.is_hidden.is_(False),
            )
        ).one()

        product = order_item.product
        product.rating_count = int(count)
        product.rating_avg = Decimal(str(round(float(avg_rating or 0), 2)))

        self.db.commit()
        self.db.refresh(review)
        return review

    def list_product_reviews(self, product_id: UUID) -> list[Review]:
        query = (
            select(Review)
            .where(
                Review.product_id == product_id,
                Review.is_hidden.is_(False),
            )
            .order_by(Review.created_at.desc())
        )
        return list(self.db.execute(query).scalars().all())

    def reply_review(self, seller_id: UUID, review_id: UUID, reply: str) -> Review:
        review = self.db.execute(
            select(Review)
            .join(Product)
            .where(
                Review.id == review_id,
                Product.seller_id == seller_id,
            )
        ).scalar_one_or_none()

        if review is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Review not found",
            )

        review.seller_reply = reply
        review.seller_replied_at = datetime.now(timezone.utc)

        self.db.commit()
        self.db.refresh(review)
        return review

    def ask_question(
        self, customer_id: UUID, product_id: UUID, payload: QuestionCreate
    ) -> Question:
        product = self.db.execute(
            select(Product).where(
                Product.id == product_id,
                Product.status == ProductStatus.active,
                Product.deleted_at.is_(None),
            )
        ).scalar_one_or_none()

        if product is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Product not found",
            )

        question = Question(
            product_id=product.id,
            seller_id=product.seller_id,
            customer_id=customer_id,
            body=payload.body,
        )

        self.db.add(question)
        self.db.commit()
        self.db.refresh(question)
        return question

    def list_questions(self, product_id: UUID) -> list[Question]:
        stmt = (
            select(Question)
            .where(
                Question.product_id == product_id,
                Question.is_hidden.is_(False),
            )
            .order_by(Question.created_at.desc())
        )
        return list(self.db.execute(stmt).scalars().all())

    def answer_question(
        self, author_id: UUID, question_id: UUID, payload: AnswerCreate
    ) -> Answer:
        question = self.db.execute(
            select(Question).where(
                Question.id == question_id,
                Question.is_hidden.is_(False),
            )
        ).scalar_one_or_none()

        if question is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Question not found",
            )

        answer = Answer(
            question_id=question.id,
            author_id=author_id,
            body=payload.body,
        )

        if question.first_answered_at is None:
            question.first_answered_at = datetime.now(timezone.utc)

        self.db.add(answer)
        self.db.commit()
        self.db.refresh(answer)
        return answer

    def toggle_answer_vote(self, user_id: UUID, answer_id: UUID) -> Answer:
        answer = self.db.execute(
            select(Answer).where(
                Answer.id == answer_id,
                Answer.is_hidden.is_(False),
            )
        ).scalar_one_or_none()

        if answer is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Answer not found",
            )

        vote = self.db.execute(
            select(AnswerVote).where(
                AnswerVote.answer_id == answer_id,
                AnswerVote.user_id == user_id,
            )
        ).scalar_one_or_none()

        if vote:
            self.db.delete(vote)
            answer.helpful_count = max(0, answer.helpful_count - 1)
        else:
            self.db.add(AnswerVote(answer_id=answer_id, user_id=user_id))
            answer.helpful_count += 1

        self.db.commit()
        self.db.refresh(answer)
        return answer

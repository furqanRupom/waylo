from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from starlette import status

from app.core.dependencies import get_current_user, require_approved_seller
from app.db.database import get_db
from app.models.seller import Seller
from app.models.user import User
from app.schemas.engagement import (
    AnswerCreate,
    AnswerRead,
    QuestionCreate,
    QuestionRead,
    ReviewCreate,
    ReviewRead,
    ReviewReplyRequest,
)
from app.services.engagement_service import EngagementService

router = APIRouter(prefix="/engagement", tags=["engagement"])


@router.post(
    "/reviews",
    response_model=ReviewRead,
    status_code=status.HTTP_201_CREATED,
)
def create_review(
    payload: ReviewCreate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
):
    service = EngagementService(db)
    return service.create_review(user.id, payload)


@router.get("/products/{product_id}/reviews", response_model=list[ReviewRead])
def list_product_reviews(
    product_id: UUID,
    db: Annotated[Session, Depends(get_db)],
):
    service = EngagementService(db)
    return service.list_product_reviews(product_id)


@router.post("/seller/reviews/{review_id}/reply", response_model=ReviewRead)
def reply_review(
    review_id: UUID,
    payload: ReviewReplyRequest,
    db: Annotated[Session, Depends(get_db)],
    seller: Annotated[Seller, Depends(require_approved_seller)],
):
    service = EngagementService(db)
    return service.reply_review(seller.id, review_id, payload.reply)


@router.post(
    "/products/{product_id}/questions",
    response_model=QuestionRead,
    status_code=status.HTTP_201_CREATED,
)
def ask_question(
    product_id: UUID,
    payload: QuestionCreate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
):
    service = EngagementService(db)
    return service.ask_question(user.id, product_id, payload)


@router.get(
    "/products/{product_id}/questions",
    response_model=list[QuestionRead],
)
def list_questions(
    product_id: UUID,
    db: Annotated[Session, Depends(get_db)],
):
    service = EngagementService(db)
    return service.list_questions(product_id)


@router.post(
    "/questions/{question_id}/answers",
    response_model=AnswerRead,
    status_code=status.HTTP_201_CREATED,
)
def answer_question(
    question_id: UUID,
    payload: AnswerCreate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
):
    service = EngagementService(db)
    return service.answer_question(user.id, question_id, payload)


@router.post("/answers/{answer_id}/vote", response_model=AnswerRead)
def toggle_answer_vote(
    answer_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
):
    service = EngagementService(db)
    return service.toggle_answer_vote(user.id, answer_id)

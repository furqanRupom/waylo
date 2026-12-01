from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from starlette import status

from app.core.dependencies import (
    get_current_user,
    require_admin,
)
from app.db.database import get_db
from app.models.enums import SellerStatus
from app.models.user import User
from app.schemas.seller import SellerApply, SellerRead, SellerStatusUpdate, SellerUpdate
from app.services.seller_service import SellerService

router = APIRouter(prefix="/sellers", tags=["sellers"])


@router.post("/apply", response_model=SellerRead, status_code=status.HTTP_201_CREATED)
def apply_seller(
    payload: SellerApply,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
):
    service = SellerService(db)
    return service.apply(user.id, payload)


@router.get("/me", response_model=SellerRead)
def get_my_seller(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
):
    service = SellerService(db)
    return service.get_my_seller(user.id)


@router.patch("/me", response_model=SellerRead)
def update_my_seller(
    payload: SellerUpdate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
):
    service = SellerService(db)
    return service.update_my_seller(user.id, payload)


@router.get("/", response_model=list[SellerRead])
def admin_list_sellers(
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(require_admin)],
    status_filter: Annotated[
        SellerStatus | None,
        Query(alias="status"),
    ] = None,
):
    service = SellerService(db)
    return service.list_sellers(status_filter)


@router.patch("/{seller_id}/status", response_model=SellerRead)
def admin_update_seller_status(
    seller_id: UUID,
    payload: SellerStatusUpdate,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(require_admin)],
):
    service = SellerService(db)
    return service.update_status(seller_id, payload, admin.id)


@router.get("/{slug}", response_model=SellerRead)
def get_seller_by_slug(
    slug: str,
    db: Annotated[Session, Depends(get_db)],
):
    service = SellerService(db)
    return service.get_by_slug(slug)

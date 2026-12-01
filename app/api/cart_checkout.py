from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from starlette import status

from app.core.dependencies import get_current_user
from app.db.database import get_db
from app.models.user import User
from app.schemas.cart_checkout import (
    CartItemAdd,
    CartItemUpdate,
    CartRead,
    CheckoutRead,
    CheckoutRequest,
)
from app.services.cart_service import CartService
from app.services.checkout_service import CheckoutService

router = APIRouter(tags=["cart & checkout"])


@router.get("/cart", response_model=CartRead)
def get_cart(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
):
    service = CartService(db)
    return service.get_or_create_cart(user.id)


@router.post(
    "/cart/items",
    response_model=CartRead,
    status_code=status.HTTP_201_CREATED,
)
def add_cart_item(
    payload: CartItemAdd,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
):
    service = CartService(db)
    return service.add_item(user.id, payload)


@router.patch("/cart/items/{item_id}", response_model=CartRead)
def update_cart_item(
    item_id: UUID,
    payload: CartItemUpdate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
):
    service = CartService(db)
    return service.update_item(user.id, item_id, payload)


@router.delete("/cart/items/{item_id}", response_model=CartRead)
def remove_cart_item(
    item_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
):
    service = CartService(db)
    return service.remove_item(user.id, item_id)


@router.post(
    "/checkout",
    response_model=CheckoutRead,
    status_code=status.HTTP_201_CREATED,
)
def checkout(
    payload: CheckoutRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
):
    service = CheckoutService(db)
    return service.checkout(user.id, payload)

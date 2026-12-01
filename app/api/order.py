from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, require_seller
from app.db.database import get_db
from app.models.enums import OrderStatus
from app.models.seller import Seller
from app.models.user import User
from app.schemas.cart_checkout import OrderRead
from app.schemas.order import OrderCancelRequest, OrderStatusTransitionRequest
from app.services.order_service import OrderService

router = APIRouter(prefix="/orders", tags=["orders"])


@router.get("/", response_model=list[OrderRead])
def list_my_orders(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
):
    service = OrderService(db)
    return service.list_customer_orders(user.id)


@router.get("/{order_id}", response_model=OrderRead)
def get_my_order(
    order_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
):
    service = OrderService(db)
    return service.get_customer_order(user.id, order_id)


@router.post("/{order_id}/cancel", response_model=OrderRead)
def cancel_my_order(
    order_id: UUID,
    payload: OrderCancelRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
):
    service = OrderService(db)
    return service.cancel_customer_order(user.id, order_id, payload.reason)


@router.get("/seller", response_model=list[OrderRead])
def list_seller_orders(
    db: Annotated[Session, Depends(get_db)],
    seller: Annotated[Seller, Depends(require_seller)],
    status_filter: Annotated[
        OrderStatus | None,
        Query(alias="status"),
    ] = None,
):
    service = OrderService(db)
    return service.list_seller_orders(seller.id, status_filter)


@router.get("/seller/{order_id}", response_model=OrderRead)
def get_seller_order(
    order_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    seller: Annotated[Seller, Depends(require_seller)],
):
    service = OrderService(db)
    return service.get_seller_order(seller.id, order_id)


@router.patch("/seller/{order_id}/status", response_model=OrderRead)
def update_seller_order_status(
    order_id: UUID,
    payload: OrderStatusTransitionRequest,
    db: Annotated[Session, Depends(get_db)],
    seller: Annotated[Seller, Depends(require_seller)],
):
    service = OrderService(db)
    return service.seller_transition_status(
        seller.id,
        seller.user_id,
        order_id,
        payload,
    )

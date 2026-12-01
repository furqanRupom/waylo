from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.catalog import ProductVariant
from app.models.enums import OrderStatus, PaymentMethod, PaymentStatus, StockReason
from app.models.inventory import StockMovement
from app.models.notification import Notification
from app.models.order import Order, OrderStatusHistory
from app.schemas.order import OrderStatusTransitionRequest

SELLER_TRANSITIONS: dict[OrderStatus, set[OrderStatus]] = {
    OrderStatus.pending: {OrderStatus.confirmed, OrderStatus.rejected},
    OrderStatus.confirmed: {OrderStatus.processing, OrderStatus.cancelled},
    OrderStatus.processing: {OrderStatus.shipped, OrderStatus.cancelled},
    OrderStatus.shipped: {OrderStatus.delivered, OrderStatus.returned},
    OrderStatus.delivered: {OrderStatus.returned},
}


class OrderService:
    def __init__(self, db: Session):
        self.db = db

    def _restore_stock(self, order: Order, actor_id: UUID, reason: StockReason) -> None:
        variant_ids = [item.variant_id for item in order.items]
        variants = {
            v.id: v
            for v in self.db.execute(
                select(ProductVariant)
                .where(ProductVariant.id.in_(variant_ids))
                .with_for_update()
            )
            .scalars()
            .all()
        }
        for item in order.items:
            v = variants[item.variant_id]
            v.stock_quantity += item.quantity
            self.db.add(
                StockMovement(
                    variant_id=v.id,
                    delta=item.quantity,
                    reason=reason,
                    order_id=order.id,
                    actor_id=actor_id,
                )
            )

    def list_customer_orders(self, customer_id: UUID) -> list[Order]:
        stmt = (
            select(Order)
            .where(Order.customer_id == customer_id)
            .order_by(Order.created_at.desc())
        )
        return list(self.db.execute(stmt).scalars().all())

    def get_customer_order(self, customer_id: UUID, order_id: UUID) -> Order:
        order = self.db.execute(
            select(Order).where(Order.id == order_id, Order.customer_id == customer_id)
        ).scalar_one_or_none()
        if order is None:
            raise HTTPException(status_code=404, detail="Order not found")
        return order

    def cancel_customer_order(
        self, customer_id: UUID, order_id: UUID, reason: str | None
    ) -> Order:
        order = self.get_customer_order(customer_id, order_id)
        if order.status != OrderStatus.pending:
            raise HTTPException(
                status_code=400, detail="Only pending orders can be cancelled"
            )

        old_status = order.status
        order.status = OrderStatus.cancelled
        order.cancelled_by = customer_id
        order.cancel_reason = reason
        self._restore_stock(order, customer_id, StockReason.cancellation)
        self.db.add(
            OrderStatusHistory(
                order_id=order.id,
                from_status=old_status.value,
                to_status=OrderStatus.cancelled.value,
                changed_by=customer_id,
                reason=reason,
            )
        )
        self.db.commit()
        self.db.refresh(order)
        return order

    def list_seller_orders(
        self, seller_id: UUID, status_filter: OrderStatus | None = None
    ) -> list[Order]:
        stmt = select(Order).where(Order.seller_id == seller_id)
        if status_filter is not None:
            stmt = stmt.where(Order.status == status_filter)
        return list(
            self.db.execute(stmt.order_by(Order.created_at.desc())).scalars().all()
        )

    def get_seller_order(self, seller_id: UUID, order_id: UUID) -> Order:
        order = self.db.execute(
            select(Order).where(Order.id == order_id, Order.seller_id == seller_id)
        ).scalar_one_or_none()
        if order is None:
            raise HTTPException(status_code=404, detail="Order not found")
        return order

    def seller_transition_status(
        self,
        seller_id: UUID,
        actor_id: UUID,
        order_id: UUID,
        payload: OrderStatusTransitionRequest,
    ) -> Order:
        order = self.get_seller_order(seller_id, order_id)
        allowed = SELLER_TRANSITIONS.get(order.status, set())
        if payload.status not in allowed:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot transition from {order.status.value} to {payload.status.value}",
            )

        old_status = order.status
        order.status = payload.status

        if payload.status in {OrderStatus.rejected, OrderStatus.cancelled}:
            order.cancelled_by = actor_id
            order.cancel_reason = payload.reason
            self._restore_stock(order, actor_id, StockReason.cancellation)
        elif payload.status == OrderStatus.returned:
            self._restore_stock(order, actor_id, StockReason.return_)
            if order.payment_status == PaymentStatus.collected:
                order.payment_status = PaymentStatus.refunded
        elif payload.status == OrderStatus.delivered:
            order.delivered_at = datetime.now(timezone.utc)
            if order.payment_method == PaymentMethod.cod:
                order.payment_status = PaymentStatus.collected

        self.db.add(
            OrderStatusHistory(
                order_id=order.id,
                from_status=old_status.value,
                to_status=payload.status.value,
                changed_by=actor_id,
                reason=payload.reason,
            )
        )
        self.db.add(
            Notification(
                user_id=order.customer_id,
                type="order.status_updated",
                title=f"Order {order.order_number} is {payload.status.value}",
                data={"order_id": str(order.id), "status": payload.status.value},
            )
        )
        self.db.commit()
        self.db.refresh(order)
        return order

import secrets
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.address import Address
from app.models.cart import Cart, CartItem
from app.models.catalog import Product, ProductVariant
from app.models.checkout import Checkout
from app.models.enums import OrderStatus, ProductStatus, SellerStatus, StockReason
from app.models.inventory import StockMovement
from app.models.notification import Notification
from app.models.order import Order, OrderItem, OrderStatusHistory
from app.schemas.cart_checkout import CheckoutRequest


class CheckoutService:
    def __init__(self, db: Session):
        self.db = db

    def checkout(self, user_id: UUID, payload: CheckoutRequest) -> Checkout:
        existing = self.db.execute(
            select(Checkout).where(
                Checkout.customer_id == user_id,
                Checkout.idempotency_key == payload.idempotency_key,
            )
        ).scalar_one_or_none()
        if existing is not None:
            return existing

        address = self.db.execute(
            select(Address).where(
                Address.id == payload.address_id,
                Address.user_id == user_id,
                Address.deleted_at.is_(None),
            )
        ).scalar_one_or_none()
        if address is None:
            raise HTTPException(status_code=404, detail="Shipping address not found")

        cart = self.db.execute(
            select(Cart).where(Cart.user_id == user_id)
        ).scalar_one_or_none()
        if cart is None or not cart.items:
            raise HTTPException(status_code=400, detail="Cart is empty")

        shipping_snapshot = {
            "recipient_name": address.recipient_name,
            "phone": address.phone,
            "division": address.division,
            "district": address.district,
            "upazila_area": address.upazila_area,
            "address_line": address.address_line,
            "postal_code": address.postal_code,
        }

        variant_ids = [item.variant_id for item in cart.items]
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

        items_by_seller: dict[UUID, list[tuple[CartItem, ProductVariant, Product]]] = (
            defaultdict(list)
        )
        for ci in cart.items:
            v = variants.get(ci.variant_id)
            if v is None or v.deleted_at is not None or not v.is_active:
                raise HTTPException(
                    status_code=400, detail="A variant in your cart is unavailable"
                )
            p = v.product
            if p.deleted_at is not None or p.status != ProductStatus.active:
                raise HTTPException(
                    status_code=400, detail=f"Product '{p.title}' is unavailable"
                )
            if (
                p.seller.status != SellerStatus.approved
                or p.seller.deleted_at is not None
            ):
                raise HTTPException(
                    status_code=400, detail=f"Seller for '{p.title}' is unavailable"
                )
            if v.stock_quantity < ci.quantity:
                raise HTTPException(
                    status_code=400, detail=f"Insufficient stock for {v.sku}"
                )
            items_by_seller[p.seller_id].append((ci, v, p))

        checkout_subtotal = Decimal("0.00")
        checkout_delivery = Decimal("0.00")
        checkout = Checkout(
            customer_id=user_id,
            idempotency_key=payload.idempotency_key,
            shipping_address=shipping_snapshot,
            subtotal=Decimal("0.00"),
            delivery_total=Decimal("0.00"),
            grand_total=Decimal("0.00"),
        )
        self.db.add(checkout)
        self.db.flush()

        deadline = datetime.now(timezone.utc) + timedelta(hours=24)

        for seller_id, group in items_by_seller.items():
            seller = group[0][2].seller
            order_subtotal = Decimal("0.00")
            delivery_fee = seller.delivery_fee
            order_number = f"WL-{datetime.now(timezone.utc).strftime('%y%m%d')}-{secrets.token_hex(4).upper()}"

            order = Order(
                order_number=order_number,
                checkout_id=checkout.id,
                customer_id=user_id,
                seller_id=seller_id,
                subtotal=Decimal("0.00"),
                delivery_fee=delivery_fee,
                total=Decimal("0.00"),
                shipping_address=shipping_snapshot,
                confirm_deadline=deadline,
            )
            self.db.add(order)
            self.db.flush()

            for ci, v, p in group:
                v.stock_quantity -= ci.quantity
                line_total = v.price * ci.quantity
                order_subtotal += line_total
                label = (
                    ", ".join(f"{k}: {val}" for k, val in v.option_values.items())
                    or None
                )

                self.db.add(
                    OrderItem(
                        order_id=order.id,
                        product_id=p.id,
                        variant_id=v.id,
                        product_title=p.title,
                        variant_label=label,
                        sku=v.sku,
                        unit_price=v.price,
                        quantity=ci.quantity,
                        line_total=line_total,
                    )
                )
                self.db.add(
                    StockMovement(
                        variant_id=v.id,
                        delta=-ci.quantity,
                        reason=StockReason.sale,
                        order_id=order.id,
                        actor_id=user_id,
                    )
                )

            order.subtotal = order_subtotal
            order.total = order_subtotal + delivery_fee
            checkout_subtotal += order_subtotal
            checkout_delivery += delivery_fee

            self.db.add(
                OrderStatusHistory(
                    order_id=order.id,
                    from_status=None,
                    to_status=OrderStatus.pending.value,
                    changed_by=user_id,
                )
            )
            self.db.add(
                Notification(
                    user_id=seller.user_id,
                    type="order.placed",
                    title=f"New order {order.order_number}",
                    body=f"You received a new order totaling {order.total} {order.currency}.",
                    data={"order_id": str(order.id)},
                )
            )

        checkout.subtotal = checkout_subtotal
        checkout.delivery_total = checkout_delivery
        checkout.grand_total = checkout_subtotal + checkout_delivery

        cart.items.clear()
        self.db.commit()
        self.db.refresh(checkout)
        return checkout

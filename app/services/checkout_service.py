import secrets
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException, status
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
        # 1. Check whether this checkout was already processed
        query = select(Checkout).where(
            Checkout.customer_id == user_id,
            Checkout.idempotency_key == payload.idempotency_key,
        )
        existing_checkout = self.db.execute(query).scalar_one_or_none()

        if existing_checkout is not None:
            return existing_checkout

        # 2. Validate the customer's shipping address
        query = select(Address).where(
            Address.id == payload.address_id,
            Address.user_id == user_id,
            Address.deleted_at.is_(None),
        )
        shipping_address = self.db.execute(query).scalar_one_or_none()

        if shipping_address is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Shipping address not found",
            )

        # 3. Retrieve the customer's cart
        query = select(Cart).where(Cart.user_id == user_id)
        shopping_cart = self.db.execute(query).scalar_one_or_none()

        if shopping_cart is None or not shopping_cart.items:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cart is empty",
            )

        # 4. Create a snapshot of the shipping address
        shipping_address_snapshot = {
            "recipient_name": shipping_address.recipient_name,
            "phone": shipping_address.phone,
            "division": shipping_address.division,
            "district": shipping_address.district,
            "upazila_area": shipping_address.upazila_area,
            "address_line": shipping_address.address_line,
            "postal_code": shipping_address.postal_code,
        }

        # 5. Retrieve and lock all product variants in the cart
        variant_ids = [cart_item.variant_id for cart_item in shopping_cart.items]

        query = (
            select(ProductVariant)
            .where(ProductVariant.id.in_(variant_ids))
            .with_for_update()
        )
        product_variants = self.db.execute(query).scalars().all()

        product_variants_by_id = {variant.id: variant for variant in product_variants}

        # 6. Validate cart items and group them by seller
        cart_items_by_seller: dict[
            UUID,
            list[tuple[CartItem, ProductVariant, Product]],
        ] = defaultdict(list)

        for cart_item in shopping_cart.items:
            variant = product_variants_by_id.get(cart_item.variant_id)

            if (
                variant is None
                or variant.deleted_at is not None
                or not variant.is_active
            ):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="A variant in your cart is unavailable",
                )

            product = variant.product

            if product.deleted_at is not None or product.status != ProductStatus.active:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Product '{product.title}' is unavailable",
                )

            seller = product.seller

            if seller.status != SellerStatus.approved or seller.deleted_at is not None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Seller for '{product.title}' is unavailable",
                )

            if variant.stock_quantity < cart_item.quantity:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Insufficient stock for {variant.sku}",
                )

            cart_items_by_seller[product.seller_id].append(
                (cart_item, variant, product)
            )

        # 7. Create the checkout record
        checkout_subtotal = Decimal("0.00")
        checkout_delivery_total = Decimal("0.00")

        checkout = Checkout(
            customer_id=user_id,
            idempotency_key=payload.idempotency_key,
            shipping_address=shipping_address_snapshot,
            subtotal=Decimal("0.00"),
            delivery_total=Decimal("0.00"),
            grand_total=Decimal("0.00"),
        )

        self.db.add(checkout)
        self.db.flush()

        # 8. Set the deadline for sellers to confirm their orders
        confirmation_deadline = datetime.now(timezone.utc) + timedelta(hours=24)

        # 9. Create a separate order for each seller
        for seller_id, seller_cart_items in cart_items_by_seller.items():
            seller = seller_cart_items[0][2].seller

            order_subtotal = Decimal("0.00")
            delivery_fee = seller.delivery_fee

            order_number = (
                f"WL-{datetime.now(timezone.utc).strftime('%y%m%d')}-"
                f"{secrets.token_hex(4).upper()}"
            )

            order = Order(
                order_number=order_number,
                checkout_id=checkout.id,
                customer_id=user_id,
                seller_id=seller_id,
                subtotal=Decimal("0.00"),
                delivery_fee=delivery_fee,
                total=Decimal("0.00"),
                shipping_address=shipping_address_snapshot,
                confirm_deadline=confirmation_deadline,
            )

            self.db.add(order)
            self.db.flush()

            # 10. Create order items and update inventory
            for cart_item, variant, product in seller_cart_items:
                variant.stock_quantity -= cart_item.quantity

                line_total = variant.price * cart_item.quantity
                order_subtotal += line_total

                variant_label = (
                    ", ".join(
                        f"{option_name}: {option_value}"
                        for option_name, option_value in variant.option_values.items()
                    )
                    or None
                )

                order_item = OrderItem(
                    order_id=order.id,
                    product_id=product.id,
                    variant_id=variant.id,
                    product_title=product.title,
                    variant_label=variant_label,
                    sku=variant.sku,
                    unit_price=variant.price,
                    quantity=cart_item.quantity,
                    line_total=line_total,
                )
                self.db.add(order_item)

                stock_movement = StockMovement(
                    variant_id=variant.id,
                    delta=-cart_item.quantity,
                    reason=StockReason.sale,
                    order_id=order.id,
                    actor_id=user_id,
                )
                self.db.add(stock_movement)

            # 11. Calculate the seller's order total
            order.subtotal = order_subtotal
            order.total = order_subtotal + delivery_fee

            checkout_subtotal += order_subtotal
            checkout_delivery_total += delivery_fee

            # 12. Record the initial order status
            order_status_history = OrderStatusHistory(
                order_id=order.id,
                from_status=None,
                to_status=OrderStatus.pending.value,
                changed_by=user_id,
            )
            self.db.add(order_status_history)

            # 13. Notify the seller about the new order
            notification = Notification(
                user_id=seller.user_id,
                type="order.placed",
                title=f"New order {order.order_number}",
                body=(
                    f"You received a new order totaling {order.total} {order.currency}."
                ),
                data={"order_id": str(order.id)},
            )
            self.db.add(notification)

        # 14. Calculate the final checkout totals
        checkout.subtotal = checkout_subtotal
        checkout.delivery_total = checkout_delivery_total
        checkout.grand_total = checkout_subtotal + checkout_delivery_total

        # 15. Clear the cart and save everything
        shopping_cart.items.clear()

        self.db.commit()
        self.db.refresh(checkout)

        return checkout

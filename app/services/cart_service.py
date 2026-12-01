from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.cart import Cart, CartItem
from app.models.catalog import Product, ProductVariant
from app.models.enums import ProductStatus
from app.schemas.cart_checkout import CartItemAdd, CartItemUpdate


class CartService:
    def __init__(self, db: Session):
        self.db = db

    def get_or_create_cart(self, user_id: UUID) -> Cart:
        query = select(Cart).where(Cart.user_id == user_id)
        cart = self.db.execute(query).scalar_one_or_none()

        if cart is None:
            cart = Cart(user_id=user_id)
            self.db.add(cart)
            self.db.commit()
            self.db.refresh(cart)

        return cart

    def add_item(self, user_id: UUID, payload: CartItemAdd) -> Cart:
        cart = self.get_or_create_cart(user_id)

        query = (
            select(ProductVariant)
            .join(Product)
            .where(
                ProductVariant.id == payload.variant_id,
                ProductVariant.deleted_at.is_(None),
                ProductVariant.is_active.is_(True),
                Product.deleted_at.is_(None),
                Product.status == ProductStatus.active,
            )
        )
        product_variant = self.db.execute(query).scalar_one_or_none()

        if product_variant is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Product variant not available",
            )

        query = select(CartItem).where(
            CartItem.cart_id == cart.id,
            CartItem.variant_id == product_variant.id,
        )
        existing_cart_item = self.db.execute(query).scalar_one_or_none()

        new_quantity = payload.quantity + (
            existing_cart_item.quantity if existing_cart_item else 0
        )

        if product_variant.stock_quantity < new_quantity:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Insufficient stock",
            )

        if existing_cart_item is not None:
            existing_cart_item.quantity = new_quantity
            existing_cart_item.unit_price_at_add = product_variant.price
        else:
            cart_item = CartItem(
                cart_id=cart.id,
                variant_id=product_variant.id,
                quantity=payload.quantity,
                unit_price_at_add=product_variant.price,
            )
            self.db.add(cart_item)

        self.db.commit()
        self.db.refresh(cart)

        return cart

    def update_item(
        self,
        user_id: UUID,
        item_id: UUID,
        payload: CartItemUpdate,
    ) -> Cart:
        cart = self.get_or_create_cart(user_id)

        query = select(CartItem).where(
            CartItem.id == item_id,
            CartItem.cart_id == cart.id,
        )
        cart_item = self.db.execute(query).scalar_one_or_none()

        if cart_item is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Cart item not found",
            )

        if cart_item.variant.stock_quantity < payload.quantity:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Insufficient stock",
            )

        cart_item.quantity = payload.quantity

        self.db.commit()
        self.db.refresh(cart)

        return cart

    def remove_item(self, user_id: UUID, item_id: UUID) -> Cart:
        cart = self.get_or_create_cart(user_id)

        query = select(CartItem).where(
            CartItem.id == item_id,
            CartItem.cart_id == cart.id,
        )
        cart_item = self.db.execute(query).scalar_one_or_none()

        if cart_item is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Cart item not found",
            )

        self.db.delete(cart_item)
        self.db.commit()
        self.db.refresh(cart)

        return cart

from uuid import UUID

from fastapi import HTTPException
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
        cart = self.db.execute(
            select(Cart).where(Cart.user_id == user_id)
        ).scalar_one_or_none()
        if cart is None:
            cart = Cart(user_id=user_id)
            self.db.add(cart)
            self.db.commit()
            self.db.refresh(cart)
        return cart

    def add_item(self, user_id: UUID, payload: CartItemAdd) -> Cart:
        cart = self.get_or_create_cart(user_id)
        variant = self.db.execute(
            select(ProductVariant)
            .join(Product)
            .where(
                ProductVariant.id == payload.variant_id,
                ProductVariant.deleted_at.is_(None),
                ProductVariant.is_active.is_(True),
                Product.deleted_at.is_(None),
                Product.status == ProductStatus.active,
            )
        ).scalar_one_or_none()
        if variant is None:
            raise HTTPException(status_code=404, detail="Product variant not available")

        existing = self.db.execute(
            select(CartItem).where(
                CartItem.cart_id == cart.id, CartItem.variant_id == variant.id
            )
        ).scalar_one_or_none()

        new_qty = payload.quantity + (existing.quantity if existing else 0)
        if variant.stock_quantity < new_qty:
            raise HTTPException(status_code=400, detail="Insufficient stock")

        if existing:
            existing.quantity = new_qty
            existing.unit_price_at_add = variant.price
        else:
            self.db.add(
                CartItem(
                    cart_id=cart.id,
                    variant_id=variant.id,
                    quantity=payload.quantity,
                    unit_price_at_add=variant.price,
                )
            )
        self.db.commit()
        self.db.refresh(cart)
        return cart

    def update_item(
        self, user_id: UUID, item_id: UUID, payload: CartItemUpdate
    ) -> Cart:
        cart = self.get_or_create_cart(user_id)
        item = self.db.execute(
            select(CartItem).where(CartItem.id == item_id, CartItem.cart_id == cart.id)
        ).scalar_one_or_none()
        if item is None:
            raise HTTPException(status_code=404, detail="Cart item not found")
        if item.variant.stock_quantity < payload.quantity:
            raise HTTPException(status_code=400, detail="Insufficient stock")
        item.quantity = payload.quantity
        self.db.commit()
        self.db.refresh(cart)
        return cart

    def remove_item(self, user_id: UUID, item_id: UUID) -> Cart:
        cart = self.get_or_create_cart(user_id)
        item = self.db.execute(
            select(CartItem).where(CartItem.id == item_id, CartItem.cart_id == cart.id)
        ).scalar_one_or_none()
        if item is None:
            raise HTTPException(status_code=404, detail="Cart item not found")
        self.db.delete(item)
        self.db.commit()
        self.db.refresh(cart)
        return cart

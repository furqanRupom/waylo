import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.models.catalog import Category, Product, ProductImage, ProductVariant
from app.models.enums import ProductStatus, StockReason
from app.models.inventory import StockMovement
from app.schemas.product import (
    ProductCreate,
    ProductImageCreate,
    ProductUpdate,
    StockAdjustRequest,
    VariantCreate,
    VariantUpdate,
)


class ProductService:
    def __init__(self, db: Session):
        self.db = db

    def _get_product_or_404(
        self, product_id: uuid.UUID, seller_id: uuid.UUID | None = None
    ) -> Product:

        query = select(Product).where(
            Product.id == product_id, Product.deleted_at.is_(None)
        )

        if seller_id is not None:
            query = query.where(Product.seller_id == seller_id)

        product = self.db.execute(query).scalar_one_or_none()

        if product is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Product not found"
            )

        return product

    def _get_variant_or_404(
        self,
        variant_id: uuid.UUID,
        product_id: uuid.UUID | None = None,
        seller_id: uuid.UUID | None = None,
    ) -> ProductVariant:
        query = select(ProductVariant).where(
            ProductVariant.id == variant_id, ProductVariant.deleted_at.is_(None)
        )
        if product_id is not None:
            query = query.where(ProductVariant.product_id == product_id)
        if seller_id is not None:
            query = query.join(Product).where(
                Product.seller_id == seller_id, Product.deleted_at.is_(None)
            )
        variant = self.db.execute(query).scalar_one_or_none()
        if variant is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Variant not found"
            )
        return variant

    def _validate_category(self, category_id: uuid.UUID) -> None:
        query = select(Category.id).where(
            Category.id == category_id,
            Category.is_active.is_(True),
        )

        result = self.db.execute(query)
        category = result.scalar_one_or_none()

        if category is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Category not found or inactive",
            )

    def create_product(
        self,
        payload: ProductCreate,
        seller_id: uuid.UUID,
    ) -> Product:
        self._validate_category(payload.category_id)

        product = Product(
            **payload.model_dump(),
            seller_id=seller_id,
        )

        try:
            self.db.add(product)
            self.db.commit()
            self.db.refresh(product)

        except IntegrityError:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Product slug already exists or violates a database constraint",
            )

        return product

    def get_products(self) -> list[Product]:
        query = (
            select(Product)
            .where(Product.deleted_at.is_(None))
            .order_by(Product.created_at.desc())
        )

        result = self.db.execute(query)

        return list(result.scalars().all())

    def get_product(self, product_id: uuid.UUID) -> Product:
        return self._get_product_or_404(product_id)

    def update_product(
        self,
        product_id: uuid.UUID,
        payload: ProductUpdate,
    ) -> Product:
        product = self._get_product_or_404(product_id)

        update_data = payload.model_dump(exclude_unset=True)

        # Prevent NULL values for non-nullable columns.
        non_nullable_fields = {
            "category_id",
            "title",
            "slug",
            "description",
            "status",
            "base_price",
            "currency",
        }

        for field in non_nullable_fields:
            if field in update_data and update_data[field] is None:
                raise HTTPException(
                    status_code=422,
                    detail=f"{field} cannot be null",
                )

        if "category_id" in update_data:
            self._validate_category(update_data["category_id"])

        for field, value in update_data.items():
            setattr(product, field, value)

        try:
            self.db.commit()
            self.db.refresh(product)

        except IntegrityError:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Product slug already exists or violates a database constraint",
            )

        return product

    def delete_product(self, product_id: uuid.UUID) -> None:
        product = self._get_product_or_404(product_id)

        # Soft delete
        product.deleted_at = datetime.now(timezone.utc)

        try:
            self.db.commit()

        except IntegrityError:
            self.db.rollback()
            raise HTTPException(
                status_code=409,
                detail="Unable to delete this product",
            )

    def list_seller_products(self, seller_id: uuid.UUID) -> list[Product]:
        query = (
            select(Product)
            .where(Product.seller_id == seller_id, Product.deleted_at.is_(None))
            .order_by(Product.created_at.desc())
        )
        return list(self.db.execute(query).scalars().all())

    def admin_set_product_status(
        self, product_id: uuid.UUID, status: ProductStatus, admin_id: uuid.UUID
    ) -> Product:
        product = self._get_product_or_404(product_id)
        old = product.status
        product.status = status
        audit_log = AuditLog(
            actor_id=admin_id,
            action="product.status_updated",
            entity_type="product",
            entity_id=product.id,
            metadata_={"from": old.value, "to": status.value},
        )
        self.db.add(audit_log)
        self.db.commit()
        self.db.refresh(product)
        return product

    def create_variant(
        self,
        seller_id: uuid.UUID,
        product_id: uuid.UUID,
        actor_id: uuid.UUID,
        payload: VariantCreate,
    ) -> ProductVariant:

        self._get_product_or_404(product_id, seller_id=seller_id)
        variant = ProductVariant(product_id=product_id, **payload.model_dump())

        try:
            stock_movement = StockMovement(
                variant_id=variant.id,
                delta=variant.stock_quantity,
                reason=StockReason.restock,
                actor_id=actor_id,
            )
            self.db.add(variant)
            self.db.flush()

            if variant.stock_quantity > 0:
                self.db.add(stock_movement)
            self.db.commit()
            self.db.refresh(variant)
        except IntegrityError:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="SKU already exists for this product",
            )
        return variant

    def update_variant(
        self,
        seller_id: uuid.UUID,
        product_id: uuid.UUID,
        variant_id: uuid.UUID,
        payload: VariantUpdate,
    ) -> ProductVariant:
        variant = self._get_variant_or_404(
            variant_id, product_id=product_id, seller_id=seller_id
        )
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(variant, field, value)
        try:
            self.db.commit()
            self.db.refresh(variant)
        except IntegrityError:
            self.db.rollback()
            raise HTTPException(
                status_code=409, detail="SKU already exists for this product"
            )
        return variant

    def delete_variant(
        self, seller_id: uuid.UUID, product_id: uuid.UUID, variant_id: uuid.UUID
    ) -> None:
        variant = self._get_variant_or_404(
            variant_id, product_id=product_id, seller_id=seller_id
        )
        variant.deleted_at = datetime.now(timezone.utc)
        self.db.commit()

    def adjust_stock(
        self,
        seller_id: uuid.UUID,
        variant_id: uuid.UUID,
        actor_id: uuid.UUID,
        payload: StockAdjustRequest,
    ) -> ProductVariant:
        if payload.delta == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Delta cannot be zero"
            )
        variant = self.db.execute(
            select(ProductVariant)
            .join(Product)
            .where(
                ProductVariant.id == variant_id,
                ProductVariant.deleted_at.is_(None),
                Product.seller_id == seller_id,
                Product.deleted_at.is_(None),
            )
            .with_for_update()
        ).scalar_one_or_none()
        if variant is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Variant not found"
            )
        new_qty = variant.stock_quantity + payload.delta
        if new_qty < 0:
            raise HTTPException(
                status_code=400, detail="Insufficient stock for adjustment"
            )
        variant.stock_quantity = new_qty

        stock_movement = StockMovement(
            variant_id=variant.id,
            delta=payload.delta,
            reason=payload.reason,
            actor_id=actor_id,
        )

        self.db.add(stock_movement)
        self.db.commit()
        self.db.refresh(variant)
        return variant

    def list_stock_movements(
        self, seller_id: uuid.UUID, variant_id: uuid.UUID
    ) -> list[StockMovement]:
        self._get_variant_or_404(variant_id, seller_id=seller_id)
        stmt = (
            select(StockMovement)
            .where(StockMovement.variant_id == variant_id)
            .order_by(StockMovement.created_at.desc())
        )
        return list(self.db.execute(stmt).scalars().all())

    def add_image(
        self, seller_id: uuid.UUID, product_id: uuid.UUID, payload: ProductImageCreate
    ) -> ProductImage:
        self._get_product_or_404(product_id, seller_id=seller_id)
        image = ProductImage(product_id=product_id, **payload.model_dump())
        try:
            self.db.add(image)
            self.db.commit()
            self.db.refresh(image)
        except IntegrityError:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Sort order already exists for this product",
            )
        return image

    def delete_image(
        self, seller_id: uuid.UUID, product_id: uuid.UUID, image_id: uuid.UUID
    ) -> None:
        self._get_product_or_404(product_id, seller_id=seller_id)
        image = self.db.execute(
            select(ProductImage).where(
                ProductImage.id == image_id, ProductImage.product_id == product_id
            )
        ).scalar_one_or_none()
        if image is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Image not found"
            )
        self.db.delete(image)
        self.db.commit()

import uuid
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.catalog import Category, Product
from app.schemas.product import ProductCreate, ProductUpdate


class ProductService:
    def __init__(self, db: Session):
        self.db = db

    def _get_product_or_404(self, product_id: uuid.UUID) -> Product:
        query = select(Product).where(
            Product.id == product_id,
            Product.deleted_at.is_(None),
        )

        result = self.db.execute(query)
        product = result.scalar_one_or_none()

        if product is None:
            raise HTTPException(
                status_code=404,
                detail="Product not found",
            )

        return product

    def _validate_category(self, category_id: uuid.UUID) -> None:
        query = select(Category.id).where(
            Category.id == category_id,
            Category.is_active.is_(True),
        )

        result = self.db.execute(query)
        category = result.scalar_one_or_none()

        if category is None:
            raise HTTPException(
                status_code=404,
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
                status_code=409,
                detail="Product slug already exists or violates a database constraint",
            )

        return product

    def get_products(self) -> list[Product]:
        statement = (
            select(Product)
            .where(Product.deleted_at.is_(None))
            .order_by(Product.created_at.desc())
        )

        result = self.db.execute(statement)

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
                status_code=409,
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

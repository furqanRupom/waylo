import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.catalog import Category
from app.schemas.category import CategoryCreate, CategoryUpdate


class CategoryService:
    def __init__(self, db: Session):
        self.db = db

    def _get_category_or_404(self, category_id: uuid.UUID) -> Category:
        query = select(Category).where(Category.id == category_id)
        category = self.db.execute(query).scalar_one_or_none()

        if category is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Category not found",
            )

        return category

    def _validate_parent(
        self,
        parent_id: uuid.UUID | None,
        category_id: uuid.UUID | None = None,
    ) -> None:
        if parent_id is None:
            return

        current_parent_id = parent_id

        while current_parent_id is not None:
            if current_parent_id == category_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="A category cannot be its own parent or descendant",
                )

            parent_category = self._get_category_or_404(current_parent_id)
            current_parent_id = parent_category.parent_id

    def create_category(self, payload: CategoryCreate) -> Category:
        self._validate_parent(payload.parent_id)

        category = Category(**payload.model_dump())

        try:
            self.db.add(category)
            self.db.commit()
            self.db.refresh(category)

        except IntegrityError:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Category slug already exists or violates a database constraint",
            )

        return category

    def get_categories(self) -> list[Category]:
        query = select(Category).order_by(
            Category.sort_order.asc(),
            Category.name.asc(),
        )
        categories = self.db.execute(query).scalars().all()

        return list(categories)

    def get_category(self, category_id: uuid.UUID) -> Category:
        return self._get_category_or_404(category_id)

    def update_category(
        self,
        category_id: uuid.UUID,
        payload: CategoryUpdate,
    ) -> Category:
        category = self._get_category_or_404(category_id)
        updated_data = payload.model_dump(exclude_unset=True)

        if "parent_id" in updated_data:
            self._validate_parent(
                parent_id=updated_data["parent_id"],
                category_id=category.id,
            )

        for field, value in updated_data.items():
            setattr(category, field, value)

        try:
            self.db.commit()
            self.db.refresh(category)

        except IntegrityError:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Category slug already exists or violates a database constraint",
            )

        return category

    def delete_category(self, category_id: uuid.UUID) -> None:
        category = self._get_category_or_404(category_id)

        try:
            self.db.delete(category)
            self.db.commit()

        except IntegrityError:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cannot delete this category because it is referenced by other records",
            )

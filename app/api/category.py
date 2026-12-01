from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from starlette import status

from app.core.dependencics import require_admin, require_admin_or_user
from app.db.database import get_db
from app.models.user import User
from app.schemas.category import CategoryCreate, CategoryRead, CategoryUpdate
from app.services.category_service import CategoryService

router = APIRouter(prefix="/categories", tags=["categories"])


@router.post(
    "/",
    response_model=CategoryRead,
    status_code=status.HTTP_201_CREATED,
)
def create_category(
    payload: CategoryCreate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_admin)],
):
    service = CategoryService(db)
    return service.create_category(payload)


@router.get(
    "/",
    response_model=list[CategoryRead],
    status_code=status.HTTP_200_OK,
)
def get_categories(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_admin_or_user)],
):
    service = CategoryService(db)
    return service.get_categories()


@router.get(
    "/{category_id}",
    response_model=CategoryRead,
    status_code=status.HTTP_200_OK,
)
def get_category(
    category_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_admin_or_user)],
):
    service = CategoryService(db)
    return service.get_category(category_id)


@router.patch(
    "/{category_id}",
    response_model=CategoryRead,
    status_code=status.HTTP_200_OK,
)
def update_category(
    category_id: UUID,
    payload: CategoryUpdate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_admin)],
):
    service = CategoryService(db)
    return service.update_category(category_id, payload)


@router.delete(
    "/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_category(
    category_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_admin)],
):
    service = CategoryService(db)
    service.delete_category(category_id)

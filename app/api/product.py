from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from starlette import status

from app.core.dependencies import (
    get_current_user,
    require_admin,
    require_admin_or_user,
    require_seller,
    require_user,
)
from app.db.database import get_db
from app.models.enums import ProductStatus
from app.models.seller import Seller
from app.models.user import User
from app.schemas.product import (
    ProductCreate,
    ProductImageCreate,
    ProductImageRead,
    ProductRead,
    ProductUpdate,
    StockAdjustRequest,
    StockMovementRead,
    VariantCreate,
    VariantRead,
    VariantUpdate,
)
from app.services.product_service import ProductService

router = APIRouter(prefix="/products", tags=["products"])


@router.post(
    "/",
    response_model=ProductRead,
    status_code=status.HTTP_201_CREATED,
)
def create_product(
    payload: ProductCreate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_admin)],
    seller: Annotated[Seller, Depends(require_seller)],
):
    service = ProductService(db)
    return service.create_product(payload, seller.id)


@router.get(
    "/",
    response_model=list[ProductRead],
    status_code=status.HTTP_200_OK,
)
def get_products(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_admin_or_user)],
):
    service = ProductService(db)
    return service.get_products()


@router.get(
    "/{product_id}",
    response_model=ProductRead,
    status_code=status.HTTP_200_OK,
)
def get_product(
    product_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_admin_or_user)],
):
    service = ProductService(db)
    return service.get_product(product_id)


@router.patch(
    "/{product_id}",
    response_model=ProductRead,
    status_code=status.HTTP_200_OK,
)
def update_product(
    product_id: UUID,
    payload: ProductUpdate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_admin)],
):
    service = ProductService(db)
    return service.update_product(product_id, payload)


@router.delete(
    "/{product_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_product(
    product_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_admin)],
):
    service = ProductService(db)
    service.delete_product(product_id)


@router.get("/seller", response_model=list[ProductRead])
def list_seller_products(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    seller: Annotated[Seller, Depends(require_seller)],
):
    service = ProductService(db)
    return service.list_seller_products(seller.id)


@router.patch("/{product_id}/status", response_model=ProductRead)
def admin_set_product_status(
    product_id: UUID,
    new_status: ProductStatus,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(require_admin)],
):
    service = ProductService(db)
    return service.admin_set_product_status(product_id, new_status, admin.id)


@router.post(
    "/seller/{product_id}/variants",
    response_model=VariantRead,
    status_code=status.HTTP_201_CREATED,
)
def create_variant(
    product_id: UUID,
    payload: VariantCreate,
    db: Annotated[Session, Depends(get_db)],
    seller: Annotated[Seller, Depends(require_seller)],
):
    service = ProductService(db)
    return service.create_variant(seller.id, product_id, seller.user_id, payload)


@router.patch("/seller/{product_id}/variants/{variant_id}", response_model=VariantRead)
def update_variant(
    product_id: UUID,
    variant_id: UUID,
    payload: VariantUpdate,
    db: Annotated[Session, Depends(get_db)],
    seller: Annotated[Seller, Depends(require_seller)],
):
    service = ProductService(db)
    return service.update_variant(seller.id, product_id, variant_id, payload)


@router.delete(
    "/seller/{product_id}/variants/{variant_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_variant(
    product_id: UUID,
    variant_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    seller: Annotated[Seller, Depends(require_seller)],
):
    ProductService(db).delete_variant(seller.id, product_id, variant_id)


@router.post("/seller/variants/{variant_id}/stock", response_model=VariantRead)
def adjust_stock(
    variant_id: UUID,
    payload: StockAdjustRequest,
    db: Annotated[Session, Depends(get_db)],
    seller: Annotated[Seller, Depends(require_seller)],
):
    service = ProductService(db)
    return service.adjust_stock(seller.id, variant_id, seller.user_id, payload)


@router.get(
    "/seller/variants/{variant_id}/movements", response_model=list[StockMovementRead]
)
def list_stock_movements(
    variant_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    seller: Annotated[Seller, Depends(require_seller)],
):
    service = ProductService(db)
    return service.list_stock_movements(seller.id, variant_id)


@router.post(
    "/seller/{product_id}/images",
    response_model=ProductImageRead,
    status_code=status.HTTP_201_CREATED,
)
def add_image(
    product_id: UUID,
    payload: ProductImageCreate,
    db: Annotated[Session, Depends(get_db)],
    seller: Annotated[Seller, Depends(require_seller)],
):
    service = ProductService(db)
    return service.add_image(seller.id, product_id, payload)


@router.delete(
    "/seller/{product_id}/images/{image_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_image(
    product_id: UUID,
    image_id: UUID,
    db: Annotated[Session, Depends(get_db)],
    seller: Annotated[Seller, Depends(require_seller)],
):
    ProductService(db).delete_image(seller.id, product_id, image_id)

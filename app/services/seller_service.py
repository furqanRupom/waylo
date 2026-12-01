import uuid
from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.models.enums import SellerStatus
from app.models.seller import Seller
from app.schemas.seller import SellerApply, SellerStatusUpdate, SellerUpdate


class SellerService:
    def __init__(self, db: Session):
        self.db = db

    def check_seller(self, user_id: uuid.UUID):
        query = select(Seller).where(
            Seller.user_id == user_id,
            Seller.deleted_at.is_(None),
        )

        seller = self.db.execute(query).scalar_one_or_none()

        if seller is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Seller account not found",
            )

        if seller.status != SellerStatus.approved:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Seller account is {seller.status.value}",
            )

        return seller

    def apply(self, user_id: UUID, payload: SellerApply) -> Seller:
        query = select(Seller).where(
            Seller.user_id == user_id,
            Seller.deleted_at.is_(None),
        )

        existing_seller = self.db.execute(query).scalar_one_or_none()

        if existing_seller is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="User already has a seller profile",
            )

        seller = Seller(
            user_id=user_id,
            status=SellerStatus.pending,
            **payload.model_dump(),
        )

        try:
            self.db.add(seller)
            self.db.commit()
            self.db.refresh(seller)

        except IntegrityError:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Store name or slug already exists",
            )

        return seller

    def get_my_seller(self, user_id: UUID) -> Seller:
        query = select(Seller).where(
            Seller.user_id == user_id,
            Seller.deleted_at.is_(None),
        )

        seller = self.db.execute(query).scalar_one_or_none()

        if seller is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Seller profile not found",
            )

        return seller

    def update_my_seller(
        self,
        seller_id: uuid.UUID,
        payload: SellerUpdate,
    ) -> Seller:
        query = select(Seller).where(
            Seller.user_id == seller_id,
            Seller.deleted_at.is_(None),
        )

        existing_seller = self.db.execute(query).scalar_one_or_none()

        if existing_seller is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Seller account not found",
            )

        if existing_seller.status != SellerStatus.approved:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Seller account is {existing_seller.status.value}",
            )

        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(existing_seller, field, value)

        try:
            self.db.commit()
            self.db.refresh(existing_seller)

        except IntegrityError:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Store name already exists",
            )

        return existing_seller

    def get_by_slug(self, slug: str) -> Seller:
        query = select(Seller).where(
            Seller.slug == slug,
            Seller.status == SellerStatus.approved,
            Seller.deleted_at.is_(None),
        )

        seller = self.db.execute(query).scalar_one_or_none()

        if seller is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Seller not found",
            )

        return seller

    def list_sellers(
        self,
        status_filter: SellerStatus | None = None,
    ) -> list[Seller]:
        query = select(Seller).where(Seller.deleted_at.is_(None))

        if status_filter is not None:
            query = query.where(Seller.status == status_filter)

        query = query.order_by(Seller.created_at.desc())

        return list(self.db.execute(query).scalars().all())

    def update_status(
        self,
        seller_id: UUID,
        payload: SellerStatusUpdate,
        admin_id: UUID,
    ) -> Seller:
        query = select(Seller).where(
            Seller.id == seller_id,
            Seller.deleted_at.is_(None),
        )

        seller = self.db.execute(query).scalar_one_or_none()

        if seller is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Seller not found",
            )

        old_status = seller.status
        seller.status = payload.status
        seller.status_reason = payload.status_reason

        if payload.status == SellerStatus.approved and seller.approved_at is None:
            seller.approved_at = datetime.now(timezone.utc)

        audit_log = AuditLog(
            actor_id=admin_id,
            action="seller.status_updated",
            entity_type="seller",
            entity_id=seller.id,
            metadata_={
                "from": old_status.value,
                "to": payload.status.value,
                "reason": payload.status_reason,
            },
        )

        self.db.add(audit_log)
        self.db.commit()
        self.db.refresh(seller)

        return seller

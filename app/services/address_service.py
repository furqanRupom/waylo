from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.address import Address
from app.schemas.address import AddressCreate, AddressUpdate


class AddressService:
    def __init__(self, db: Session):
        self.db = db

    def _get_own_or_404(self, user_id: UUID, address_id: UUID) -> Address:
        address = self.db.execute(
            select(Address).where(
                Address.id == address_id,
                Address.user_id == user_id,
                Address.deleted_at.is_(None),
            )
        ).scalar_one_or_none()
        if address is None:
            raise HTTPException(status_code=404, detail="Address not found")
        return address

    def _clear_default(self, user_id: UUID) -> None:
        self.db.execute(
            update(Address)
            .where(
                Address.user_id == user_id,
                Address.is_default.is_(True),
                Address.deleted_at.is_(None),
            )
            .values(is_default=False)
        )

    def create_address(self, user_id: UUID, payload: AddressCreate) -> Address:
        if payload.is_default:
            self._clear_default(user_id)
        address = Address(user_id=user_id, **payload.model_dump())
        self.db.add(address)
        self.db.commit()
        self.db.refresh(address)
        return address

    def list_addresses(self, user_id: UUID) -> list[Address]:
        result = self.db.execute(
            select(Address)
            .where(Address.user_id == user_id, Address.deleted_at.is_(None))
            .order_by(Address.is_default.desc(), Address.created_at.desc())
        )
        return list(result.scalars().all())

    def update_address(
        self, user_id: UUID, address_id: UUID, payload: AddressUpdate
    ) -> Address:
        address = self._get_own_or_404(user_id, address_id)
        data = payload.model_dump(exclude_unset=True)
        if data.get("is_default") is True:
            self._clear_default(user_id)
        for field, value in data.items():
            setattr(address, field, value)
        self.db.commit()
        self.db.refresh(address)
        return address

    def delete_address(self, user_id: UUID, address_id: UUID) -> None:
        address = self._get_own_or_404(user_id, address_id)
        address.deleted_at = datetime.now(timezone.utc)
        address.is_default = False
        self.db.commit()

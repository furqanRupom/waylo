import uuid
from datetime import timedelta
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import create_access_token, get_password_hash, verify_password
from app.models.user import User
from app.schemas.user import TokenPayload, UserCreate, UserLogin


class AuthService:
    def __init__(self, db: Session):
        self.db = db

    def get_user_by_email(self, email: str):
        return self.db.execute(
            select(User).where(User.email == email, User.deleted_at.is_(None))
        ).scalar_one_or_none()

    def find_by_id(self, user_id: uuid.UUID) -> User:
        user = self.db.execute(
            select(User).where(User.id == user_id, User.deleted_at.is_(None))
        ).scalar_one_or_none()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User does not exist",
            )
        return user

    def authenticate_user(self, payload: UserLogin) -> Optional[User]:
        user = self.get_user_by_email(payload.email)
        if not user:
            return None
        if not verify_password(payload.password, user.password_hash):
            return None
        return user

    def register(self, payload: UserCreate) -> User:
        existing_user = self.get_user_by_email(payload.email)

        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A user with this email already exists",
            )

        new_user = User(
            full_name=payload.full_name,
            email=payload.email,
            password_hash=get_password_hash(payload.password),
            phone=payload.phone if payload.phone else "",
        )
        try:
            self.db.add(new_user)
            self.db.commit()
            self.db.refresh(new_user)
        except IntegrityError:
            self.db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A user with this email already exists",
            )
        except Exception:
            self.db.rollback()
            raise

        return new_user

    def login(self, payload: UserLogin) -> tuple[User, str]:
        user = self.authenticate_user(payload)

        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Incorrect email or password",
                headers={"WWW-Authenticate": "Bearer"},
            )
        access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            data=TokenPayload(
                email=payload.email, user_id=user.id, role=user.role.value
            ),
            expires_delta=access_token_expires,
        )
        return user, access_token

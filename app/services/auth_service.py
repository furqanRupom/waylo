import hashlib
import hmac
import secrets
import uuid
from datetime import timedelta
from typing import Optional

from fastapi import BackgroundTasks, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.mail import send_otp_email
from app.core.redis_client import redis_client
from app.core.security import create_access_token, get_password_hash, verify_password
from app.models.user import User
from app.schemas.user import (
    ForgotPasswordRequest,
    MessageResponse,
    ResetPasswordRequest,
    TokenPayload,
    UserCreate,
    UserLogin,
)

OTP_TTL_SECONDS = 600  # 10 minutes
OTP_COOLDOWN_SECONDS = 60  # 1 minute between requests
OTP_MAX_ATTEMPTS = 5


def _hash_otp(email: str, otp: str) -> str:
    return hashlib.sha256(f"{email}:{otp}".encode()).hexdigest()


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

    def forgot_password(
        self, payload: ForgotPasswordRequest, background_tasks: BackgroundTasks
    ) -> MessageResponse:
        normalized_email = payload.email.strip().lower()
        generic_response = MessageResponse(
            message="If an account exists with that email, an OTP has been sent."
        )

        cooldown_key = f"pwd_reset_cooldown:{normalized_email}"
        if redis_client.exists(cooldown_key):
            raise HTTPException(
                status_code=429,
                detail="Please wait before requesting another OTP",
            )

        user = self.db.execute(
            select(User).where(
                func.lower(User.email) == normalized_email,
                User.deleted_at.is_(None),
                User.is_active.is_(True),
            )
        ).scalar_one_or_none()

        if user is None:
            return generic_response

        otp = f"{secrets.randbelow(1_000_000):06d}"
        otp_key = f"pwd_reset_otp:{normalized_email}"
        attempts_key = f"pwd_reset_attempts:{normalized_email}"

        redis_client.set(otp_key, _hash_otp(normalized_email, otp), ex=OTP_TTL_SECONDS)
        redis_client.set(attempts_key, "0", ex=OTP_TTL_SECONDS)
        redis_client.set(cooldown_key, "1", ex=OTP_COOLDOWN_SECONDS)

        background_tasks.add_task(
            send_otp_email,
            user.full_name,
            normalized_email,
            otp,
        )
        return generic_response

    def reset_password(self, payload: ResetPasswordRequest) -> MessageResponse:
        normalized_email = payload.email.strip().lower()
        otp_key = f"pwd_reset_otp:{normalized_email}"
        attempts_key = f"pwd_reset_attempts:{normalized_email}"

        stored_hash = redis_client.get(otp_key)
        if stored_hash is None:
            raise HTTPException(status_code=400, detail="OTP expired or invalid")

        attempts = redis_client.incr(attempts_key)
        if attempts is not None and attempts > OTP_MAX_ATTEMPTS:
            redis_client.delete(otp_key)
            redis_client.delete(attempts_key)
            raise HTTPException(
                status_code=429,
                detail="Too many failed OTP attempts. Please request a new OTP.",
            )

        expected_hash = _hash_otp(normalized_email, payload.otp)
        if not hmac.compare_digest(stored_hash, expected_hash):
            raise HTTPException(status_code=400, detail="Invalid OTP")

        user = self.db.execute(
            select(User).where(
                func.lower(User.email) == normalized_email,
                User.deleted_at.is_(None),
                User.is_active.is_(True),
            )
        ).scalar_one_or_none()

        if user is None:
            raise HTTPException(status_code=404, detail="User not found")

        user.password_hash = get_password_hash(payload.new_password)
        self.db.commit()

        redis_client.delete(otp_key)
        redis_client.delete(attempts_key)
        redis_client.delete(f"pwd_reset_cooldown:{normalized_email}")

        return MessageResponse(message="Password has been reset successfully")

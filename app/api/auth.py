from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from starlette import status

from app.db.database import get_db
from app.models.user import User
from app.schemas.user import Token, UserCreate, UserLogin, UserRead
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
)
async def register_user(
    payload: UserCreate,
    db: Annotated[Session, Depends(get_db)],
):
    service = AuthService(db)
    return service.register(payload)


@router.post(
    "/login",
    response_model=Token,
    status_code=status.HTTP_200_OK,
)
async def login_user(
    payload: UserLogin,
    db: Annotated[Session, Depends(get_db)],
):
    service = AuthService(db)
    user, access_token = service.login(payload)

    return Token(
        access_token=access_token,
        token_type="bearer",
    )

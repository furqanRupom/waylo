from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import PermissionChecker, verify_token
from app.db.database import get_db
from app.models.user import User, UserRole
from app.services.auth_service import AuthService
from app.services.seller_service import SellerService

security = HTTPBearer()


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """Get current authenticated user from JWT token."""
    token = credentials.credentials

    payload = verify_token(token)
    raw_email = payload.get("email")
    raw_id = payload.get("user_id")
    if raw_email is None or raw_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    auth_service = AuthService(db)
    user = auth_service.get_user_by_email(str(raw_email))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


def get_current_active_user(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Get current active user"""
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is not active",
        )
    if current_user.deleted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deleted",
        )
    return current_user


def require_role(*roles: UserRole):
    """Dependency factory to require specific roles."""

    def role_checker(
        current_user: Annotated[User, Depends(get_current_active_user)],
    ) -> User:
        PermissionChecker.require_role(current_user.role, list(roles))
        return current_user

    return role_checker


def require_permission(permission: str):
    """Dependency factory to require specific permissions."""

    def permission_checker(
        current_user: Annotated[User, Depends(get_current_active_user)],
    ) -> User:
        PermissionChecker.require_permission(current_user.role, permission)
        return current_user

    return permission_checker


def require_roles(roles: list[UserRole]):
    """Require a specific role for the current user."""

    def dep(current_user: Annotated[User, Depends(get_current_active_user)]):
        PermissionChecker.require_role(current_user.role, list(roles))
        return current_user

    return dep


def require_seller(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
):
    service = SellerService(db)
    return service.check_seller(current_user.id)


require_admin = require_roles([UserRole.admin])
require_user = require_roles([UserRole.customer])
require_admin_or_user = require_roles([UserRole.admin, UserRole.customer])

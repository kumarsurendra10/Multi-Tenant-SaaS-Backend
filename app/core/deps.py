"""
Reusable FastAPI dependencies:
- get_current_user: decodes JWT, loads the User, confirms still active
- require_role: RBAC gate, e.g. Depends(require_role(UserRole.ADMIN, UserRole.OWNER))
- get_current_org_id: pulls org_id straight from the JWT (no extra DB hit) -
  this is THE tenant isolation primitive. Every tenant-scoped query in
  crud/*.py takes this as a mandatory filter, so a user literally cannot
  construct a request that touches another org's rows.
"""
import uuid
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_token
from app.database import get_db
from app.models.user import User, UserRole

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def _decode_or_401(token: str) -> dict:
    try:
        payload = decode_token(token)
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if payload.get("type") != "access":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not an access token")
    return payload


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    payload = _decode_or_401(token)
    user_id = payload.get("sub")
    user = await db.get(User, uuid.UUID(user_id))
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")
    return user


def get_current_org_id(token: Annotated[str, Depends(oauth2_scheme)]) -> uuid.UUID:
    """Tenant id straight from the signed token - cheap and tamper-proof."""
    payload = _decode_or_401(token)
    return uuid.UUID(payload["org_id"])


def require_role(*allowed_roles: UserRole):
    """
    Dependency factory for RBAC.
    Usage: Depends(require_role(UserRole.OWNER, UserRole.ADMIN))
    """
    async def _checker(current_user: Annotated[User, Depends(get_current_user)]) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires one of roles: {[r.value for r in allowed_roles]}",
            )
        return current_user
    return _checker

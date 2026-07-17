from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from jose import JWTError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    verify_password,
)
from app.crud.organization import create_organization, get_org_by_slug
from app.crud.user import create_user, get_user_by_email_in_org
from app.database import get_db
from app.models.user import UserRole
from app.schemas.auth import LoginRequest, RefreshRequest, SignupRequest, TokenResponse

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/signup", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def signup(payload: SignupRequest, db: Annotated[AsyncSession, Depends(get_db)]):
    """
    Creates a brand new tenant (Organization) plus its first user, who
    is automatically the OWNER. This is the tenant onboarding entrypoint.
    """
    org = await create_organization(db, payload.organization_name)

    user = await create_user(
        db,
        organization_id=org.id,
        email=payload.email,
        password=payload.password,
        full_name=payload.full_name,
        role=UserRole.OWNER,
    )
    await db.commit()

    access = create_access_token(str(user.id), str(org.id), user.role.value)
    refresh = create_refresh_token(str(user.id), str(org.id), user.role.value)
    return TokenResponse(access_token=access, refresh_token=refresh)


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, db: Annotated[AsyncSession, Depends(get_db)]):
    """Login is scoped to one organization (identified by slug) at a time."""
    org = await get_org_by_slug(db, payload.organization_slug)
    if org is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    user = await get_user_by_email_in_org(db, payload.email, org.id)
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account disabled")

    access = create_access_token(str(user.id), str(org.id), user.role.value)
    refresh = create_refresh_token(str(user.id), str(org.id), user.role.value)
    return TokenResponse(access_token=access, refresh_token=refresh)


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(payload: RefreshRequest):
    """Exchange a valid refresh token for a new access + refresh pair."""
    try:
        data = decode_token(payload.refresh_token)
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

    if data.get("type") != "refresh":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not a refresh token")

    access = create_access_token(data["sub"], data["org_id"], data["role"])
    new_refresh = create_refresh_token(data["sub"], data["org_id"], data["role"])
    return TokenResponse(access_token=access, refresh_token=new_refresh)

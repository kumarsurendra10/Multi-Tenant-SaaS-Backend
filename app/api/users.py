import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_org_id, get_current_user, require_role
from app.crud.user import create_user, get_user_by_email_in_org, get_user_in_org, list_users_in_org
from app.database import get_db
from app.models.user import User, UserRole
from app.schemas.user import UserInvite, UserOut, UserRoleUpdate

router = APIRouter(prefix="/api/users", tags=["users"])


@router.get("/me", response_model=UserOut)
async def read_own_profile(current_user: Annotated[User, Depends(get_current_user)]):
    return current_user


@router.get("", response_model=list[UserOut])
async def list_org_users(
    db: Annotated[AsyncSession, Depends(get_db)],
    org_id: Annotated[uuid.UUID, Depends(get_current_org_id)],
    _: Annotated[User, Depends(get_current_user)],
):
    """Any authenticated member can see their own org's team roster."""
    return await list_users_in_org(db, org_id)


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def invite_user(
    payload: UserInvite,
    db: Annotated[AsyncSession, Depends(get_db)],
    org_id: Annotated[uuid.UUID, Depends(get_current_org_id)],
    _: Annotated[User, Depends(require_role(UserRole.OWNER, UserRole.ADMIN))],
):
    """Only OWNER/ADMIN can invite new users into the org."""
    existing = await get_user_by_email_in_org(db, payload.email, org_id)
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered in this organization")

    user = await create_user(
        db,
        organization_id=org_id,
        email=payload.email,
        password=payload.password,
        full_name=payload.full_name,
        role=payload.role,
    )
    await db.commit()
    return user


@router.patch("/{user_id}/role", response_model=UserOut)
async def change_user_role(
    user_id: uuid.UUID,
    payload: UserRoleUpdate,
    db: Annotated[AsyncSession, Depends(get_db)],
    org_id: Annotated[uuid.UUID, Depends(get_current_org_id)],
    _: Annotated[User, Depends(require_role(UserRole.OWNER))],
):
    """Only OWNER can change roles - most sensitive RBAC action."""
    user = await get_user_in_org(db, user_id, org_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    user.role = payload.role
    await db.commit()
    await db.refresh(user)
    return user

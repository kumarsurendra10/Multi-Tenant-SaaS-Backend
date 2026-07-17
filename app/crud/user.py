import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models.user import User, UserRole


async def get_user_by_email_in_org(db: AsyncSession, email: str, organization_id: uuid.UUID) -> User | None:
    """Email uniqueness is scoped PER ORGANIZATION, not global."""
    result = await db.execute(
        select(User).where(User.email == email, User.organization_id == organization_id)
    )
    return result.scalar_one_or_none()


async def create_user(
    db: AsyncSession,
    organization_id: uuid.UUID,
    email: str,
    password: str,
    full_name: str | None,
    role: UserRole,
) -> User:
    user = User(
        organization_id=organization_id,
        email=email,
        hashed_password=hash_password(password),
        full_name=full_name,
        role=role,
    )
    db.add(user)
    await db.flush()
    return user


async def list_users_in_org(db: AsyncSession, organization_id: uuid.UUID) -> list[User]:
    """ALWAYS filtered by organization_id - this is the tenant isolation boundary."""
    result = await db.execute(select(User).where(User.organization_id == organization_id))
    return list(result.scalars().all())


async def get_user_in_org(db: AsyncSession, user_id: uuid.UUID, organization_id: uuid.UUID) -> User | None:
    """
    Fetch a user by id, but ONLY if it belongs to organization_id.
    This is what stops org A's admin from editing org B's user by
    guessing/enumerating a UUID.
    """
    result = await db.execute(
        select(User).where(User.id == user_id, User.organization_id == organization_id)
    )
    return result.scalar_one_or_none()

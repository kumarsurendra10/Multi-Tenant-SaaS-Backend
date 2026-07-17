import re
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.organization import Organization


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or uuid.uuid4().hex[:8]


async def get_org_by_slug(db: AsyncSession, slug: str) -> Organization | None:
    result = await db.execute(select(Organization).where(Organization.slug == slug))
    return result.scalar_one_or_none()


async def create_organization(db: AsyncSession, name: str) -> Organization:
    base_slug = slugify(name)
    slug = base_slug
    suffix = 1
    # Ensure slug uniqueness even if two orgs share a similar name
    while await get_org_by_slug(db, slug) is not None:
        suffix += 1
        slug = f"{base_slug}-{suffix}"

    org = Organization(name=name, slug=slug)
    db.add(org)
    await db.flush()
    return org

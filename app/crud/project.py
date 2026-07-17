import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.project import Project


async def create_project(
    db: AsyncSession, organization_id: uuid.UUID, created_by_id: uuid.UUID, name: str, description: str | None
) -> Project:
    project = Project(
        organization_id=organization_id,
        created_by_id=created_by_id,
        name=name,
        description=description,
    )
    db.add(project)
    await db.flush()
    return project


async def list_projects_in_org(db: AsyncSession, organization_id: uuid.UUID) -> list[Project]:
    result = await db.execute(select(Project).where(Project.organization_id == organization_id))
    return list(result.scalars().all())


async def get_project_in_org(db: AsyncSession, project_id: uuid.UUID, organization_id: uuid.UUID) -> Project | None:
    """organization_id filter is mandatory -> cross-tenant reads are impossible even with a known/guessed UUID."""
    result = await db.execute(
        select(Project).where(Project.id == project_id, Project.organization_id == organization_id)
    )
    return result.scalar_one_or_none()


async def delete_project(db: AsyncSession, project: Project) -> None:
    await db.delete(project)
    await db.flush()

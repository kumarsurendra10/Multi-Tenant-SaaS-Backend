import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_org_id, get_current_user, require_role
from app.crud.project import create_project, delete_project, get_project_in_org, list_projects_in_org
from app.database import get_db
from app.models.user import User, UserRole
from app.schemas.project import ProjectCreate, ProjectOut

router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.get("", response_model=list[ProjectOut])
async def list_projects(
    db: Annotated[AsyncSession, Depends(get_db)],
    org_id: Annotated[uuid.UUID, Depends(get_current_org_id)],
    _: Annotated[User, Depends(get_current_user)],
):
    return await list_projects_in_org(db, org_id)


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
async def create_new_project(
    payload: ProjectCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    org_id: Annotated[uuid.UUID, Depends(get_current_org_id)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    project = await create_project(db, org_id, current_user.id, payload.name, payload.description)
    await db.commit()
    return project


@router.get("/{project_id}", response_model=ProjectOut)
async def get_project(
    project_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    org_id: Annotated[uuid.UUID, Depends(get_current_org_id)],
    _: Annotated[User, Depends(get_current_user)],
):
    project = await get_project_in_org(db, project_id, org_id)
    if project is None:
        # Deliberately 404, not 403: we don't want to reveal to a caller
        # from another tenant that this ID even exists.
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_project(
    project_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    org_id: Annotated[uuid.UUID, Depends(get_current_org_id)],
    _: Annotated[User, Depends(require_role(UserRole.OWNER, UserRole.ADMIN))],
):
    project = await get_project_in_org(db, project_id, org_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    await delete_project(db, project)
    await db.commit()

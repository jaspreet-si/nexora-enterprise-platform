"""Teams, projects, tasks, and workflows."""

from __future__ import annotations

import uuid

from app.core.exceptions import ForbiddenError, NotFoundError
from app.infrastructure.database.models.workspace import (
    ProjectModel,
    TaskModel,
    TeamMembershipModel,
    TeamModel,
    WorkflowModel,
    WorkflowStateModel,
    WorkflowTransitionModel,
)
from app.modules.audit.application.service import AuditService
from app.modules.authorization.application.service import AuthorizationService
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


class WorkspaceService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._audit = AuditService(session)
        self._authz = AuthorizationService(session)

    async def _require(self, user_id: uuid.UUID, org_id: uuid.UUID, perm: str) -> None:
        if not await self._authz.user_has_permission(user_id, org_id, perm):
            raise ForbiddenError()

    # Teams
    async def create_team(
        self, user_id: uuid.UUID, org_id: uuid.UUID, name: str, description: str | None = None
    ) -> TeamModel:
        await self._require(user_id, org_id, "team.write")
        team = TeamModel(organization_id=org_id, name=name, description=description)
        self._session.add(team)
        await self._session.flush()
        self._session.add(TeamMembershipModel(team_id=team.id, user_id=user_id))
        await self._session.commit()
        await self._session.refresh(team)
        return team

    async def list_teams(self, org_id: uuid.UUID) -> list[TeamModel]:
        rows = await self._session.scalars(
            select(TeamModel).where(TeamModel.organization_id == org_id)
        )
        return list(rows.all())

    async def get_team(self, team_id: uuid.UUID, org_id: uuid.UUID) -> TeamModel:
        team = await self._session.get(TeamModel, team_id)
        if team is None or team.organization_id != org_id:
            raise NotFoundError("Team not found")
        return team

    # Projects
    async def create_project(
        self,
        user_id: uuid.UUID,
        org_id: uuid.UUID,
        *,
        key: str,
        name: str,
        description: str | None = None,
        team_id: uuid.UUID | None = None,
    ) -> ProjectModel:
        await self._require(user_id, org_id, "project.write")
        wf = await self._session.scalar(
            select(WorkflowModel).where(
                WorkflowModel.organization_id == org_id, WorkflowModel.is_default.is_(True)
            )
        )
        project = ProjectModel(
            organization_id=org_id,
            team_id=team_id,
            workflow_id=wf.id if wf else None,
            key=key.upper(),
            name=name,
            description=description,
        )
        self._session.add(project)
        await self._session.flush()
        await self._audit.record(
            action="project.created",
            resource_type="project",
            resource_id=str(project.id),
            organization_id=org_id,
            actor_user_id=user_id,
        )
        await self._session.commit()
        await self._session.refresh(project)
        return project

    async def list_projects(self, org_id: uuid.UUID) -> list[ProjectModel]:
        rows = await self._session.scalars(
            select(ProjectModel).where(ProjectModel.organization_id == org_id)
        )
        return list(rows.all())

    async def get_project(self, project_id: uuid.UUID, org_id: uuid.UUID) -> ProjectModel:
        project = await self._session.get(ProjectModel, project_id)
        if project is None or project.organization_id != org_id:
            raise NotFoundError("Project not found")
        return project

    async def update_project(
        self,
        user_id: uuid.UUID,
        org_id: uuid.UUID,
        project_id: uuid.UUID,
        *,
        name: str | None = None,
        description: str | None = None,
        status: str | None = None,
    ) -> ProjectModel:
        await self._require(user_id, org_id, "project.write")
        project = await self.get_project(project_id, org_id)
        if name is not None:
            project.name = name
        if description is not None:
            project.description = description
        if status is not None:
            project.status = status
        await self._session.commit()
        await self._session.refresh(project)
        return project

    async def delete_project(
        self, user_id: uuid.UUID, org_id: uuid.UUID, project_id: uuid.UUID
    ) -> None:
        await self._require(user_id, org_id, "project.write")
        project = await self.get_project(project_id, org_id)
        await self._session.delete(project)
        await self._session.commit()

    # Tasks
    async def create_task(
        self,
        user_id: uuid.UUID,
        org_id: uuid.UUID,
        project_id: uuid.UUID,
        *,
        title: str,
        description: str | None = None,
    ) -> TaskModel:
        await self._require(user_id, org_id, "task.write")
        project = await self.get_project(project_id, org_id)
        state_id = None
        if project.workflow_id:
            state = await self._session.scalar(
                select(WorkflowStateModel)
                .where(WorkflowStateModel.workflow_id == project.workflow_id)
                .order_by(WorkflowStateModel.position)
                .limit(1)
            )
            state_id = state.id if state else None
        task = TaskModel(
            project_id=project_id,
            organization_id=org_id,
            title=title,
            description=description,
            workflow_state_id=state_id,
        )
        self._session.add(task)
        await self._session.commit()
        await self._session.refresh(task)
        return task

    async def list_tasks(self, org_id: uuid.UUID, project_id: uuid.UUID) -> list[TaskModel]:
        await self.get_project(project_id, org_id)
        rows = await self._session.scalars(
            select(TaskModel).where(
                TaskModel.project_id == project_id, TaskModel.organization_id == org_id
            )
        )
        return list(rows.all())

    async def get_task(self, task_id: uuid.UUID, org_id: uuid.UUID) -> TaskModel:
        task = await self._session.get(TaskModel, task_id)
        if task is None or task.organization_id != org_id:
            raise NotFoundError("Task not found")
        return task

    async def update_task(
        self,
        user_id: uuid.UUID,
        org_id: uuid.UUID,
        task_id: uuid.UUID,
        *,
        title: str | None = None,
        description: str | None = None,
        workflow_state_id: uuid.UUID | None = None,
    ) -> TaskModel:
        await self._require(user_id, org_id, "task.write")
        task = await self.get_task(task_id, org_id)
        if title is not None:
            task.title = title
        if description is not None:
            task.description = description
        if workflow_state_id is not None:
            task.workflow_state_id = workflow_state_id
        await self._session.commit()
        await self._session.refresh(task)
        return task

    async def delete_task(self, user_id: uuid.UUID, org_id: uuid.UUID, task_id: uuid.UUID) -> None:
        await self._require(user_id, org_id, "task.write")
        task = await self.get_task(task_id, org_id)
        await self._session.delete(task)
        await self._session.commit()

    # Workflows
    async def get_workflow(self, org_id: uuid.UUID, workflow_id: uuid.UUID) -> WorkflowModel:
        wf = await self._session.get(WorkflowModel, workflow_id)
        if wf is None or wf.organization_id != org_id:
            raise NotFoundError("Workflow not found")
        return wf

    async def list_workflows(self, org_id: uuid.UUID) -> list[WorkflowModel]:
        rows = await self._session.scalars(
            select(WorkflowModel).where(WorkflowModel.organization_id == org_id)
        )
        return list(rows.all())

    async def workflow_detail(self, org_id: uuid.UUID, workflow_id: uuid.UUID) -> dict[str, object]:
        wf = await self.get_workflow(org_id, workflow_id)
        states = await self._session.scalars(
            select(WorkflowStateModel)
            .where(WorkflowStateModel.workflow_id == wf.id)
            .order_by(WorkflowStateModel.position)
        )
        transitions = await self._session.scalars(
            select(WorkflowTransitionModel).where(WorkflowTransitionModel.workflow_id == wf.id)
        )
        return {
            "id": str(wf.id),
            "name": wf.name,
            "is_default": wf.is_default,
            "states": [
                {
                    "id": str(s.id),
                    "key": s.key,
                    "label": s.label,
                    "position": s.position,
                    "is_terminal": s.is_terminal,
                }
                for s in states.all()
            ],
            "transitions": [
                {
                    "id": str(t.id),
                    "from_state_id": str(t.from_state_id),
                    "to_state_id": str(t.to_state_id),
                    "name": t.name,
                }
                for t in transitions.all()
            ],
        }

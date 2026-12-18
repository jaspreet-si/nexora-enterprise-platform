"""API v1 router aggregation."""

from fastapi import APIRouter

from app.api.v1 import health
from app.api.v1.auth.router import router as auth_router
from app.api.v1.billing.router import router as billing_router
from app.api.v1.collaboration.router import router as collaboration_router
from app.api.v1.notifications.router import router as notifications_router
from app.api.v1.organizations.router import router as organizations_router
from app.api.v1.projects.router import router as projects_router
from app.api.v1.tasks.router import router as tasks_router
from app.api.v1.users.router import router as users_router

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(organizations_router)
api_router.include_router(projects_router)
api_router.include_router(tasks_router)
api_router.include_router(collaboration_router)
api_router.include_router(notifications_router)
api_router.include_router(billing_router)

from fastapi import APIRouter

from .messages import router as messages_router
from .channels import router as channels_router
from .agents import router as agents_router
from .digest import router as digest_router
from .workflows import router as workflows_router
from .audit import router as audit_router
from .integrations import router as integrations_router
from .health import router as health_router

api_router = APIRouter()

api_router.include_router(messages_router, prefix="/messages", tags=["Messages"])
api_router.include_router(channels_router, prefix="/channels", tags=["Channels"])
api_router.include_router(agents_router, prefix="/agents", tags=["Agents"])
api_router.include_router(digest_router, prefix="/digest", tags=["Digest"])
api_router.include_router(workflows_router, prefix="/workflows", tags=["Workflows"])
api_router.include_router(audit_router, prefix="/audit", tags=["Audit"])
api_router.include_router(integrations_router, prefix="/integrations", tags=["Integrations"])
api_router.include_router(health_router, prefix="/health", tags=["Health"])

__all__ = ["api_router"]

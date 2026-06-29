from typing import Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from models.database import get_db
from models.audit import AuditAction
from services.audit_service import audit_service
from app.schemas import MCPEventResponse, MCPEventRequest
from mcp.handlers import mcp_router

router = APIRouter()


@router.post("/mcp/webhook", response_model=MCPEventResponse)
async def mcp_webhook(
    request: Request,
    session: AsyncSession = Depends(get_db),
):
    payload = await request.json()
    
    result = await mcp_router.process_event(
        session=session,
        source=payload.get("source"),
        event_type=payload.get("event_type"),
        raw_payload=payload.get("payload", {}),
    )
    
    return MCPEventResponse(**result)


@router.post("/mcp/event", response_model=MCPEventResponse)
async def mcp_event(
    request: MCPEventRequest,
    session: AsyncSession = Depends(get_db),
):
    result = await mcp_router.process_event(
        session=session,
        source=request.source,
        event_type=request.event_type,
        raw_payload=request.raw_payload,
        channel_mapping=request.channel_mapping,
    )
    
    return MCPEventResponse(**result)


@router.get("/mcp/sources")
async def list_sources():
    return {
        "sources": [
            {
                "name": "slack",
                "status": "active",
                "webhook_path": "/integrations/mcp/webhook",
            },
            {
                "name": "teams",
                "status": "configured",
                "webhook_path": "/integrations/mcp/webhook",
            },
            {
                "name": "email",
                "status": "configured",
                "webhook_path": "/integrations/mcp/webhook",
            },
            {
                "name": "whatsapp",
                "status": "beta",
                "webhook_path": "/integrations/mcp/webhook",
            },
        ]
    }

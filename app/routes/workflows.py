from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from models.database import get_db
from models.agent import Agent
from sqlalchemy import select
from app.schemas import (
    WorkflowCreateRequest,
    WorkflowCreateResponse,
    WorkflowStatusResponse,
)
from services import workflow_orchestrator

router = APIRouter()


@router.post("/create", response_model=WorkflowCreateResponse)
async def create_workflow(
    request: WorkflowCreateRequest,
    initiator: str = "system",
    session: AsyncSession = Depends(get_db),
):
    agent = await session.execute(
        select(Agent).where(Agent.name == initiator)
    )
    agent = agent.scalar_one_or_none()
    
    if not agent:
        # Create system agent if not exists
        from services.agent_service import agent_service
        agent, _ = await agent_service.create_agent(
            session=session,
            name=initiator,
            role="system",
        )

    trigger_id = UUID(request.trigger_message_id) if request.trigger_message_id else None
    
    workflow = await workflow_orchestrator.create_workflow(
        session=session,
        name=request.name,
        steps=[s.model_dump() for s in request.steps],
        initiator_agent_id=agent.id,
        trigger_message_id=trigger_id,
        context=request.context,
    )
    
    return WorkflowCreateResponse(
        id=str(workflow.id),
        name=workflow.name,
        status=workflow.status.value,
        initiator_name=workflow.initiator_name,
        created_at=workflow.created_at.isoformat() if workflow.created_at else "",
    )


@router.post("/{workflow_id}/start")
async def start_workflow(
    workflow_id: str,
    session: AsyncSession = Depends(get_db),
):
    try:
        success = await workflow_orchestrator.start_workflow(
            session=session,
            workflow_id=UUID(workflow_id),
        )
        if not success:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Workflow could not be started"
            )
        return {"success": True, "workflow_id": workflow_id}
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))


@router.get("/{workflow_id}/status", response_model=WorkflowStatusResponse)
async def get_workflow_status(
    workflow_id: str,
    session: AsyncSession = Depends(get_db),
):
    status = await workflow_orchestrator.get_workflow_status(
        session=session,
        workflow_id=UUID(workflow_id),
    )
    if not status:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workflow not found")
    return WorkflowStatusResponse(**status)


@router.post("/{workflow_id}/cancel")
async def cancel_workflow(
    workflow_id: str,
    session: AsyncSession = Depends(get_db),
):
    success = await workflow_orchestrator.cancel_workflow(
        session=session,
        workflow_id=UUID(workflow_id),
    )
    if not success:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Workflow not found")
    return {"success": True, "workflow_id": workflow_id}

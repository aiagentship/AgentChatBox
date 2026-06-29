from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from models.database import get_db
from models.agent import AgentRole, AgentStatus
from app.schemas import (
    AgentCreateRequest,
    AgentCreateResponse,
    AgentResponse,
)
from services.agent_service import agent_service

router = APIRouter()


@router.post("/create", response_model=AgentCreateResponse)
async def create_agent(
    request: AgentCreateRequest,
    session: AsyncSession = Depends(get_db),
):
    try:
        role_enum = AgentRole(request.role)
        agent, api_key = await agent_service.create_agent(
            session=session,
            name=request.name,
            display_name=request.display_name,
            description=request.description,
            role=role_enum,
            capabilities=request.capabilities,
            permissions=request.permissions,
        )
        return AgentCreateResponse(
            id=str(agent.id),
            name=agent.name,
            display_name=agent.display_name,
            role=agent.role.value,
            status=agent.status.value,
            api_key=api_key,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))


@router.get("/list")
async def list_agents(
    status: Optional[str] = None,
    role: Optional[str] = None,
    session: AsyncSession = Depends(get_db),
):
    status_enum = AgentStatus(status) if status else None
    role_enum = AgentRole(role) if role else None
    
    agents = await agent_service.list_agents(
        session=session,
        status=status_enum,
        role=role_enum,
    )
    return {"agents": [a.to_dict() for a in agents]}


@router.get("/{agent_name}", response_model=AgentResponse)
async def get_agent(
    agent_name: str,
    session: AsyncSession = Depends(get_db),
):
    agent = await agent_service.get_agent(session, agent_name)
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    return AgentResponse(**agent.to_dict())


@router.get("/{agent_name}/public")
async def get_agent_public(
    agent_name: str,
    session: AsyncSession = Depends(get_db),
):
    agent = await agent_service.get_agent(session, agent_name)
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    return agent.to_public_dict()


@router.post("/{agent_name}/regenerate-key")
async def regenerate_api_key(
    agent_name: str,
    session: AsyncSession = Depends(get_db),
):
    agent = await agent_service.get_agent(session, agent_name)
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    
    new_key = await agent_service.regenerate_api_key(session, agent.id)
    return {"success": True, "api_key": new_key}


@router.delete("/{agent_name}")
async def delete_agent(
    agent_name: str,
    session: AsyncSession = Depends(get_db),
):
    agent = await agent_service.get_agent(session, agent_name)
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found")
    
    success = await agent_service.delete_agent(session, agent.id)
    return {"success": success}

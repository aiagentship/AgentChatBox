import secrets
import hashlib
from typing import Optional, List, Dict, Any
from datetime import datetime
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID

from models.agent import Agent, AgentRole, AgentStatus
from models.audit import AuditAction
from services.audit_service import audit_service


class AgentService:
    async def create_agent(
        self,
        session: AsyncSession,
        name: str,
        display_name: Optional[str] = None,
        description: Optional[str] = None,
        role: AgentRole = AgentRole.AGENT,
        capabilities: Optional[List[str]] = None,
        permissions: Optional[Dict[str, Any]] = None,
    ) -> tuple[Agent, str]:
        existing = await session.execute(
            select(Agent).where(Agent.name == name)
        )
        if existing.scalar_one_or_none():
            raise ValueError(f"Agent '{name}' already exists")

        api_key = secrets.token_urlsafe(32)
        api_key_hash = hashlib.sha256(api_key.encode()).hexdigest()

        agent = Agent(
            name=name,
            display_name=display_name or name,
            description=description,
            role=role,
            api_key_hash=api_key_hash,
            capabilities=capabilities or [],
            permissions=permissions or {},
            status=AgentStatus.ACTIVE,
        )
        session.add(agent)
        await session.flush()

        await audit_service.log(
            session=session,
            action=AuditAction.AGENT_REGISTER,
            actor_type="system",
            actor_id=agent.id,
            actor_name=agent.name,
            resource_type="agent",
            resource_id=str(agent.id),
            details={"role": role.value},
        )

        return agent, api_key

    async def authenticate_agent(self, session: AsyncSession, name: str, api_key: str) -> Optional[Agent]:
        api_key_hash = hashlib.sha256(api_key.encode()).hexdigest()
        result = await session.execute(
            select(Agent).where(
                and_(
                    Agent.name == name,
                    Agent.api_key_hash == api_key_hash,
                )
            )
        )
        return result.scalar_one_or_none()

    async def get_agent(self, session: AsyncSession, name: str) -> Optional[Agent]:
        result = await session.execute(select(Agent).where(Agent.name == name))
        return result.scalar_one_or_none()

    async def get_agent_by_id(self, session: AsyncSession, agent_id: UUID) -> Optional[Agent]:
        result = await session.execute(select(Agent).where(Agent.id == agent_id))
        return result.scalar_one_or_none()

    async def list_agents(
        self,
        session: AsyncSession,
        status: Optional[AgentStatus] = None,
        role: Optional[AgentRole] = None,
    ) -> List[Agent]:
        query = select(Agent)
        if status:
            query = query.where(Agent.status == status)
        if role:
            query = query.where(Agent.role == role)
        result = await session.execute(query)
        return result.scalars().all()

    async def update_agent(
        self,
        session: AsyncSession,
        agent_id: UUID,
        **updates,
    ) -> Optional[Agent]:
        agent = await self.get_agent_by_id(session, agent_id)
        if not agent:
            return None

        allowed_fields = [
            "display_name",
            "description",
            "status",
            "capabilities",
            "permissions",
        ]
        
        changes = {}
        for field in allowed_fields:
            if field in updates:
                old_value = getattr(agent, field)
                setattr(agent, field, updates[field])
                changes[field] = {"old": old_value, "new": updates[field]}
        
        if changes:
            agent.updated_at = datetime.utcnow()
            await audit_service.log(
                session=session,
                action=AuditAction.AGENT_UPDATE,
                actor_type="system",
                actor_id=agent_id,
                actor_name=agent.name,
                resource_type="agent",
                resource_id=str(agent_id),
                details=changes,
            )
        
        return agent

    async def delete_agent(self, session: AsyncSession, agent_id: UUID) -> bool:
        agent = await self.get_agent_by_id(session, agent_id)
        if not agent:
            return False

        agent.status = AgentStatus.SUSPENDED
        agent.updated_at = datetime.utcnow()

        await audit_service.log(
            session=session,
            action=AuditAction.AGENT_DELETE,
            actor_type="system",
            actor_id=agent_id,
            actor_name=agent.name,
            resource_type="agent",
            resource_id=str(agent_id),
            details={},
        )

        return True

    async def update_last_seen(self, session: AsyncSession, agent_id: UUID):
        agent = await self.get_agent_by_id(session, agent_id)
        if agent:
            agent.last_seen_at = datetime.utcnow()

    async def regenerate_api_key(self, session: AsyncSession, agent_id: UUID) -> Optional[str]:
        agent = await self.get_agent_by_id(session, agent_id)
        if not agent:
            return None

        api_key = secrets.token_urlsafe(32)
        agent.api_key_hash = hashlib.sha256(api_key.encode()).hexdigest()
        agent.updated_at = datetime.utcnow()
        return api_key

    async def get_capabilities(self, session: AsyncSession, agent_id: UUID) -> List[str]:
        agent = await self.get_agent_by_id(session, agent_id)
        return agent.capabilities or [] if agent else []


agent_service = AgentService()

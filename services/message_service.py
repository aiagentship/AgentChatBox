from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from sqlalchemy import select, desc, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID

from models.message import AgentMessage, MessageStatus
from models.channel import ChannelSubscription
from models.agent import Agent
from services import message_bus
from services.audit_service import audit_service
from models.audit import AuditAction


class MessageService:
    def __init__(self):
        self.bus = message_bus

    async def send_message(
        self,
        session: AsyncSession,
        channel: str,
        sender: str,
        message: str,
        actions: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        source: str = "api",
        sender_agent_id: Optional[UUID] = None,
    ) -> AgentMessage:
        agent = await session.execute(
            select(Agent).where(Agent.name == sender)
        )
        agent = agent.scalar_one_or_none()
        
        if not agent:
            raise ValueError(f"Agent '{sender}' not found")
        
        if not agent.can_send(channel):
            raise PermissionError(f"Agent '{sender}' cannot send to channel '{channel}'")

        msg = AgentMessage(
            channel=channel,
            sender=sender,
            message=message,
            actions=actions or [],
            metadata=metadata or {},
            source=source,
            status=MessageStatus.PENDING,
        )
        session.add(msg)
        await session.flush()

        message_data = msg.to_agent_message_format()
        
        await self.bus.publish(channel, message_data)
        await self.bus.set_message_for_channel(channel, message_data)

        msg.status = MessageStatus.DELIVERED

        await audit_service.log(
            session=session,
            action=AuditAction.MESSAGE_SEND,
            actor_type="agent",
            actor_id=agent.id,
            actor_name=agent.name,
            resource_type="message",
            resource_id=str(msg.id),
            channel=channel,
            details={
                "message_preview": message[:100] if len(message) > 100 else message,
                "has_actions": len(actions or []) > 0,
                "source": source,
            },
        )

        return msg

    async def get_messages(
        self,
        session: AsyncSession,
        channel: Optional[str] = None,
        sender: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
        since: Optional[datetime] = None,
    ) -> List[AgentMessage]:
        query = select(AgentMessage).order_by(desc(AgentMessage.created_at))
        
        if channel:
            query = query.where(AgentMessage.channel == channel)
        if sender:
            query = query.where(AgentMessage.sender == sender)
        if since:
            query = query.where(AgentMessage.created_at >= since)
        
        query = query.limit(limit).offset(offset)
        result = await session.execute(query)
        return result.scalars().all()

    async def get_message_count(
        self,
        session: AsyncSession,
        channel: Optional[str] = None,
        since: Optional[datetime] = None,
    ) -> int:
        query = select(func.count(AgentMessage.id))
        if channel:
            query = query.where(AgentMessage.channel == channel)
        if since:
            query = query.where(AgentMessage.created_at >= since)
        result = await session.execute(query)
        return result.scalar()

    async def mark_as_processed(
        self,
        session: AsyncSession,
        message_id: UUID,
        workflow_id: Optional[UUID] = None,
    ):
        result = await session.execute(
            select(AgentMessage).where(AgentMessage.id == message_id)
        )
        msg = result.scalar_one_or_none()
        if msg:
            msg.status = MessageStatus.PROCESSED
            msg.processed_at = datetime.utcnow()
            if workflow_id:
                msg.workflow_id = workflow_id

    async def get_channel_summary(
        self,
        session: AsyncSession,
        channel: str,
        period: timedelta = timedelta(days=7),
    ) -> Dict[str, Any]:
        since = datetime.utcnow() - period
        
        count = await self.get_message_count(session, channel=channel, since=since)
        
        query = (
            select(func.count(func.distinct(AgentMessage.sender)))
            .where(AgentMessage.channel == channel)
            .where(AgentMessage.created_at >= since)
        )
        result = await session.execute(query)
        unique_senders = result.scalar()

        query = (
            select(AgentMessage)
            .where(AgentMessage.channel == channel)
            .where(AgentMessage.actions != [])
            .where(AgentMessage.created_at >= since)
            .order_by(desc(AgentMessage.created_at))
            .limit(10)
        )
        result = await session.execute(query)
        actionable = result.scalars().all()

        return {
            "channel": channel,
            "message_count": count,
            "unique_agent_count": unique_senders,
            "actionable_messages_count": len(actionable),
            "period_days": period.days,
        }


message_service = MessageService()

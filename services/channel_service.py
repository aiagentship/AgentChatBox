from typing import Optional, List, Dict, Any
from datetime import datetime
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID, uuid4

from models.channel import Channel, ChannelSubscription
from models.agent import Agent
from models.audit import AuditAction
from services import message_bus
from services.audit_service import audit_service


class ChannelService:
    async def create_channel(
        self,
        session: AsyncSession,
        name: str,
        description: Optional[str] = None,
        category: Optional[str] = None,
        is_private: bool = False,
        allowed_roles: Optional[List[str]] = None,
    ) -> Channel:
        existing = await session.execute(select(Channel).where(Channel.name == name))
        if existing.scalar_one_or_none():
            raise ValueError(f"Channel '{name}' already exists")

        channel = Channel(
            name=name,
            description=description,
            category=category,
            is_private=is_private,
            allowed_roles=",".join(allowed_roles) if allowed_roles else "",
        )
        session.add(channel)
        await session.flush()
        
        return channel

    async def get_channel(self, session: AsyncSession, name: str) -> Optional[Channel]:
        result = await session.execute(select(Channel).where(Channel.name == name))
        return result.scalar_one_or_none()

    async def get_channel_by_id(self, session: AsyncSession, channel_id: UUID) -> Optional[Channel]:
        result = await session.execute(select(Channel).where(Channel.id == channel_id))
        return result.scalar_one_or_none()

    async def list_channels(
        self,
        session: AsyncSession,
        category: Optional[str] = None,
    ) -> List[Channel]:
        query = select(Channel)
        if category:
            query = query.where(Channel.category == category)
        result = await session.execute(query)
        return result.scalars().all()

    async def subscribe(
        self,
        session: AsyncSession,
        channel_name: str,
        agent_name: str,
        webhook_url: Optional[str] = None,
    ) -> ChannelSubscription:
        channel = await self.get_channel(session, channel_name)
        if not channel:
            raise ValueError(f"Channel '{channel_name}' not found")

        agent = await session.execute(
            select(Agent).where(Agent.name == agent_name)
        )
        agent = agent.scalar_one_or_none()
        
        if not agent:
            raise ValueError(f"Agent '{agent_name}' not found")

        if not agent.can_subscribe(channel_name):
            raise PermissionError(f"Agent '{agent_name}' cannot subscribe to channel '{channel_name}'")

        existing = await session.execute(
            select(ChannelSubscription)
            .where(
                and_(
                    ChannelSubscription.channel_id == channel.id,
                    ChannelSubscription.agent_id == agent.id,
                )
            )
        )
        existing = existing.scalar_one_or_none()
        
        if existing:
            if existing.is_active:
                return existing
            existing.is_active = True
            existing.unsubscribed_at = None
            await session.flush()
            
            await audit_service.log(
                session=session,
                action=AuditAction.SUBSCRIBE,
                actor_type="agent",
                actor_id=agent.id,
                actor_name=agent.name,
                resource_type="channel",
                resource_id=str(channel.id),
                channel=channel_name,
                details={"event": "resubscribe"},
            )
            return existing

        subscription = ChannelSubscription(
            channel_id=channel.id,
            agent_id=agent.id,
            webhook_url=webhook_url,
            is_active=True,
        )
        session.add(subscription)
        await session.flush()

        await message_bus.subscribe(channel_name)

        await audit_service.log(
            session=session,
            action=AuditAction.SUBSCRIBE,
            actor_type="agent",
            actor_id=agent.id,
            actor_name=agent.name,
            resource_type="channel",
            resource_id=str(channel.id),
            channel=channel_name,
            details={"webhook": bool(webhook_url)},
        )

        return subscription

    async def unsubscribe(
        self,
        session: AsyncSession,
        channel_name: str,
        agent_name: str,
    ) -> bool:
        channel = await self.get_channel(session, channel_name)
        if not channel:
            return False

        agent = await session.execute(
            select(Agent).where(Agent.name == agent_name)
        )
        agent = agent.scalar_one_or_none()
        
        if not agent:
            return False

        result = await session.execute(
            select(ChannelSubscription)
            .where(
                and_(
                    ChannelSubscription.channel_id == channel.id,
                    ChannelSubscription.agent_id == agent.id,
                )
            )
        )
        subscription = result.scalar_one_or_none()
        
        if subscription:
            subscription.is_active = False
            subscription.unsubscribed_at = datetime.utcnow()

            await audit_service.log(
                session=session,
                action=AuditAction.UNSUBSCRIBE,
                actor_type="agent",
                actor_id=agent.id,
                actor_name=agent.name,
                resource_type="channel",
                resource_id=str(channel.id),
                channel=channel_name,
                details={},
            )
            return True
        return False

    async def get_subscribers(
        self,
        session: AsyncSession,
        channel_name: str,
    ) -> List[Dict[str, Any]]:
        channel = await self.get_channel(session, channel_name)
        if not channel:
            return []

        result = await session.execute(
            select(ChannelSubscription, Agent)
            .join(Agent, ChannelSubscription.agent_id == Agent.id)
            .where(
                and_(
                    ChannelSubscription.channel_id == channel.id,
                    ChannelSubscription.is_active == True,
                )
            )
        )
        
        subscribers = []
        for sub, agent in result:
            data = sub.to_dict()
            data["agent"] = agent.to_public_dict()
            subscribers.append(data)
        return subscribers


channel_service = ChannelService()

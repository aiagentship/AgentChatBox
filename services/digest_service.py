from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from sqlalchemy import select, func, desc, and_
from sqlalchemy.ext.asyncio import AsyncSession

from models.message import AgentMessage, MessageStatus
from models.agent import Agent
from models.channel import Channel
from models.audit import AuditLog, AuditAction


class DigestService:
    async def generate_digest(
        self,
        session: AsyncSession,
        period: timedelta = timedelta(days=7),
    ) -> Dict[str, Any]:
        since = datetime.utcnow() - period
        
        result = await session.execute(
            select(func.count(AgentMessage.id))
            .where(AgentMessage.created_at >= since)
        )
        total_messages = result.scalar()

        result = await session.execute(
            select(AgentMessage.channel, func.count(AgentMessage.id).label("count"))
            .where(AgentMessage.created_at >= since)
            .group_by(AgentMessage.channel)
            .order_by(desc("count"))
        )
        channel_stats = {row[0]: row[1] for row in result}

        result = await session.execute(
            select(AgentMessage.sender, func.count(AgentMessage.id).label("count"))
            .where(AgentMessage.created_at >= since)
            .group_by(AgentMessage.sender)
            .order_by(desc("count"))
            .limit(10)
        )
        top_agents = {row[0]: row[1] for row in result}

        result = await session.execute(
            select(func.count(AgentMessage.id))
            .where(and_(
                AgentMessage.created_at >= since,
                AgentMessage.status == MessageStatus.PROCESSED,
            ))
        )
        processed_count = result.scalar()

        result = await session.execute(
            select(AuditAction, func.count(AuditLog.id).label("count"))
            .where(AuditLog.created_at >= since)
            .where(AuditLog.action.in_([
                AuditAction.WORKFLOW_START,
                AuditAction.WORKFLOW_COMPLETE,
                AuditAction.WORKFLOW_FAIL,
            ]))
            .group_by(AuditLog.action)
        )
        workflow_stats = {row[0].value: row[1] for row in result}

        return {
            "period": {
                "start": since.isoformat(),
                "end": datetime.utcnow().isoformat(),
            },
            "summary": {
                "total_messages": total_messages,
                "processed_messages": processed_count,
                "active_channels": len(channel_stats),
                "active_agents": len(top_agents),
            },
            "channels": channel_stats,
            "top_agents": top_agents,
            "workflows": workflow_stats,
        }

    async def generate_channel_digest(
        self,
        session: AsyncSession,
        channel_name: str,
        period: timedelta = timedelta(days=7),
    ) -> Dict[str, Any]:
        since = datetime.utcnow() - period
        
        result = await session.execute(
            select(func.count(AgentMessage.id))
            .where(and_(
                AgentMessage.channel == channel_name,
                AgentMessage.created_at >= since,
            ))
        )
        message_count = result.scalar()

        result = await session.execute(
            select(func.count(func.distinct(AgentMessage.sender)))
            .where(and_(
                AgentMessage.channel == channel_name,
                AgentMessage.created_at >= since,
            ))
        )
        agent_count = result.scalar()

        result = await session.execute(
            select(AgentMessage)
            .where(and_(
                AgentMessage.channel == channel_name,
                AgentMessage.actions != [],
                AgentMessage.created_at >= since,
            ))
            .order_by(desc(AgentMessage.created_at))
            .limit(5)
        )
        actionable = result.scalars().all()

        return {
            "channel": channel_name,
            "period_days": period.days,
            "message_count": message_count,
            "participating_agents": agent_count,
            "actionable_items": [m.to_agent_message_format() for m in actionable],
        }

    def format_slack_digest(self, digest: Dict[str, Any]) -> str:
        lines = [
            "AgentChatBox Digest",
            "=" * 30,
            "",
        ]
        
        summary = digest.get("summary", {})
        lines.extend([
            f"Total Messages: {summary.get('total_messages', 0)}",
            f"Active Channels: {summary.get('active_channels', 0)}",
            f"Active Agents: {summary.get('active_agents', 0)}",
            "",
        ])
        
        channels = digest.get("channels", {})
        if channels:
            lines.append("Channel Activity:")
            sorted_channels = sorted(channels.items(), key=lambda x: x[1], reverse=True)
            for channel, count in sorted_channels[:10]:
                lines.append(f"  • {channel}: {count} msgs")
            lines.append("")
        
        workflows = digest.get("workflows", {})
        if workflows:
            lines.append("Workflows:")
            for action, count in workflows.items():
                status = action.replace("workflow_", "").replace("_", " ").title()
                lines.append(f"  • {status}: {count}")
            lines.append("")
        
        return "\n".join(lines)

    async def get_agent_performance(
        self,
        session: AsyncSession,
        agent_name: str,
        period: timedelta = timedelta(days=7),
    ) -> Dict[str, Any]:
        since = datetime.utcnow() - period
        
        result = await session.execute(
            select(func.count(AgentMessage.id))
            .where(and_(
                AgentMessage.sender == agent_name,
                AgentMessage.created_at >= since,
            ))
        )
        messages_sent = result.scalar()

        result = await session.execute(
            select(AgentMessage.channel, func.count(AgentMessage.id))
            .where(and_(
                AgentMessage.sender == agent_name,
                AgentMessage.created_at >= since,
            ))
            .group_by(AgentMessage.channel)
        )
        channels_used = {row[0]: row[1] for row in result}

        result = await session.execute(
            select(func.count(AgentMessage.id))
            .where(and_(
                AgentMessage.sender == agent_name,
                AgentMessage.actions != [],
                AgentMessage.created_at >= since,
            ))
        )
        actionable_sent = result.scalar()

        return {
            "agent_name": agent_name,
            "period_days": period.days,
            "messages_sent": messages_sent,
            "channels_used": channels_used,
            "actionable_items_sent": actionable_sent,
        }


digest_service = DigestService()

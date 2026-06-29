from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from sqlalchemy import select, desc, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID

from models.audit import AuditLog, AuditAction


class AuditService:
    async def log(
        self,
        session: AsyncSession,
        action: AuditAction,
        actor_type: str,
        actor_id: Optional[UUID],
        actor_name: Optional[str],
        resource_type: str,
        resource_id: Optional[str] = None,
        channel: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        compliance_flags: Optional[List[str]] = None,
    ) -> AuditLog:
        log = AuditLog(
            action=action,
            actor_type=actor_type,
            actor_id=actor_id,
            actor_name=actor_name,
            resource_type=resource_type,
            resource_id=resource_id,
            channel=channel,
            details=details or {},
            ip_address=ip_address,
            user_agent=user_agent,
            compliance_flags=compliance_flags or [],
        )
        session.add(log)
        await session.flush()
        return log

    async def get_logs(
        self,
        session: AsyncSession,
        action: Optional[AuditAction] = None,
        actor_id: Optional[UUID] = None,
        channel: Optional[str] = None,
        since: Optional[datetime] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[AuditLog]:
        query = select(AuditLog).order_by(desc(AuditLog.created_at))
        
        if action:
            query = query.where(AuditLog.action == action)
        if actor_id:
            query = query.where(AuditLog.actor_id == actor_id)
        if channel:
            query = query.where(AuditLog.channel == channel)
        if since:
            query = query.where(AuditLog.created_at >= since)
        
        query = query.limit(limit).offset(offset)
        result = await session.execute(query)
        return result.scalars().all()

    async def get_by_resource(
        self,
        session: AsyncSession,
        resource_type: str,
        resource_id: str,
        limit: int = 50,
    ) -> List[AuditLog]:
        query = (
            select(AuditLog)
            .where(
                and_(
                    AuditLog.resource_type == resource_type,
                    AuditLog.resource_id == resource_id,
                )
            )
            .order_by(desc(AuditLog.created_at))
            .limit(limit)
        )
        result = await session.execute(query)
        return result.scalars().all()

    async def get_compliance_report(
        self,
        session: AsyncSession,
        period: timedelta = timedelta(days=30),
    ) -> Dict[str, Any]:
        since = datetime.utcnow() - period
        
        total = await session.execute(
            select(func.count(AuditLog.id)).where(AuditLog.created_at >= since)
        )
        total_count = total.scalar()

        violations = await session.execute(
            select(func.count(AuditLog.id))
            .where(AuditLog.created_at >= since)
            .where(AuditLog.compliance_flags != [])
        )
        violation_count = violations.scalar()

        by_action = await session.execute(
            select(AuditLog.action, func.count(AuditLog.id))
            .where(AuditLog.created_at >= since)
            .group_by(AuditLog.action)
        )
        action_counts = {row[0].value: row[1] for row in by_action.all()}

        by_channel = await session.execute(
            select(AuditLog.channel, func.count(AuditLog.id))
            .where(AuditLog.created_at >= since)
            .where(AuditLog.channel != None)
            .group_by(AuditLog.channel)
        )
        channel_counts = {row[0]: row[1] for row in by_channel.all()}

        return {
            "period_days": period.days,
            "total_logs": total_count,
            "compliance_violations": violation_count,
            "actions": action_counts,
            "channels": channel_counts,
            "generated_at": datetime.utcnow().isoformat(),
        }

    async def get_recent_violations(
        self,
        session: AsyncSession,
        limit: int = 50,
    ) -> List[AuditLog]:
        query = (
            select(AuditLog)
            .where(AuditLog.compliance_flags != [])
            .order_by(desc(AuditLog.created_at))
            .limit(limit)
        )
        result = await session.execute(query)
        return result.scalars().all()


audit_service = AuditService()

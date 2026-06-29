from datetime import datetime, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from models.database import get_db
from models.audit import AuditAction, AuditLog
from services.audit_service import audit_service
from app.schemas import (
    AuditLogResponse,
    ComplianceReportResponse,
)

router = APIRouter()


@router.get("/logs", response_model=list[AuditLogResponse])
async def get_audit_logs(
    action: Optional[str] = None,
    channel: Optional[str] = None,
    since_days: int = Query(7, ge=1, le=90),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_db),
):
    since = datetime.utcnow() - timedelta(days=since_days)
    action_enum = AuditAction(action) if action else None
    
    logs = await audit_service.get_logs(
        session=session,
        action=action_enum,
        channel=channel,
        since=since,
        limit=limit,
        offset=offset,
    )
    
    return [AuditLogResponse(**log.to_dict()) for log in logs]


@router.get("/compliance-report", response_model=ComplianceReportResponse)
async def get_compliance_report(
    period_days: int = 30,
    session: AsyncSession = Depends(get_db),
):
    report = await audit_service.get_compliance_report(
        session=session,
        period=timedelta(days=period_days),
    )
    return ComplianceReportResponse(**report)


@router.get("/violations")
async def get_violations(
    limit: int = Query(50, ge=1, le=500),
    session: AsyncSession = Depends(get_db),
):
    violations = await audit_service.get_recent_violations(
        session=session,
        limit=limit,
    )
    return {
        "violations": [v.to_compliance_report() for v in violations],
        "count": len(violations),
    }

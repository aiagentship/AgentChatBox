from typing import Optional
from datetime import timedelta
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from models.database import get_db
from app.schemas import (
    DigestRequest,
    DigestResponse,
    DigestSlackFormatResponse,
)
from services.digest_service import digest_service

router = APIRouter()


@router.get("/", response_model=DigestResponse)
async def get_digest(
    period_days: int = 7,
    session: AsyncSession = Depends(get_db),
):
    digest = await digest_service.generate_digest(
        session=session,
        period=timedelta(days=period_days),
    )
    return DigestResponse(**digest)


@router.get("/slack", response_model=DigestSlackFormatResponse)
async def get_digest_slack_format(
    period_days: int = 7,
    session: AsyncSession = Depends(get_db),
):
    digest = await digest_service.generate_digest(
        session=session,
        period=timedelta(days=period_days),
    )
    text = digest_service.format_slack_digest(digest)
    return DigestSlackFormatResponse(text=text)


@router.get("/channel/{channel_name}")
async def get_channel_digest(
    channel_name: str,
    period_days: int = 7,
    session: AsyncSession = Depends(get_db),
):
    digest = await digest_service.generate_channel_digest(
        session=session,
        channel_name=channel_name,
        period=timedelta(days=period_days),
    )
    return digest


@router.get("/agent/{agent_name}")
async def get_agent_performance(
    agent_name: str,
    period_days: int = 7,
    session: AsyncSession = Depends(get_db),
):
    performance = await digest_service.get_agent_performance(
        session=session,
        agent_name=agent_name,
        period=timedelta(days=period_days),
    )
    return performance

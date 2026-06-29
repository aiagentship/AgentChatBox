from typing import Optional
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from models.database import get_db
from models.message import AgentMessage
from app.schemas import (
    MessageSendRequest,
    MessageSendResponse,
    MessageListResponse,
    ChannelSummaryResponse,
)
from services.message_service import message_service

router = APIRouter()


@router.post("/send", response_model=MessageSendResponse)
async def send_message(
    request: MessageSendRequest,
    session: AsyncSession = Depends(get_db),
):
    try:
        msg = await message_service.send_message(
            session=session,
            channel=request.channel,
            sender=request.sender,
            message=request.message,
            actions=request.actions,
            metadata=request.metadata,
        )
        return MessageSendResponse(
            id=str(msg.id),
            channel=msg.channel,
            sender=msg.sender,
            message=msg.message,
            actions=msg.actions or [],
            timestamp=msg.created_at.isoformat() if msg.created_at else "",
            status=msg.status.value,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))


@router.get("/channel/{channel_name}", response_model=MessageListResponse)
async def get_messages_by_channel(
    channel_name: str,
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_db),
):
    messages = await message_service.get_messages(
        session=session,
        channel=channel_name,
        limit=limit,
        offset=offset,
    )
    total = await message_service.get_message_count(session, channel=channel_name)
    
    return MessageListResponse(
        messages=[m.to_dict() for m in messages],
        total=total,
    )


@router.get("/channel/{channel_name}/summary", response_model=ChannelSummaryResponse)
async def get_channel_summary(
    channel_name: str,
    period_days: int = Query(7, ge=1, le=90),
    session: AsyncSession = Depends(get_db),
):
    summary = await message_service.get_channel_summary(
        session=session,
        channel=channel_name,
        period=timedelta(days=period_days),
    )
    return ChannelSummaryResponse(**summary)


@router.get("/sender/{sender_name}", response_model=MessageListResponse)
async def get_messages_by_sender(
    sender_name: str,
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_db),
):
    messages = await message_service.get_messages(
        session=session,
        sender=sender_name,
        limit=limit,
        offset=offset,
    )
    total = await message_service.get_message_count(session)
    
    return MessageListResponse(
        messages=[m.to_dict() for m in messages],
        total=total,
    )

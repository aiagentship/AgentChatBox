from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from models.database import get_db
from app.schemas import (
    ChannelCreateRequest,
    ChannelResponse,
    ChannelSubscribeRequest,
    ChannelUnsubscribeRequest,
    ChannelSubscriber,
)
from services.channel_service import channel_service

router = APIRouter()


@router.post("/create", response_model=ChannelResponse)
async def create_channel(
    request: ChannelCreateRequest,
    session: AsyncSession = Depends(get_db),
):
    try:
        channel = await channel_service.create_channel(
            session=session,
            name=request.name,
            description=request.description,
            category=request.category,
            is_private=request.is_private,
            allowed_roles=request.allowed_roles,
        )
        return ChannelResponse(**channel.to_dict())
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))


@router.get("/list")
async def list_channels(
    category: Optional[str] = None,
    session: AsyncSession = Depends(get_db),
):
    channels = await channel_service.list_channels(session, category=category)
    return {"channels": [c.to_dict() for c in channels]}


@router.get("/{channel_name}", response_model=ChannelResponse)
async def get_channel(
    channel_name: str,
    session: AsyncSession = Depends(get_db),
):
    channel = await channel_service.get_channel(session, channel_name)
    if not channel:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Channel not found")
    return ChannelResponse(**channel.to_dict())


@router.post("/subscribe")
async def subscribe(
    request: ChannelSubscribeRequest,
    session: AsyncSession = Depends(get_db),
):
    try:
        subscription = await channel_service.subscribe(
            session=session,
            channel_name=request.channel,
            agent_name=request.agent,
            webhook_url=request.webhook_url,
        )
        return {"success": True, "subscription_id": str(subscription.id)}
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except PermissionError as e:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(e))


@router.post("/unsubscribe")
async def unsubscribe(
    request: ChannelUnsubscribeRequest,
    session: AsyncSession = Depends(get_db),
):
    success = await channel_service.unsubscribe(
        session=session,
        channel_name=request.channel,
        agent_name=request.agent,
    )
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Subscription not found or already inactive"
        )
    return {"success": True}


@router.get("/{channel_name}/subscribers")
async def get_subscribers(
    channel_name: str,
    session: AsyncSession = Depends(get_db),
):
    subscribers = await channel_service.get_subscribers(session, channel_name)
    return {"channel": channel_name, "subscribers": subscribers}

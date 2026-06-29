import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, ForeignKey, Boolean, UniqueConstraint, Index
from sqlalchemy.dialects.postgresql import UUID
from .database import Base


class Channel(Base):
    __tablename__ = "channels"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(100), unique=True, nullable=False, index=True)
    description = Column(String(500), nullable=True)
    category = Column(String(50), nullable=True)  # sales, legal, ops, finance, hr
    is_private = Column(Boolean, default=False)
    allowed_roles = Column(String(200), default="")  # comma-separated roles
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            "id": str(self.id),
            "name": self.name,
            "description": self.description,
            "category": self.category,
            "is_private": self.is_private,
            "allowed_roles": self.allowed_roles.split(",") if self.allowed_roles else [],
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class ChannelSubscription(Base):
    __tablename__ = "channel_subscriptions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    channel_id = Column(UUID(as_uuid=True), ForeignKey("channels.id", ondelete="CASCADE"), nullable=False)
    agent_id = Column(UUID(as_uuid=True), ForeignKey("agents.id", ondelete="CASCADE"), nullable=False)
    webhook_url = Column(String(500), nullable=True)
    is_active = Column(Boolean, default=True)
    subscribed_at = Column(DateTime, default=datetime.utcnow)
    unsubscribed_at = Column(DateTime, nullable=True)
    last_message_at = Column(DateTime, nullable=True)

    __table_args__ = (
        UniqueConstraint("channel_id", "agent_id", name="uq_channel_agent"),
        Index("idx_subscriptions_agent", "agent_id"),
        Index("idx_subscriptions_channel", "channel_id"),
    )

    def to_dict(self):
        return {
            "id": str(self.id),
            "channel_id": str(self.channel_id),
            "agent_id": str(self.agent_id),
            "webhook_url": self.webhook_url,
            "is_active": self.is_active,
            "subscribed_at": self.subscribed_at.isoformat() if self.subscribed_at else None,
            "unsubscribed_at": self.unsubscribed_at.isoformat() if self.unsubscribed_at else None,
            "last_message_at": self.last_message_at.isoformat() if self.last_message_at else None,
        }

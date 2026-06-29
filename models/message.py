import uuid
from datetime import datetime
from enum import Enum as PyEnum
from sqlalchemy import Column, String, DateTime, Text, JSON, ForeignKey, Enum, Index
from sqlalchemy.dialects.postgresql import UUID
from .database import Base


class MessageStatus(str, PyEnum):
    PENDING = "pending"
    DELIVERED = "delivered"
    FAILED = "failed"
    PROCESSED = "processed"


class AgentMessage(Base):
    __tablename__ = "agent_messages"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    channel = Column(String(100), nullable=False, index=True)
    sender = Column(String(100), nullable=False, index=True)
    message = Column(Text, nullable=False)
    actions = Column(JSON, default=list)
    metadata = Column(JSON, default=dict)
    status = Column(Enum(MessageStatus), default=MessageStatus.PENDING, index=True)
    source = Column(String(50), default="api")  # api, slack, teams, email, whatsapp
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    processed_at = Column(DateTime, nullable=True)
    workflow_id = Column(UUID(as_uuid=True), ForeignKey("workflows.id"), nullable=True)

    __table_args__ = (
        Index("idx_messages_channel_created", "channel", "created_at"),
        Index("idx_messages_sender_created", "sender", "created_at"),
    )

    def to_dict(self):
        return {
            "id": str(self.id),
            "channel": self.channel,
            "sender": self.sender,
            "message": self.message,
            "actions": self.actions or [],
            "metadata": self.metadata or {},
            "status": self.status.value,
            "source": self.source,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "processed_at": self.processed_at.isoformat() if self.processed_at else None,
            "workflow_id": str(self.workflow_id) if self.workflow_id else None,
        }

    def to_agent_message_format(self):
        return {
            "id": str(self.id),
            "channel": self.channel,
            "sender": self.sender,
            "message": self.message,
            "actions": self.actions or [],
            "timestamp": self.created_at.isoformat() if self.created_at else None,
            "metadata": self.metadata or {},
        }

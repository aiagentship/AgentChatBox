import uuid
from datetime import datetime
from enum import Enum as PyEnum
from sqlalchemy import Column, String, DateTime, Enum, JSON, Index
from sqlalchemy.dialects.postgresql import UUID
from .database import Base


class AgentRole(str, PyEnum):
    SYSTEM = "system"
    ADMIN = "admin"
    MANAGER = "manager"
    AGENT = "agent"
    VIEWER = "viewer"


class AgentStatus(str, PyEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"
    BUSY = "busy"


class Agent(Base):
    __tablename__ = "agents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(100), unique=True, nullable=False, index=True)
    display_name = Column(String(100), nullable=True)
    description = Column(String(500), nullable=True)
    role = Column(Enum(AgentRole), default=AgentRole.AGENT, nullable=False)
    status = Column(Enum(AgentStatus), default=AgentStatus.ACTIVE, nullable=False, index=True)
    api_key_hash = Column(String(255), nullable=True)
    permissions = Column(JSON, default=dict)  # channel permissions
    capabilities = Column(JSON, default=list)  # e.g., ["sales", "legal"]
    metadata = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_seen_at = Column(DateTime, nullable=True)

    __table_args__ = (
        Index("idx_agents_role_status", "role", "status"),
        Index("idx_agents_capabilities", "capabilities", postgresql_using="gin"),
    )

    def can_subscribe(self, channel_name: str) -> bool:
        if self.role == AgentRole.ADMIN or self.role == AgentRole.SYSTEM:
            return True
        permissions = self.permissions or {}
        allowed = permissions.get("channels", [])
        if channel_name in allowed:
            return True
        return False

    def can_send(self, channel_name: str) -> bool:
        return self.can_subscribe(channel_name)

    def to_dict(self):
        return {
            "id": str(self.id),
            "name": self.name,
            "display_name": self.display_name,
            "description": self.description,
            "role": self.role.value,
            "status": self.status.value,
            "capabilities": self.capabilities or [],
            "metadata": self.metadata or {},
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "last_seen_at": self.last_seen_at.isoformat() if self.last_seen_at else None,
        }

    def to_public_dict(self):
        return {
            "id": str(self.id),
            "name": self.name,
            "display_name": self.display_name,
            "status": self.status.value,
            "capabilities": self.capabilities or [],
        }

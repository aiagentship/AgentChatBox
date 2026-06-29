import uuid
from datetime import datetime
from enum import Enum as PyEnum
from sqlalchemy import Column, String, DateTime, Text, JSON, ForeignKey, Enum as SQLEnum
from sqlalchemy.dialects.postgresql import UUID, INET
from .database import Base


class AuditAction(str, PyEnum):
    MESSAGE_SEND = "message_send"
    MESSAGE_RECEIVE = "message_receive"
    SUBSCRIBE = "subscribe"
    UNSUBSCRIBE = "unsubscribe"
    WORKFLOW_START = "workflow_start"
    WORKFLOW_STEP = "workflow_step"
    WORKFLOW_COMPLETE = "workflow_complete"
    WORKFLOW_FAIL = "workflow_fail"
    AGENT_REGISTER = "agent_register"
    AGENT_UPDATE = "agent_update"
    AGENT_DELETE = "agent_delete"
    COMPLIANCE_CHECK = "compliance_check"
    COMPLIANCE_VIOLATION = "compliance_violation"
    INTEGRATION_WEBHOOK = "integration_webhook"
    INTEGRATION_SYNC = "integration_sync"


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    action = Column(SQLEnum(AuditAction), nullable=False, index=True)
    actor_type = Column(String(50), nullable=False)  # agent, system, integration
    actor_id = Column(UUID(as_uuid=True), ForeignKey("agents.id"), nullable=True)
    actor_name = Column(String(100), nullable=True)
    resource_type = Column(String(50), nullable=False)  # message, channel, workflow, agent
    resource_id = Column(String(100), nullable=True)
    channel = Column(String(100), nullable=True, index=True)
    details = Column(JSON, default=dict)
    ip_address = Column(String(45), nullable=True)  # IPv6 compatible
    user_agent = Column(String(500), nullable=True)
    compliance_flags = Column(JSON, default=list)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)

    def to_dict(self):
        return {
            "id": str(self.id),
            "action": self.action.value,
            "actor_type": self.actor_type,
            "actor_id": str(self.actor_id) if self.actor_id else None,
            "actor_name": self.actor_name,
            "resource_type": self.resource_type,
            "resource_id": self.resource_id,
            "channel": self.channel,
            "details": self.details or {},
            "ip_address": self.ip_address,
            "user_agent": self.user_agent,
            "compliance_flags": self.compliance_flags or [],
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    def to_compliance_report(self):
        return {
            "timestamp": self.created_at.isoformat() if self.created_at else None,
            "action": self.action.value,
            "actor": self.actor_name or self.actor_id,
            "resource": f"{self.resource_type}:{self.resource_id}",
            "channel": self.channel,
            "flags": self.compliance_flags or [],
        }

from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict
from uuid import UUID


# Message schemas
class MessageSendRequest(BaseModel):
    channel: str = Field(..., description="Target channel for the message")
    sender: str = Field(..., description="Sending agent name")
    message: str = Field(..., description="Message content")
    actions: Optional[List[str]] = Field(default=None, description="Actions to trigger")
    metadata: Optional[Dict[str, Any]] = Field(default=None, description="Additional metadata")


class MessageSendResponse(BaseModel):
    id: str
    channel: str
    sender: str
    message: str
    actions: List[str]
    timestamp: str
    status: str


class MessageListResponse(BaseModel):
    messages: List[Dict[str, Any]]
    total: int


class ChannelSummaryResponse(BaseModel):
    channel: str
    message_count: int
    unique_agent_count: int
    actionable_messages_count: int
    period_days: int


# Channel schemas
class ChannelCreateRequest(BaseModel):
    name: str
    description: Optional[str] = None
    category: Optional[str] = None
    is_private: bool = False
    allowed_roles: Optional[List[str]] = None


class ChannelResponse(BaseModel):
    id: str
    name: str
    description: Optional[str]
    category: Optional[str]
    is_private: bool
    allowed_roles: List[str]
    created_at: str


class ChannelSubscribeRequest(BaseModel):
    channel: str
    agent: str
    webhook_url: Optional[str] = None


class ChannelUnsubscribeRequest(BaseModel):
    channel: str
    agent: str


class ChannelSubscriber(BaseModel):
    id: str
    agent_id: str
    agent: Dict[str, Any]
    webhook_url: Optional[str]
    subscribed_at: str


# Agent schemas
class AgentCreateRequest(BaseModel):
    name: str
    display_name: Optional[str] = None
    description: Optional[str] = None
    role: str = "agent"
    capabilities: Optional[List[str]] = None
    permissions: Optional[Dict[str, Any]] = None


class AgentCreateResponse(BaseModel):
    id: str
    name: str
    display_name: Optional[str]
    role: str
    status: str
    api_key: str


class AgentResponse(BaseModel):
    id: str
    name: str
    display_name: Optional[str]
    description: Optional[str]
    role: str
    status: str
    capabilities: List[str]
    metadata: Dict[str, Any]
    created_at: str
    last_seen_at: Optional[str]


# Digest schemas
class DigestRequest(BaseModel):
    period_days: int = Field(default=7, ge=1, le=90)


class DigestResponse(BaseModel):
    period: Dict[str, str]
    summary: Dict[str, Any]
    channels: Dict[str, int]
    top_agents: Dict[str, int]
    workflows: Dict[str, int]


class DigestSlackFormatResponse(BaseModel):
    text: str


# Workflow schemas
class WorkflowStepRequest(BaseModel):
    name: str
    agent: Optional[str] = None
    action: str
    input: Optional[Dict[str, Any]] = Field(default_factory=dict)
    max_retries: int = 3


class WorkflowCreateRequest(BaseModel):
    name: str
    steps: List[WorkflowStepRequest]
    trigger_message_id: Optional[str] = None
    context: Optional[Dict[str, Any]] = Field(default_factory=dict)


class WorkflowCreateResponse(BaseModel):
    id: str
    name: str
    status: str
    initiator_name: str
    created_at: str


class WorkflowStatusResponse(BaseModel):
    workflow: Dict[str, Any]
    steps: List[Dict[str, Any]]
    is_running: bool


# Audit schemas
class AuditLogResponse(BaseModel):
    id: str
    action: str
    actor_type: str
    actor_name: Optional[str]
    resource_type: str
    resource_id: Optional[str]
    channel: Optional[str]
    details: Dict[str, Any]
    created_at: str


class ComplianceReportResponse(BaseModel):
    period_days: int
    total_logs: int
    compliance_violations: int
    actions: Dict[str, int]
    channels: Dict[str, int]


# MCP Integration schemas
class MCPEventRequest(BaseModel):
    source: str = Field(..., description="Source system: slack, teams, email, whatsapp")
    event_type: str = Field(..., description="Type of event")
    raw_payload: Dict[str, Any]
    channel_mapping: Optional[str] = None


class MCPEventResponse(BaseModel):
    success: bool
    message_id: Optional[str]
    channel: str


# Health schemas
class HealthResponse(BaseModel):
    status: str
    database: bool
    redis: bool
    version: str
    timestamp: str

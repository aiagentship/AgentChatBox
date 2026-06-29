from typing import Dict, Any, Optional
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession

from models.channel import Channel
from services.message_service import message_service
from services.channel_service import channel_service
from services.audit_service import audit_service
from models.audit import AuditAction
import re


class MCPRouter:
    def __init__(self):
        self.handlers = {
            "slack": self._handle_slack,
            "teams": self._handle_teams,
            "email": self._handle_email,
            "whatsapp": self._handle_whatsapp,
            "webhooks": self._handle_webhooks,
        }
    
    async def process_event(
        self,
        session: AsyncSession,
        source: str,
        event_type: str,
        raw_payload: Dict[str, Any],
        channel_mapping: Optional[str] = None,
    ) -> Dict[str, Any]:
        handler = self.handlers.get(source)
        
        if not handler:
            return {
                "success": False,
                "error": f"Unknown source: {source}",
            }
        
        try:
            result = await handler(
                session=session,
                event_type=event_type,
                raw_payload=raw_payload,
                channel_mapping=channel_mapping,
            )
            
            await audit_service.log(
                session=session,
                action=AuditAction.INTEGRATION_WEBHOOK,
                actor_type="integration",
                actor_id=None,
                actor_name=source,
                resource_type="mcp_event",
                resource_id=result.get("message_id"),
                channel=result.get("channel"),
                details={
                    "source": source,
                    "event_type": event_type,
                    "success": result.get("success"),
                },
            )
            
            return result
        except Exception as e:
            await audit_service.log(
                session=session,
                action=AuditAction.INTEGRATION_WEBHOOK,
                actor_type="integration",
                actor_id=None,
                actor_name=source,
                resource_type="mcp_event",
                resource_id=None,
                details={
                    "source": source,
                    "event_type": event_type,
                    "error": str(e),
                },
            )
            return {
                "success": False,
                "error": str(e),
            }
    
    async def _handle_slack(
        self,
        session: AsyncSession,
        event_type: str,
        raw_payload: Dict[str, Any],
        channel_mapping: Optional[str] = None,
    ) -> Dict[str, Any]:
        if event_type == "message":
            text = raw_payload.get("text", "")
            user = raw_payload.get("user", "unknown")
            slack_channel = raw_payload.get("channel", "general")
            
            # Map Slack channel to AgentChatBox channel
            target_channel = channel_mapping or self._map_channel("slack", slack_channel)
            
            sender = f"slack-{user}"
            message = MessageNormalizer.normalize_slack(text)
            actions = ActionExtractor.extract_actions(text)
            
            from uuid import UUID
            
            msg = await message_service.send_message(
                session=session,
                channel=target_channel,
                sender=sender,
                message=message,
                actions=actions,
                metadata={
                    "source": "slack",
                    "slack_channel": slack_channel,
                    "slack_user": user,
                    "event_type": event_type,
                },
                source="slack",
            )
            
            return {
                "success": True,
                "message_id": str(msg.id),
                "channel": target_channel,
            }
        
        return {"success": True, "message": "Event acknowledged"}
    
    async def _handle_teams(
        self,
        session: AsyncSession,
        event_type: str,
        raw_payload: Dict[str, Any],
        channel_mapping: Optional[str] = None,
    ) -> Dict[str, Any]:
        if event_type == "message":
            text = raw_payload.get("text", "")
            user = raw_payload.get("from", {}).get("user", "unknown")
            teams_channel = raw_payload.get("conversation", {}).get("id", "general")
            
            target_channel = channel_mapping or self._map_channel("teams", teams_channel)
            
            sender = f"teams-{user}"
            message = MessageNormalizer.normalize_teams(text)
            actions = ActionExtractor.extract_actions(text)
            
            msg = await message_service.send_message(
                session=session,
                channel=target_channel,
                sender=sender,
                message=message,
                actions=actions,
                metadata={
                    "source": "teams",
                    "teams_channel": teams_channel,
                    "teams_user": user,
                },
                source="teams",
            )
            
            return {
                "success": True,
                "message_id": str(msg.id),
                "channel": target_channel,
            }
        
        return {"success": True, "message": "Event acknowledged"}
    
    async def _handle_email(
        self,
        session: AsyncSession,
        event_type: str,
        raw_payload: Dict[str, Any],
        channel_mapping: Optional[str] = None,
    ) -> Dict[str, Any]:
        if event_type == "incoming":
            subject = raw_payload.get("subject", "")
            body = raw_payload.get("body", "")
            sender_email = raw_payload.get("from", "unknown")
            
            # Determine channel from subject or mapping
            target_channel = channel_mapping or self._detect_channel_from_email(subject)
            
            sender = f"email-{sender_email}"
            message = MessageNormalizer.normalize_email(subject, body)
            actions = ActionExtractor.extract_actions(f"{subject} {body}")
            
            msg = await message_service.send_message(
                session=session,
                channel=target_channel,
                sender=sender,
                message=message,
                actions=actions,
                metadata={
                    "source": "email",
                    "email_from": sender_email,
                    "email_subject": subject,
                },
                source="email",
            )
            
            return {
                "success": True,
                "message_id": str(msg.id),
                "channel": target_channel,
            }
        
        return {"success": True, "message": "Event acknowledged"}
    
    async def _handle_whatsapp(
        self,
        session: AsyncSession,
        event_type: str,
        raw_payload: Dict[str, Any],
        channel_mapping: Optional[str] = None,
    ) -> Dict[str, Any]:
        if event_type == "message":
            text = raw_payload.get("body", "")
            sender_number = raw_payload.get("from", "unknown")
            
            target_channel = channel_mapping or "general"
            
            sender = f"whatsapp-{sender_number}"
            message = MessageNormalizer.normalize_whatsapp(text)
            actions = ActionExtractor.extract_actions(text)
            
            msg = await message_service.send_message(
                session=session,
                channel=target_channel,
                sender=sender,
                message=message,
                actions=actions,
                metadata={
                    "source": "whatsapp",
                    "whatsapp_number": sender_number,
                },
                source="whatsapp",
            )
            
            return {
                "success": True,
                "message_id": str(msg.id),
                "channel": target_channel,
            }
        
        return {"success": True, "message": "Event acknowledged"}
    
    async def _handle_webhooks(
        self,
        session: AsyncSession,
        event_type: str,
        raw_payload: Dict[str, Any],
        channel_mapping: Optional[str] = None,
    ) -> Dict[str, Any]:
        data = raw_payload.get("data", {})
        target_channel = channel_mapping or "general"
        
        msg = await message_service.send_message(
            session=session,
            channel=target_channel,
            sender=raw_payload.get("sender", "webhook"),
            message=str(data),
            actions=ActionExtractor.extract_actions(str(data)),
            metadata={"source": "webhook", "raw": raw_payload},
            source="webhooks",
        )
        
        return {
            "success": True,
            "message_id": str(msg.id),
            "channel": target_channel,
        }
    
    def _map_channel(self, source: str, external_channel: str) -> str:
        # Map external channels to AgentChatBox channels
        mappings = {
            "slack": {
                "sales": "sales",
                "sales-leads": "sales",
                "legal": "legal",
                "contracts": "legal",
                "finance": "finance",
                "ops": "ops",
                "hr": "hr",
                "general": "general",
            },
            "teams": {
                "Sales Team": "sales",
                "Legal Team": "legal",
                "Finance": "finance",
                "Operations": "ops",
                "HR": "hr",
                "General": "general",
            },
        }
        
        source_mapping = mappings.get(source, {})
        return source_mapping.get(external_channel, "general")
    
    def _detect_channel_from_email(self, subject: str) -> str:
        subject_lower = subject.lower()
        if any(kw in subject_lower for kw in ["contract", "legal", "compliance", "lawyer"]):
            return "legal"
        if any(kw in subject_lower for kw in ["sale", "lead", "prospect", "customer", "deal"]):
            return "sales"
        if any(kw in subject_lower for kw in ["invoice", "payment", "finance", "budget"]):
            return "finance"
        if any(kw in subject_lower for kw in ["urgent", "alert", "system", "error"]):
            return "ops"
        if any(kw in subject_lower for kw in ["hiring", "recruit", "onboard", "hr", "employee"]):
            return "hr"
        return "general"


class MessageNormalizer:
    @staticmethod
    def normalize_slack(text: str) -> str:
        # Remove Slack-specific formatting
        text = re.sub(r"\u003c@\w+\u003e", "", text)  # User mentions
        text = re.sub(r"&lt;.*?&gt;", "", text)  # Channel links
        return text.strip()
    
    @staticmethod
    def normalize_teams(text: str) -> str:
        # Remove Teams-specific formatting
        text = re.sub(r"&lt;at&gt;.*?&lt;/at&gt;", "", text)  # Mentions
        return text.strip()
    
    @staticmethod
    def normalize_email(subject: str, body: str) -> str:
        # Combine subject and body, clean up
        text = f"Subject: {subject}\n\n{body[:500]}"  # Limit body
        text = re.sub(r"On .* wrote:", "", text)  # Remove email signatures
        return text.strip()
    
    @staticmethod
    def normalize_whatsapp(text: str) -> str:
        # Clean up WhatsApp messages
        text = re.sub(r"https?://\S+", "[link]", text)  # Replace URLs
        return text.strip()


class ActionExtractor:
    ACTION_PATTERNS = [
        (r"(?:check|analyze)\s+(?:inventory|stock)", "AgentERP check-inventory"),
        (r"(?:draft|create)\s+contract", "AgentLegalBox draft-contract"),
        (r"(?:send|issue|create)\s+invoice", "AgentFinBox send-invoice"),
        (r"(?:schedule|book)\s+(?:meeting|call)", "AgentCRMBox schedule-call"),
        (r"(?:alert|notify|escalate)", "AgentOpsBox escalate-alert"),
        (r"onboard", "AgentHRBox onboard-employee"),
    ]
    
    @classmethod
    def extract_actions(cls, text: str) -> list:
        actions = []
        text_lower = text.lower()
        for pattern, action in cls.ACTION_PATTERNS:
            if re.search(pattern, text_lower):
                actions.append(action)
        return actions


# Global router instance
mcp_router = MCPRouter()

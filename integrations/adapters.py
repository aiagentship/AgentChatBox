import os
import json
from typing import Dict, Any, Optional
from abc import ABC, abstractmethod

from services.audit_service import audit_service
from models.audit import AuditAction
from services import message_service


class IntegrationAdapter(ABC):
    """Base class for integration adapters."""
    
    def __init__(self, name: str):
        self.name = name
        self.config = self._load_config()
    
    def _load_config(self) -> Dict[str, Any]:
        """Load adapter configuration from environment."""
        return {}
    
    @abstractmethod
    async def send(self, channel: str, message: str, metadata: Optional[Dict[str, Any]] = None) -> bool:
        """Send a message to the external system."""
        pass
    
    @abstractmethod
    async def receive(self, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Receive and process a message from the external system."""
        pass
    
    @abstractmethod
    def format_for_agentchat(self, external_payload: Dict[str, Any]) -> Dict[str, Any]:
        """Convert external format to AgentChatBox format."""
        pass
    
    @abstractmethod
    def format_for_external(self, agent_message: Dict[str, Any]) -> Dict[str, Any]:
        """Convert AgentChatBox format to external format."""
        pass


class SlackAdapter(IntegrationAdapter):
    """Slack integration adapter."""
    
    def __init__(self):
        super().__init__("slack")
        self.bot_token = os.getenv("SLACK_BOT_TOKEN")
        self.webhook_url = os.getenv("SLACK_WEBHOOK_URL")
        self.channel_map = {
            "sales": os.getenv("SLACK_SALES_CHANNEL", "#sales"),
            "legal": os.getenv("SLACK_LEGAL_CHANNEL", "#legal"),
            "finance": os.getenv("SLACK_FINANCE_CHANNEL", "#finance"),
            "ops": os.getenv("SLACK_OPS_CHANNEL", "#ops"),
            "hr": os.getenv("SLACK_HR_CHANNEL", "#hr"),
            "general": os.getenv("SLACK_GENERAL_CHANNEL", "#general"),
        }
    
    def _load_config(self) -> Dict[str, Any]:
        return {
            "token": os.getenv("SLACK_BOT_TOKEN"),
            "signing_secret": os.getenv("SLACK_SIGNING_SECRET"),
        }
    
    async def send(self, channel: str, message: str, metadata: Optional[Dict[str, Any]] = None) -> bool:
        """Send digest to Slack channel."""
        if not self.bot_token:
            print("Slack bot token not configured")
            return False
        
        try:
            import httpx
            
            slack_channel = self.channel_map.get(channel, "#general")
            
            blocks = self._format_slack_blocks(message, metadata)
            
            response = httpx.post(
                "https://slack.com/api/chat.postMessage",
                headers={"Authorization": f"Bearer {self.bot_token}"},
                json={
                    "channel": slack_channel,
                    "text": message,
                    "blocks": blocks,
                },
                timeout=30.0,
            )
            
            result = response.json()
            return result.get("ok", False)
        except Exception as e:
            print(f"Slack send error: {e}")
            return False
    
    def _format_slack_blocks(self, message: str, metadata: Optional[Dict[str, Any]]) -> list:
        """Format message as Slack blocks."""
        blocks = [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": "AgentChatBox Digest",
                },
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"```{message}```",
                },
            },
        ]
        
        if metadata:
            fields = []
            for key, value in metadata.items():
                fields.append({
                    "type": "mrkdwn",
                    "text": f"*{key}:*\n{value}",
                })
            
            if fields:
                blocks.append({
                    "type": "section",
                    "fields": fields,
                })
        
        return blocks
    
    async def receive(self, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Process incoming Slack webhook."""
        event_type = payload.get("type")
        
        if event_type == "url_verification":
            return {"challenge": payload.get("challenge")}
        
        if event_type == "event_callback":
            event = payload.get("event", {})
            
            if event.get("type") == "message" and not event.get("bot_id"):
                return self.format_for_agentchat(event)
        
        return None
    
    def format_for_agentchat(self, external_payload: Dict[str, Any]) -> Dict[str, Any]:
        """Convert Slack message to AgentChatBox format."""
        channel_mapping = {
            "C12345": "sales",  # Map Slack channel IDs to AgentChatBox channels
        }
        
        return {
            "channel": channel_mapping.get(external_payload.get("channel"), "general"),
            "sender": f"slack-{external_payload.get('user', 'unknown')}",
            "message": external_payload.get("text", ""),
            "source": "slack",
            "metadata": {
                "slack_channel": external_payload.get("channel"),
                "slack_ts": external_payload.get("ts"),
            },
        }
    
    def format_for_external(self, agent_message: Dict[str, Any]) -> Dict[str, Any]:
        """Convert AgentChatBox message to Slack format."""
        return {
            "text": f"*<{agent_message['sender']}>*\n{agent_message['message']}",
            "username": agent_message["sender"],
        }


class EmailAdapter(IntegrationAdapter):
    """Email integration adapter using Gmail API."""
    
    def __init__(self):
        super().__init__("email")
        self.client_id = os.getenv("GMAIL_CLIENT_ID")
        self.client_secret = os.getenv("GMAIL_CLIENT_SECRET")
        self.refresh_token = os.getenv("GMAIL_REFRESH_TOKEN")
        self.from_address = os.getenv("EMAIL_FROM", "agentchatbox@example.com")
    
    async def send(self, channel: str, message: str, metadata: Optional[Dict[str, Any]] = None) -> bool:
        """Send digest via email."""
        if not all([self.client_id, self.client_secret, self.refresh_token]):
            print("Email credentials not configured")
            return False
        
        try:
            import httpx
            import base64
            from email.mime.text import MIMEText
            
            # Get access token
            token_response = httpx.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "refresh_token": self.refresh_token,
                    "grant_type": "refresh_token",
                },
                timeout=30.0,
            )
            
            access_token = token_response.json().get("access_token")
            
            if not access_token:
                print("Failed to get access token")
                return False
            
            # Build email
            to_addresses = self._get_recipients_for_channel(channel)
            subject = f"AgentChatBox Digest - {channel.upper()}"
            
            msg = MIMEText(message)
            msg["Subject"] = subject
            msg["From"] = self.from_address
            msg["To"] = ", ".join(to_addresses)
            
            encoded_message = base64.urlsafe_b64encode(msg.as_bytes()).decode()
            
            # Send via Gmail API
            response = httpx.post(
                "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
                headers={"Authorization": f"Bearer {access_token}"},
                json={"raw": encoded_message},
                timeout=30.0,
            )
            
            return response.status_code == 200
        except Exception as e:
            print(f"Email send error: {e}")
            return False
    
    def _get_recipients_for_channel(self, channel: str) -> list:
        """Get email recipients for a channel."""
        # In production, fetch from database
        recipients_env = os.getenv(f"EMAIL_RECIPIENTS_{channel.upper()}", "")
        return [e.strip() for e in recipients_env.split(",") if e.strip()] or ["admin@example.com"]
    
    async def receive(self, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Process incoming email (via webhook)."""
        return self.format_for_agentchat(payload)
    
    def format_for_agentchat(self, external_payload: Dict[str, Any]) -> Dict[str, Any]:
        """Convert email to AgentChatBox format."""
        subject = external_payload.get("subject", "")
        body = external_payload.get("body", "")
        sender_email = external_payload.get("from", "unknown")
        
        # Determine channel from subject
        channel = "general"
        subject_lower = subject.lower()
        if any(kw in subject_lower for kw in ["contract", "legal", "compliance"]):
            channel = "legal"
        elif any(kw in subject_lower for kw in ["sale", "lead", "prospect", "customer"]):
            channel = "sales"
        elif any(kw in subject_lower for kw in ["invoice", "payment", "finance"]):
            channel = "finance"
        elif any(kw in subject_lower for kw in ["urgent", "alert", "system", "error"]):
            channel = "ops"
        elif any(kw in subject_lower for kw in ["hiring", "recruit", "hr", "employee"]):
            channel = "hr"
        
        return {
            "channel": channel,
            "sender": f"email-{sender_email}",
            "message": f"Subject: {subject}\n\n{body[:500]}",
            "source": "email",
            "metadata": {
                "email_subject": subject,
                "email_from": sender_email,
            },
        }
    
    def format_for_external(self, agent_message: Dict[str, Any]) -> Dict[str, Any]:
        """Convert AgentChatBox message to email format."""
        return {
            "subject": f"Message from {agent_message['sender']}",
            "body": agent_message["message"],
        }


class TeamsAdapter(IntegrationAdapter):
    """Microsoft Teams integration adapter."""
    
    def __init__(self):
        super().__init__("teams")
        self.app_id = os.getenv("TEAMS_APP_ID")
        self.app_secret = os.getenv("TEAMS_APP_SECRET")
        self.tenant_id = os.getenv("TEAMS_TENANT_ID")
    
    async def send(self, channel: str, message: str, metadata: Optional[Dict[str, Any]] = None) -> bool:
        """Send message to Teams channel."""
        if not all([self.app_id, self.app_secret]):
            print("Teams credentials not configured")
            return False
        
        # Implementation for Microsoft Graph API
        # Requires OAuth2 token acquisition
        return True
    
    async def receive(self, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Process incoming Teams webhook."""
        return None
    
    def format_for_agentchat(self, external_payload: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "channel": "general",
            "sender": f"teams-{external_payload.get('from', {}).get('user', 'unknown')}",
            "message": external_payload.get("text", ""),
            "source": "teams",
        }
    
    def format_for_external(self, agent_message: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "text": agent_message["message"],
        }


class WhatsAppAdapter(IntegrationAdapter):
    """WhatsApp integration adapter using Twilio."""
    
    def __init__(self):
        super().__init__("whatsapp")
        self.account_sid = os.getenv("TWILIO_ACCOUNT_SID")
        self.auth_token = os.getenv("TWILIO_AUTH_TOKEN")
        self.from_number = os.getenv("TWILIO_WHATSAPP_NUMBER")
    
    async def send(self, channel: str, message: str, metadata: Optional[Dict[str, Any]] = None) -> bool:
        """Send WhatsApp message via Twilio."""
        if not all([self.account_sid, self.auth_token]):
            print("Twilio credentials not configured")
            return False
        
        try:
            import httpx
            
            # In production, use Twilio SDK or REST API
            # This is a simplified version
            to_number = metadata.get("to_number", "")
            
            if not to_number:
                return False
            
            response = httpx.post(
                f"https://api.twilio.com/2010-04-01/Accounts/{self.account_sid}/Messages.json",
                auth=(self.account_sid, self.auth_token),
                data={
                    "From": f"whatsapp:{self.from_number}",
                    "To": f"whatsapp:{to_number}",
                    "Body": message,
                },
                timeout=30.0,
            )
            
            return response.status_code == 201
        except Exception as e:
            print(f"WhatsApp send error: {e}")
            return False
    
    async def receive(self, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Process incoming WhatsApp webhook."""
        return self.format_for_agentchat(payload)
    
    def format_for_agentchat(self, external_payload: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "channel": "general",
            "sender": f"whatsapp-{external_payload.get('From', 'unknown')}",
            "message": external_payload.get("Body", ""),
            "source": "whatsapp",
        }
    
    def format_for_external(self, agent_message: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "body": agent_message["message"],
        }


# Integration manager
class IntegrationManager:
    """Manages all integrations."""
    
    def __init__(self):
        self.adapters: Dict[str, IntegrationAdapter] = {
            "slack": SlackAdapter(),
            "email": EmailAdapter(),
            "teams": TeamsAdapter(),
            "whatsapp": WhatsAppAdapter(),
        }
    
    async def send_digest(self, channel: str, message: str, integrations: list, metadata: Optional[Dict[str, Any]] = None):
        """Send digest to multiple integrations."""
        results = {}
        
        for integration in integrations:
            adapter = self.adapters.get(integration)
            if adapter:
                success = await adapter.send(channel, message, metadata)
                results[integration] = success
        
        return results
    
    def get_adapter(self, name: str) -> Optional[IntegrationAdapter]:
        return self.adapters.get(name)


integration_manager = IntegrationManager()

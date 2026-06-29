from typing import Dict, Any, Optional
import json


class ValidationError(Exception):
    """Raised when message validation fails."""
    pass


class ComplianceChecker:
    """Check messages for compliance violations."""
    
    # Patterns to detect sensitive data
    SENSITIVE_PATTERNS = {
        "ssn": r"\b\d{3}-\d{2}-\d{4}\b",
        "credit_card": r"\b(?:\d[ -]*?){13,16}\b",
        "api_key": r"\b(?:api[_-]?key|token)\s*[=:]\s*['\"]?\w+['\"]?\b",
        "password": r"\b(?:password|passwd|pwd)\s*[=:]\s*['\"]?\S+['\"]?\b",
    }
    
    # Restricted channels by role
    CHANNEL_PERMISSIONS = {
        "finance": ["admin", "finance", "manager"],
        "hr": ["admin", "hr", "manager"],
        "legal": ["admin", "legal", "manager"],
    }
    
    @classmethod
    def check_message(cls, message: Dict[str, Any], agent_role: str) -> Dict[str, Any]:
        """Check a message for compliance issues."""
        violations = []
        flags = []
        
        # Check channel permissions
        channel = message.get("channel", "")
        if channel in cls.CHANNEL_PERMISSIONS:
            allowed = cls.CHANNEL_PERMISSIONS[channel]
            if agent_role not in allowed:
                violations.append(f"Agent with role '{agent_role}' cannot send to '{channel}' channel")
        
        # Check for sensitive data
        message_text = message.get("message", "")
        for pattern_name, pattern in cls.SENSITIVE_PATTERNS.items():
            import re
            if re.search(pattern, message_text, re.IGNORECASE):
                violations.append(f"Message may contain {pattern_name}")
                flags.append(f"POTENTIAL_{pattern_name.upper()}")
        
        # Check message length
        if len(message_text) > 10000:
            violations.append("Message exceeds maximum length of 10,000 characters")
        
        return {
            "valid": len(violations) == 0,
            "violations": violations,
            "flags": flags,
        }
    
    @classmethod
    def sanitize_message(cls, message: str) -> str:
        """Remove or mask sensitive data from message."""
        import re
        
        # Mask credit card numbers
        message = re.sub(
            r"\b(?:\d[ -]*?){13,16}\b",
            lambda m: "[MASKED_CC]",
            message,
        )
        
        # Mask SSNs
        message = re.sub(
            r"\b\d{3}-\d{2}-\d{4}\b",
            "[MASKED_SSN]",
            message,
        )
        
        # Mask API keys (simple pattern)
        message = re.sub(
            r"\b([a-zA-Z_]+[ _-]?(?:key|token)[ _-]?(?:id)?\s*[=:]\s*['\"]?)(\w{8,})(['\"]?)",
            r"\1[MASKED]\3",
            message,
            flags=re.IGNORECASE,
        )
        
        return message
    
    @classmethod
    def validate_actions(cls, actions: list) -> Dict[str, Any]:
        """Validate action requests."""
        violations = []
        
        allowed_actions = [
            "AgentERP check-inventory",
            "AgentLegalBox draft-contract",
            "AgentFinBox send-invoice",
            "AgentFinBox check-payment",
            "AgentCRMBox schedule-call",
            "AgentCRMBox update-lead",
            "AgentOpsBox escalate-alert",
            "AgentOpsBox run-diagnostic",
            "AgentHRBox onboard-employee",
            "AgentHRBox schedule-interview",
            "notify",
            "wait_for_approval",
            "check_inventory",
            "draft_contract",
            "send_invoice",
            "schedule_call",
            "escalate_alert",
        ]
        
        for action in actions:
            # Check if action is in allowed list (supports wildcards)
            is_allowed = any(
                action == allowed or
                (allowed.endswith("*") and action.startswith(allowed[:-1]))
                for allowed in allowed_actions
            )
            
            if not is_allowed:
                violations.append(f"Action '{action}' is not in allowed list")
        
        return {
            "valid": len(violations) == 0,
            "violations": violations,
        }


class RateLimiter:
    """Simple rate limiter for agents."""
    
    def __init__(self):
        self._buckets: Dict[str, Dict[str, Any]] = {}
    
    def check_rate_limit(self, agent_id: str, max_requests: int = 100, window_seconds: int = 60) -> bool:
        """Check if agent is within rate limit."""
        from datetime import datetime, timedelta
        
        now = datetime.utcnow()
        window_start = now - timedelta(seconds=window_seconds)
        
        if agent_id not in self._buckets:
            self._buckets[agent_id] = {
                "count": 1,
                "window_start": now,
            }
            return True
        
        bucket = self._buckets[agent_id]
        
        # Reset window if expired
        if bucket["window_start"] < window_start:
            bucket["count"] = 1
            bucket["window_start"] = now
            return True
        
        # Check limit
        if bucket["count"] >= max_requests:
            return False
        
        bucket["count"] += 1
        return True
    
    def get_remaining(self, agent_id: str, max_requests: int = 100) -> int:
        """Get remaining allowed requests for agent."""
        if agent_id not in self._buckets:
            return max_requests
        
        bucket = self._buckets[agent_id]
        return max(0, max_requests - bucket.get("count", 0))


# Global rate limiter
rate_limiter = RateLimiter()

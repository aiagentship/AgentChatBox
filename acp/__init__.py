from typing import Dict, Any, Optional, Callable
import json
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession

from models.workflow import WorkflowTemplate
from models.database import AsyncSessionLocal
from services import workflow_orchestrator


class WorkflowTriggerRegistry:
    def __init__(self):
        self.triggers: Dict[str, list] = {}
        self.templates: Dict[str, Dict[str, Any]] = {}
    
    def register_trigger(self, channel: str, template_name: str, condition: Optional[Callable] = None):
        if channel not in self.triggers:
            self.triggers[channel] = []
        self.triggers[channel].append({
            "template": template_name,
            "condition": condition,
        })
    
    def register_template(self, name: str, template: Dict[str, Any]):
        self.templates[name] = template
    
    async def check_and_trigger(
        self,
        session: AsyncSession,
        channel: str,
        message: Dict[str, Any],
        sender: str,
    ):
        if channel not in self.triggers:
            return None
        
        for trigger in self.triggers[channel]:
            condition = trigger.get("condition")
            if condition and not condition(message):
                continue
            
            template = self.templates.get(trigger["template"])
            if template:
                return await self._start_workflow_from_template(
                    session, template, message, sender
                )
        
        return None
    
    async def _start_workflow_from_template(
        self,
        session: AsyncSession,
        template: Dict[str, Any],
        message: Dict[str, Any],
        sender: str,
    ):
        from models.agent import Agent
        from sqlalchemy import select
        
        # Get or create system agent
        agent_result = await session.execute(
            select(Agent).where(Agent.name == sender)
        )
        agent = agent_result.scalar_one_or_none()
        
        if not agent:
            return None
        
        workflow = await workflow_orchestrator.create_workflow(
            session=session,
            name=template.get("name", "Auto Workflow"),
            definition=template.get("definition", {}),
            initiator_agent_id=agent.id,
            context={
                "trigger_message": message,
                "trigger_sender": sender,
            },
        )
        
        await workflow_orchestrator.start_workflow(session, workflow.id)
        
        return workflow


# Registry instance
workflow_registry = WorkflowTriggerRegistry()

# Pre-defined workflow templates
workflow_registry.register_template(
    "new_lead_workflow",
    {
        "name": "New Lead Processing",
        "definition": {
            "steps": [
                {"name": "Check Inventory", "agent": "AgentERP", "action": "check_inventory", "input": {}},
                {"name": "Draft Contract", "agent": "AgentLegalBox", "action": "draft_contract", "input": {}},
                {"name": "Send Invoice", "agent": "AgentFinBox", "action": "send_invoice", "input": {}},
            ]
        }
    }
)

workflow_registry.register_template(
    "contract_review",
    {
        "name": "Contract Review Pipeline",
        "definition": {
            "steps": [
                {"name": "Legal Review", "agent": "AgentLegalBox", "action": "review_contract", "input": {}},
                {"name": "Wait Approval", "agent": "AgentLegalBox", "action": "wait_for_approval", "input": {}},
            ]
        }
    }
)

workflow_registry.register_template(
    "system_alert",
    {
        "name": "System Alert Response",
        "definition": {
            "steps": [
                {"name": "Analyze", "agent": "AgentOpsBox", "action": "analyze_alert", "input": {}},
                {"name": "Escalate", "agent": "AgentOpsBox", "action": "escalate_alert", "input": {}},
            ]
        }
    }
)

# Register triggers
workflow_registry.register_trigger(
    "sales",
    "new_lead_workflow",
    condition=lambda msg: any(kw in msg.get("message", "").lower() for kw in ["lead", "prospect", "new customer"])
)

workflow_registry.register_trigger(
    "legal",
    "contract_review",
    condition=lambda msg: any(kw in msg.get("message", "").lower() for kw in ["contract", "agreement", "review"])
)

workflow_registry.register_trigger(
    "ops",
    "system_alert",
    condition=lambda msg: any(kw in msg.get("message", "").lower() for kw in ["alert", "error", "warning", "down"])
)

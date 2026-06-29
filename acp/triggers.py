from typing import Dict, Any, Optional, Callable
import asyncio
import json
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from models.workflow import WorkflowTemplate
from models.agent import Agent
from models.database import AsyncSessionLocal
from services import workflow_orchestrator


class WorkflowTriggerRegistry:
    """Registry for automatic workflow triggers based on channel messages."""
    
    def __init__(self):
        self.triggers: Dict[str, list] = {}
        self.templates: Dict[str, Dict[str, Any]] = {}
        self._register_default_templates()
    
    def _register_default_templates(self):
        """Register default workflow templates."""
        self.register_template(
            "new_lead_workflow",
            {
                "name": "New Lead Processing",
                "steps": [
                    {"name": "Check Inventory", "agent": "AgentERP", "action": "notify", "input": {"channel": "sales", "message": "Inventory checked"}},
                    {"name": "Draft Contract", "agent": "AgentLegalBox", "action": "draft_contract", "input": {}},
                    {"name": "Send Invoice", "agent": "AgentFinBox", "action": "send_invoice", "input": {}},
                ]
            }
        )
        
        self.register_template(
            "contract_review",
            {
                "name": "Contract Review Pipeline",
                "steps": [
                    {"name": "Legal Review", "agent": "AgentLegalBox", "action": "notify", "input": {"channel": "legal", "message": "Contract under review"}},
                    {"name": "Wait Approval", "agent": "AgentLegalBox", "action": "wait_for_approval", "input": {}},
                ]
            }
        )
        
        self.register_template(
            "system_alert",
            {
                "name": "System Alert Response",
                "steps": [
                    {"name": "Analyze", "agent": "AgentOpsBox", "action": "notify", "input": {"channel": "ops", "message": "Alert analyzed"}},
                    {"name": "Escalate", "agent": "AgentOpsBox", "action": "notify", "input": {"channel": "ops", "message": "Alert escalated"}},
                ]
            }
        )
    
    def register_template(self, name: str, definition: Dict[str, Any]):
        """Register a workflow template."""
        self.templates[name] = definition
    
    def register_trigger(
        self,
        channel: str,
        template_name: str,
        condition: Optional[Callable[[Dict[str, Any]], bool]] = None
    ):
        """Register a trigger for a channel."""
        if channel not in self.triggers:
            self.triggers[channel] = []
        
        self.triggers[channel].append({
            "template": template_name,
            "condition": condition or (lambda x: True),
        })
    
    async def check_and_trigger(
        self,
        channel: str,
        message: Dict[str, Any],
        sender: str,
    ) -> Optional[Dict[str, Any]]:
        """Check triggers and start matching workflows."""
        if channel not in self.triggers:
            return None
        
        async with AsyncSessionLocal() as session:
            for trigger in self.triggers[channel]:
                try:
                    if trigger["condition"](message):
                        template = self.templates.get(trigger["template"])
                        if template:
                            workflow = await self._start_workflow(
                                session, template, message, sender
                            )
                            await session.commit()
                            return {
                                "workflow_id": str(workflow.id),
                                "template": trigger["template"],
                            }
                except Exception as e:
                    print(f"Trigger error: {e}")
            
            await session.commit()
        
        return None
    
    async def _start_workflow(
        self,
        session: AsyncSession,
        template: Dict[str, Any],
        message: Dict[str, Any],
        sender: str,
    ):
        """Start a workflow from template."""
        from sqlalchemy import select
        
        # Get sender agent
        result = await session.execute(
            select(Agent).where(Agent.name == sender)
        )
        agent = result.scalar_one_or_none()
        
        if not agent:
            # Create agent if not exists
            from services.agent_service import agent_service
            agent, _ = await agent_service.create_agent(
                session=session,
                name=sender,
                role="agent",
            )
        
        workflow = await workflow_orchestrator.create_workflow(
            session=session,
            name=template["name"],
            definition=template,
            initiator_agent_id=agent.id,
            context={
                "trigger_message": message,
                "trigger_channel": message.get("channel"),
            },
        )
        
        # Start asynchronously
        asyncio.create_task(
            self._async_start_workflow(workflow.id)
        )
        
        return workflow
    
    async def _async_start_workflow(self, workflow_id):
        """Start workflow in background."""
        async with AsyncSessionLocal() as session:
            await workflow_orchestrator.start_workflow(session, workflow_id)
            await session.commit()


# Global registry instance
trigger_registry = WorkflowTriggerRegistry()

# Register default triggers
trigger_registry.register_trigger(
    "sales",
    "new_lead_workflow",
    condition=lambda msg: any(kw in msg.get("message", "").lower() 
                            for kw in ["lead", "prospect", "new customer", "deal"])
)

trigger_registry.register_trigger(
    "legal",
    "contract_review",
    condition=lambda msg: any(kw in msg.get("message", "").lower() 
                            for kw in ["contract", "agreement", "review", "legal"])
)

trigger_registry.register_trigger(
    "ops",
    "system_alert",
    condition=lambda msg: any(kw in msg.get("message", "").lower() 
                            for kw in ["alert", "error", "warning", "down", "issue"])
)

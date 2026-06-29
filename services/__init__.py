import asyncio
import uuid
from typing import Dict, Any, Optional, List, Callable
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import json

from models.workflow import Workflow, WorkflowStep, WorkflowStatus, WorkflowTemplate
from models.agent import Agent
from models.message import AgentMessage
from services.message_service import message_service
from services import message_bus
from services.audit_service import audit_service
from models.audit import AuditAction
from models.database import AsyncSessionLocal


class WorkflowOrchestrator:
    def __init__(self):
        self.running_workflows: Dict[str, asyncio.Task] = {}
        self._step_handlers: Dict[str, Callable] = {}
        self._register_default_handlers()

    def _register_default_handlers(self):
        self._step_handlers["notify"] = self._handle_notify
        self._step_handlers["check_inventory"] = self._handle_check_inventory
        self._step_handlers["draft_contract"] = self._handle_draft_contract
        self._step_handlers["send_invoice"] = self._handle_send_invoice
        self._step_handlers["wait_for_approval"] = self._handle_wait_approval

    async def create_workflow(
        self,
        session: AsyncSession,
        name: str,
        definition: Dict[str, Any],
        initiator_agent_id: uuid.UUID,
        trigger_message_id: Optional[uuid.UUID] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> Workflow:
        agent = await session.execute(
            select(Agent).where(Agent.id == initiator_agent_id)
        )
        agent = agent.scalar_one_or_none()
        
        if not agent:
            raise ValueError("Initiator agent not found")

        workflow = Workflow(
            name=name,
            definition=definition,
            initiator_id=initiator_agent_id,
            initiator_name=agent.name,
            trigger_message_id=trigger_message_id,
            context=context or {},
            status=WorkflowStatus.PENDING,
        )
        session.add(workflow)
        await session.flush()
        
        steps = definition.get("steps", [])
        for i, step_def in enumerate(steps):
            target_agent_id = None
            target_agent_name = step_def.get("agent")
            
            if target_agent_name:
                target = await session.execute(
                    select(Agent).where(Agent.name == target_agent_name)
                )
                target = target.scalar_one_or_none()
                if target:
                    target_agent_id = target.id

            step = WorkflowStep(
                workflow_id=workflow.id,
                step_number=i,
                name=step_def.get("name", f"Step {i}"),
                agent_id=target_agent_id,
                agent_name=target_agent_name,
                action=step_def.get("action", "unknown"),
                input_data=step_def.get("input", {}),
                max_retries=step_def.get("max_retries", 3),
            )
            session.add(step)
        
        await session.flush()

        await audit_service.log(
            session=session,
            action=AuditAction.WORKFLOW_START,
            actor_type="agent",
            actor_id=initiator_agent_id,
            actor_name=agent.name,
            resource_type="workflow",
            resource_id=str(workflow.id),
            details={
                "name": name,
                "steps_count": len(steps),
                "trigger_message_id": str(trigger_message_id) if trigger_message_id else None,
            },
        )

        return workflow

    async def start_workflow(self, session: AsyncSession, workflow_id: uuid.UUID) -> bool:
        workflow = await session.execute(
            select(Workflow).where(Workflow.id == workflow_id)
        )
        workflow = workflow.scalar_one_or_none()
        
        if not workflow or workflow.status != WorkflowStatus.PENDING:
            return False

        workflow.status = WorkflowStatus.RUNNING
        workflow.started_at = datetime.utcnow()
        await session.flush()

        task = asyncio.create_task(
            self._run_workflow(workflow_id),
            name=f"workflow-{workflow_id}",
        )
        self.running_workflows[str(workflow_id)] = task
        
        return True

    async def _run_workflow(self, workflow_id: uuid.UUID):
        try:
            async with AsyncSessionLocal() as session:
                workflow = await session.execute(
                    select(Workflow).where(Workflow.id == workflow_id)
                )
                workflow = workflow.scalar_one()

                steps = await session.execute(
                    select(WorkflowStep)
                    .where(WorkflowStep.workflow_id == workflow_id)
                    .order_by(WorkflowStep.step_number)
                )
                steps = steps.scalars().all()

                for step in steps:
                    workflow.current_step = step.step_number
                    await self._execute_step(session, workflow, step, workflow.context)
                    await session.flush()
                    await asyncio.sleep(0.1)  # Brief pause between steps
                    
                    if step.status == WorkflowStatus.FAILED:
                        workflow.status = WorkflowStatus.FAILED
                        workflow.completed_at = datetime.utcnow()
                        await session.flush()
                        
                        await audit_service.log(
                            session=session,
                            action=AuditAction.WORKFLOW_FAIL,
                            actor_type="system",
                            actor_id=None,
                            actor_name="orchestrator",
                            resource_type="workflow",
                            resource_id=str(workflow_id),
                            details={
                                "failed_step": step.step_number,
                                "error": step.error_message,
                            },
                        )
                        return

                workflow.status = WorkflowStatus.COMPLETED
                workflow.completed_at = datetime.utcnow()
                await session.flush()

                await audit_service.log(
                    session=session,
                    action=AuditAction.WORKFLOW_COMPLETE,
                    actor_type="system",
                    actor_id=None,
                    actor_name="orchestrator",
                    resource_type="workflow",
                    resource_id=str(workflow_id),
                    details={"steps_completed": len(steps)},
                )

        except Exception as e:
            print(f"Workflow {workflow_id} failed: {e}")
        finally:
            self.running_workflows.pop(str(workflow_id), None)

    async def _execute_step(
        self,
        session: AsyncSession,
        workflow: Workflow,
        step: WorkflowStep,
        context: Dict[str, Any],
    ):
        step.status = WorkflowStatus.RUNNING
        step.started_at = datetime.utcnow()
        
        handler = self._step_handlers.get(step.action, self._handle_unknown)
        
        try:
            result = await handler(session, workflow, step, context)
            step.output_data = result
            step.status = WorkflowStatus.COMPLETED
            step.completed_at = datetime.utcnow()
            
            await audit_service.log(
                session=session,
                action=AuditAction.WORKFLOW_STEP,
                actor_type="agent" if step.agent_name else "system",
                actor_id=None,
                actor_name=step.agent_name or "orchestrator",
                resource_type="workflow_step",
                resource_id=str(step.id),
                details={
                    "workflow_id": str(workflow.id),
                    "step_number": step.step_number,
                    "action": step.action,
                },
            )
        except Exception as e:
            step.retry_count += 1
            step.error_message = str(e)
            
            if step.retry_count >= step.max_retries:
                step.status = WorkflowStatus.FAILED
            else:
                step.status = WorkflowStatus.PENDING
                await asyncio.sleep(2 ** step.retry_count)  # Exponential backoff

    async def _handle_notify(
        self,
        session: AsyncSession,
        workflow: Workflow,
        step: WorkflowStep,
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        channel = step.input_data.get("channel", "general")
        message = step.input_data.get("message", "Workflow notification")
        
        if step.agent_name:
            await message_service.send_message(
                session=session,
                channel=channel,
                sender=step.agent_name,
                message=message,
                metadata={"workflow_id": str(workflow.id), "step": step.name},
            )
        
        return {"sent": True, "channel": channel}

    async def _handle_check_inventory(
        self,
        session: AsyncSession,
        workflow: Workflow,
        step: WorkflowStep,
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        item = context.get("product", "unknown")
        await asyncio.sleep(0.5)  # Simulate API call
        return {"available": True, "quantity": 100, "item": item}

    async def _handle_draft_contract(
        self,
        session: AsyncSession,
        workflow: Workflow,
        step: WorkflowStep,
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        contract_type = context.get("contract_type", "standard")
        return {
            "drafted": True,
            "contract_type": contract_type,
            "draft_url": f"/contracts/{uuid.uuid4()}.pdf",
        }

    async def _handle_send_invoice(
        self,
        session: AsyncSession,
        workflow: Workflow,
        step: WorkflowStep,
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        amount = context.get("amount", 0)
        return {"invoice_sent": True, "amount": amount, "invoice_id": str(uuid.uuid4())}

    async def _handle_wait_approval(
        self,
        session: AsyncSession,
        workflow: Workflow,
        step: WorkflowStep,
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        workflow.status = WorkflowStatus.WAITING
        return {"waiting": True, "requires_manual_approval": True}

    async def _handle_unknown(
        self,
        session: AsyncSession,
        workflow: Workflow,
        step: WorkflowStep,
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        return {"error": f"Unknown action: {step.action}"}

    async def cancel_workflow(self, session: AsyncSession, workflow_id: uuid.UUID) -> bool:
        workflow = await session.execute(
            select(Workflow).where(Workflow.id == workflow_id)
        )
        workflow = workflow.scalar_one_or_none()
        
        if not workflow:
            return False

        if str(workflow_id) in self.running_workflows:
            task = self.running_workflows[str(workflow_id)]
            task.cancel()
            del self.running_workflows[str(workflow_id)]

        workflow.status = WorkflowStatus.CANCELLED
        return True

    def register_step_handler(self, action: str, handler: Callable):
        self._step_handlers[action] = handler

    async def get_workflow_status(self, session: AsyncSession, workflow_id: uuid.UUID) -> Optional[Dict[str, Any]]:
        workflow = await session.execute(
            select(Workflow).where(Workflow.id == workflow_id)
        )
        workflow = workflow.scalar_one_or_none()
        
        if not workflow:
            return None

        steps = await session.execute(
            select(WorkflowStep)
            .where(WorkflowStep.workflow_id == workflow_id)
            .order_by(WorkflowStep.step_number)
        )
        steps = steps.scalars().all()

        return {
            "workflow": workflow.to_dict(),
            "steps": [s.to_dict() for s in steps],
            "is_running": str(workflow_id) in self.running_workflows,
        }


workflow_orchestrator = WorkflowOrchestrator()

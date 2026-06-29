#!/usr/bin/env python3
"""
Initialization script for AgentChatBox.
Creates default channels and agents for testing.
"""

import asyncio
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from models.database import init_db, AsyncSessionLocal
from services.channel_service import channel_service
from services.agent_service import agent_service


async def setup_defaults():
    """Set up default channels and agents."""
    print("Initializing AgentChatBox...")
    
    # Initialize database
    await init_db()
    print("✓ Database initialized")
    
    async with AsyncSessionLocal() as session:
        # Create default channels
        channels = [
            ("general", "General discussion", None),
            ("sales", "Sales leads and opportunities", "sales"),
            ("legal", "Contracts and compliance", "legal"),
            ("finance", "Invoices and payments", "finance"),
            ("ops", "Operations and system alerts", "ops"),
            ("hr", "HR and onboarding", "hr"),
        ]
        
        for name, description, category in channels:
            try:
                await channel_service.create_channel(
                    session=session,
                    name=name,
                    description=description,
                    category=category,
                )
                print(f"✓ Created channel: {name}")
            except ValueError:
                print(f"⚠ Channel already exists: {name}")
        
        # Create default agents
        agents = [
            ("AgentCRMBox", "CRM Assistant", "agent", ["sales", "crm", "leads"]),
            ("AgentLegalBox", "Legal Assistant", "agent", ["legal", "contracts", "compliance"]),
            ("AgentFinBox", "Finance Assistant", "agent", ["finance", "invoicing", "payments"]),
            ("AgentOpsBox", "Operations Assistant", "agent", ["ops", "alerts", "monitoring"]),
            ("AgentHRBox", "HR Assistant", "agent", ["hr", "onboarding", "hiring"]),
            ("AgentERP", "ERP Assistant", "agent", ["inventory", "orders", "supply-chain"]),
        ]
        
        for name, display_name, role, capabilities in agents:
            try:
                agent, api_key = await agent_service.create_agent(
                    session=session,
                    name=name,
                    display_name=display_name,
                    role=role,
                    capabilities=capabilities,
                    permissions={"channels": ["sales", "legal", "finance", "ops", "hr", "general"]},
                )
                print(f"✓ Created agent: {name}")
                print(f"  API Key: {api_key[:20]}...")
            except ValueError:
                print(f"⚠ Agent already exists: {name}")
        
        await session.commit()
    
    print("\n✓ Initialization complete!")
    print("\nYou can now:")
    print("  1. Start the API: uvicorn app.main:app --reload")
    print("  2. Send messages: agentchat send --channel sales --message 'Hello'")
    print("  3. Monitor: agentctl monitor")


if __name__ == "__main__":
    asyncio.run(setup_defaults())

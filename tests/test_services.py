import pytest
import asyncio
from datetime import datetime, timedelta
from typing import AsyncGenerator
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from models.database import Base, get_db
from app.main import app

# Test database URL
TEST_DATABASE_URL = "postgresql+asyncpg://postgres:postgres@localhost:5432/agentchatbox_test"

engine = create_async_engine(TEST_DATABASE_URL, echo=False)
TestSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="session")
async def setup_database():
    """Create test database tables."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture
async def db_session(setup_database) -> AsyncGenerator[AsyncSession, None]:
    """Create a fresh database session for each test."""
    async with TestSessionLocal() as session:
        yield session
        await session.rollback()


@pytest.fixture
async def client(setup_database) -> AsyncGenerator[AsyncClient, None]:
    """Create test HTTP client."""
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac


class TestMessageService:
    """Tests for message service."""
    
    @pytest.mark.asyncio
    async def test_send_message(self, db_session: AsyncSession):
        """Test sending a message."""
        from services.agent_service import agent_service
        from services.message_service import message_service
        
        # Create test agent
        agent, _ = await agent_service.create_agent(
            session=db_session,
            name="test-agent",
            role="agent",
        )
        
        await db_session.commit()
        
        # Send message
        msg = await message_service.send_message(
            session=db_session,
            channel="test-channel",
            sender="test-agent",
            message="Test message",
            actions=["action1", "action2"],
        )
        
        await db_session.commit()
        
        assert msg.channel == "test-channel"
        assert msg.sender == "test-agent"
        assert msg.message == "Test message"
        assert len(msg.actions) == 2
        assert msg.status.value == "delivered"
    
    @pytest.mark.asyncio
    async def test_get_messages(self, db_session: AsyncSession):
        """Test retrieving messages."""
        from services.message_service import message_service
        from services.agent_service import agent_service
        
        # Create agent
        agent, _ = await agent_service.create_agent(
            session=db_session,
            name="test-agent-2",
            role="agent",
        )
        await db_session.commit()
        
        # Send messages
        for i in range(5):
            await message_service.send_message(
                session=db_session,
                channel="test-channel-2",
                sender="test-agent-2",
                message=f"Message {i}",
            )
        
        await db_session.commit()
        
        # Get messages
        messages = await message_service.get_messages(
            session=db_session,
            channel="test-channel-2",
            limit=10,
        )
        
        assert len(messages) == 5


class TestChannelService:
    """Tests for channel service."""
    
    @pytest.mark.asyncio
    async def test_create_channel(self, db_session: AsyncSession):
        """Test channel creation."""
        from services.channel_service import channel_service
        
        channel = await channel_service.create_channel(
            session=db_session,
            name="test-channel",
            description="Test channel",
            category="test",
        )
        
        await db_session.commit()
        
        assert channel.name == "test-channel"
        assert channel.description == "Test channel"
        assert channel.category == "test"
    
    @pytest.mark.asyncio
    async def test_subscribe_unsubscribe(self, db_session: AsyncSession):
        """Test subscription management."""
        from services.channel_service import channel_service
        from services.agent_service import agent_service
        
        # Create channel and agent
        channel = await channel_service.create_channel(
            session=db_session,
            name="sub-test-channel",
        )
        
        agent, _ = await agent_service.create_agent(
            session=db_session,
            name="sub-test-agent",
            role="agent",
            permissions={"channels": ["sub-test-channel"]},
        )
        
        await db_session.commit()
        
        # Subscribe
        sub = await channel_service.subscribe(
            session=db_session,
            channel_name="sub-test-channel",
            agent_name="sub-test-agent",
        )
        
        await db_session.commit()
        
        assert sub.is_active
        
        # Unsubscribe
        success = await channel_service.unsubscribe(
            session=db_session,
            channel_name="sub-test-channel",
            agent_name="sub-test-agent",
        )
        
        assert success


class TestAgentService:
    """Tests for agent service."""
    
    @pytest.mark.asyncio
    async def test_create_agent(self, db_session: AsyncSession):
        """Test agent creation."""
        from services.agent_service import agent_service
        
        agent, api_key = await agent_service.create_agent(
            session=db_session,
            name="new-agent",
            display_name="New Agent",
            role="agent",
            capabilities=["sales", "crm"],
        )
        
        await db_session.commit()
        
        assert agent.name == "new-agent"
        assert agent.display_name == "New Agent"
        assert agent.role.value == "agent"
        assert "sales" in agent.capabilities
        assert len(api_key) > 0
    
    @pytest.mark.asyncio
    async def test_authenticate_agent(self, db_session: AsyncSession):
        """Test agent authentication."""
        from services.agent_service import agent_service
        
        agent, api_key = await agent_service.create_agent(
            session=db_session,
            name="auth-agent",
            role="agent",
        )
        
        await db_session.commit()
        
        # Authenticate with correct credentials
        authenticated = await agent_service.authenticate_agent(
            session=db_session,
            name="auth-agent",
            api_key=api_key,
        )
        
        assert authenticated is not None
        assert authenticated.name == "auth-agent"


class TestWorkflowService:
    """Tests for workflow orchestration."""
    
    @pytest.mark.asyncio
    async def test_create_workflow(self, db_session: AsyncSession):
        """Test workflow creation."""
        from services import workflow_orchestrator
        from services.agent_service import agent_service
        
        agent, _ = await agent_service.create_agent(
            session=db_session,
            name="wf-agent",
            role="agent",
        )
        
        await db_session.commit()
        
        workflow = await workflow_orchestrator.create_workflow(
            session=db_session,
            name="Test Workflow",
            definition={
                "steps": [
                    {"name": "Step 1", "agent": "wf-agent", "action": "notify"},
                ]
            },
            initiator_agent_id=agent.id,
        )
        
        await db_session.commit()
        
        assert workflow.name == "Test Workflow"
        assert workflow.status.value == "pending"


class TestIntegrationEndpoints:
    """Tests for API endpoints."""
    
    @pytest.mark.asyncio
    async def test_health_endpoint(self, client: AsyncClient):
        """Test health check endpoint."""
        response = await client.get("/api/v1/health/")
        assert response.status_code == 200
        data = response.json()
        assert "status" in data
    
    @pytest.mark.asyncio
    async def test_send_message_endpoint(self, client: AsyncClient, db_session: AsyncSession):
        """Test send message endpoint."""
        from services.agent_service import agent_service
        from services.channel_service import channel_service
        
        # Setup
        await agent_service.create_agent(
            session=db_session,
            name="api-test-agent",
            role="agent",
            permissions={"channels": ["api-test-channel"]},
        )
        
        await channel_service.create_channel(
            session=db_session,
            name="api-test-channel",
        )
        
        await db_session.commit()
        
        # Test
        response = await client.post("/api/v1/messages/send", json={
            "channel": "api-test-channel",
            "sender": "api-test-agent",
            "message": "API test message",
            "actions": ["action1"],
        })
        
        assert response.status_code == 200
        data = response.json()
        assert data["channel"] == "api-test-channel"
        assert data["sender"] == "api-test-agent"

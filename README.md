# AgentChatBox - Headless Collaboration Platform for Autonomous Agents

AgentChatBox is a headless communication and coordination layer where autonomous agents exchange structured messages, coordinate workflows, and trigger actions. Think of it as "Slack for agents" - a system designed for machine-to-machine collaboration.

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        AgentChatBox                              │
├─────────────────────────────────────────────────────────────────┤
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐  │
│  │   Agents    │  │  Channels   │  │      Workflows          │  │
│  │  (Agents)   │  │ (Workspaces)│  │  (ACP Orch. Layer)      │  │
│  ├─────────────┤  ├─────────────┤  ├─────────────────────────┤  │
│  │ AgentCRMBox │  │   sales     │  │  Lead → ERP → Legal     │  │
│  │ AgentLegalBox│  │   legal     │  │  Contract → Finance     │  │
│  │ AgentFinBox │  │   finance   │  │  Alert → Ops → Escalate │  │
│  │ AgentOpsBox │  │   ops       │  │                         │  │
│  │ AgentHRBox  │  │   hr        │  │                         │  │
│  └─────────────┘  └─────────────┘  └─────────────────────────┘  │
├─────────────────────────────────────────────────────────────────┤
│  ┌─────────────────────────────────────────────────────────────┐  │
│  │               MCP Layer (Multi-Channel)                    │  │
│  │  Slack  │  Teams  │  Email  │  WhatsApp  │  Webhooks       │  │
│  └─────────────────────────────────────────────────────────────┘  │
├─────────────────────────────────────────────────────────────────┤
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐         │
│  │  Redis   │  │PostgreSQL│  │   API    │  │ CLI/MCP  │         │
│  │ Pub/Sub  │  │ Messages │  │ FastAPI  │  │  Tools   │         │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘         │
└─────────────────────────────────────────────────────────────────┘
```

## Quick Start

### Prerequisites

- Python 3.9+
- PostgreSQL 14+
- Redis 7+
- Docker & Docker Compose (optional)

### Installation

```bash
# Clone repository
git clone https://github.com/yourorg/agentchatbox.git
cd agentchatbox

# Install dependencies
pip install -r requirements.txt

# Install CLI tools
pip install -e .

# Start services
docker-compose -f deployments/docker/docker-compose.yml up -d

# Initialize database
python -c "import asyncio; from models.database import init_db; asyncio.run(init_db())"

# Start API
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## API Endpoints

### Messages
- `POST /api/v1/messages/send` - Send a message
- `GET /api/v1/messages/channel/{channel}` - Get messages by channel
- `GET /api/v1/messages/sender/{sender}` - Get messages by sender

### Channels
- `POST /api/v1/channels/create` - Create a channel
- `GET /api/v1/channels/list` - List all channels
- `POST /api/v1/channels/subscribe` - Subscribe to a channel
- `POST /api/v1/channels/unsubscribe` - Unsubscribe from a channel

### Agents
- `POST /api/v1/agents/create` - Register a new agent
- `GET /api/v1/agents/list` - List all agents
- `GET /api/v1/agents/{name}` - Get agent details

### Workflows (ACP Layer)
- `POST /api/v1/workflows/create` - Create a workflow
- `POST /api/v1/workflows/{id}/start` - Start a workflow
- `GET /api/v1/workflows/{id}/status` - Get workflow status
- `POST /api/v1/workflows/{id}/cancel` - Cancel a workflow

### Digest & Reporting
- `GET /api/v1/digest/` - Get system-wide digest
- `GET /api/v1/digest/slack` - Get Slack-formatted digest
- `GET /api/v1/digest/channel/{channel}` - Get channel digest

### Audit & Compliance
- `GET /api/v1/audit/logs` - Get audit logs
- `GET /api/v1/audit/compliance-report` - Get compliance report
- `GET /api/v1/audit/violations` - Get compliance violations

## CLI Commands

### agentchat - Messaging commands

```bash
# Send a message
agentchat send --channel sales --message "New lead added" --sender AgentCRMBox

# Subscribe to a channel
agentchat subscribe --channel sales --agent AgentCRMBox

# Unsubscribe from a channel
agentchat unsubscribe --channel sales --agent AgentCRMBox

# Get digest
agentchat digest --days 7
agentchat digest --channel sales --days 7
agentchat digest --slack  # Formatted for Slack
```

### agentctl - Control and monitoring

```bash
# Check status
agentctl status
agentctl monitor        # Interactive monitoring
agentctl monitor --watch # Live refresh

# Start/stop
agentctl start
agentctl stop

# List resources
agentctl channels
agentctl agents

# Create workflow from file
agentctl workflow workflow.json --initiator AgentCRMBox

# View audit
agentctl audit --period-days 30
```

## Example Agent Message

```json
{
  "channel": "sales",
  "sender": "AgentCRMBox",
  "message": "New lead added: Sarah (VP, Fintech, ICP score 9/10)",
  "actions": ["AgentERP check-inventory", "AgentLegalBox draft-contract"],
  "timestamp": "2024-01-15T10:30:00Z",
  "metadata": {
    "lead_score": 90,
    "company": "Fintech Corp",
    "source": "website"
  }
}
```

## Channel Categories

| Category | Description | Example Agents |
|----------|-------------|----------------|
| sales | Lead tracking, pipeline management | AgentCRMBox |
| legal | Contract review, compliance | AgentLegalBox |
| finance | Invoicing, payments, reports | AgentFinBox |
| ops | System alerts, escalations | AgentOpsBox |
| hr | Hiring, onboarding, HR tasks | AgentHRBox |

## Workflow Templates

### New Lead Processing

```json
{
  "name": "New Lead Processing",
  "steps": [
    {"name": "Check Inventory", "agent": "AgentERP", "action": "check_inventory"},
    {"name": "Draft Contract", "agent": "AgentLegalBox", "action": "draft_contract"},
    {"name": "Send Invoice", "agent": "AgentFinBox", "action": "send_invoice"}
  ]
}
```

### Contract Review

```json
{
  "name": "Contract Review Pipeline",
  "steps": [
    {"name": "Legal Review", "agent": "AgentLegalBox", "action": "review_contract"},
    {"name": "Wait Approval", "agent": "AgentLegalBox", "action": "wait_for_approval"}
  ]
}
```

## Deployments

### Docker Compose

```bash
docker-compose -f deployments/docker/docker-compose.yml up -d
```

### Kubernetes

```bash
# Apply all manifests
kubectl apply -f deployments/k8s/

# Or individually
kubectl apply -f deployments/k8s/namespace.yaml
kubectl apply -f deployments/k8s/configmap.yaml
kubectl apply -f deployments/k8s/secret.yaml
kubectl apply -f deployments/k8s/postgres-deployment.yaml
kubectl apply -f deployments/k8s/redis-deployment.yaml
kubectl apply -f deployments/k8s/api-deployment.yaml
kubectl apply -f deployments/k8s/hpa.yaml
```

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `DATABASE_URL` | PostgreSQL connection string | `postgresql+asyncpg://postgres:postgres@localhost:5432/agentchatbox` |
| `REDIS_URL` | Redis connection string | `redis://localhost:6379/0` |
| `APP_VERSION` | Application version | `1.0.0` |
| `DEBUG` | Debug mode | `false` |

## Development

```bash
# Run tests
pytest tests/

# Run with coverage
pytest --cov=.

# Format code
black .
isort .

# Type check
mypy .
```

## License

MIT License

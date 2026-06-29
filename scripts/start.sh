#!/bin/bash
# Start AgentChatBox locally for development

set -e

echo "Starting AgentChatBox..."

# Check dependencies
echo "Checking dependencies..."
python3 --version || { echo "Python 3 required"; exit 1; }
redis-cli ping 2>/dev/null || echo "⚠ Redis not available on localhost:6379"
pg_isready 2>/dev/null || echo "⚠ PostgreSQL not available"

# Install dependencies if needed
echo "Installing dependencies..."
pip install -q -r requirements.txt

# Initialize database
echo "Initializing database..."
python3 scripts/init_db.py

# Start the API server
echo "Starting API server..."
echo "Ready at: http://localhost:8000"
echo "API docs: http://localhost:8000/docs"
echo ""
echo "Press Ctrl+C to stop"

exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

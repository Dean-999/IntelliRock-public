#!/bin/bash
# Development server startup script
# Runs with hot reload enabled

set -e

# Change to backend directory
cd "$(dirname "$0")/.."

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
source venv/bin/activate

# Install dependencies
echo "Installing dependencies..."
pip install -r requirements.txt --quiet

# Set development environment
export DEBUG=true
export LOG_LEVEL=DEBUG
export FORCE_MOCK_SENSORS=true

echo "Starting IntelliRock Dashboard Backend (Development Mode)..."
echo "API Documentation: http://localhost:8000/docs"
echo "Health Check: http://localhost:8000/api/health"
echo ""

# Run with hot reload
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

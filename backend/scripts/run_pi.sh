#!/bin/bash
# Raspberry Pi production server startup script
# Runs without hot reload, uses real sensors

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

# Install dependencies (including Pi-specific libraries)
echo "Installing dependencies..."
pip install -r requirements.txt --quiet

# Install Raspberry Pi sensor libraries
echo "Installing Raspberry Pi sensor libraries..."
pip install pms5003 smbus2 bme280 adafruit-circuitpython-tsl2591 --quiet 2>/dev/null || echo "Warning: Some sensor libraries may not be available"

# Set production environment
export DEBUG=false
export LOG_LEVEL=INFO
export FORCE_MOCK_SENSORS=false

echo "Starting IntelliRock Dashboard Backend (Production Mode)..."
echo "API Documentation: http://$(hostname -I | awk '{print $1}'):8000/docs"
echo "Health Check: http://$(hostname -I | awk '{print $1}'):8000/api/health"
echo ""

# Run production server
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1

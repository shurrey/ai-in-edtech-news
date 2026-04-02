#!/bin/bash
# AI in EdTech News Aggregator - Daily Run Script
#
# This script runs the news aggregator pipeline.
# It can be called manually or scheduled via cron/launchd.

set -e

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

# Change to project directory
cd "$PROJECT_DIR"

# Log file
LOG_DIR="$PROJECT_DIR/logs"
mkdir -p "$LOG_DIR"
LOG_FILE="$LOG_DIR/run-$(date +%Y-%m-%d).log"

# Function to log with timestamp
log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

log "Starting AI in EdTech News Aggregator"

# Check for virtual environment
if [ -d "$PROJECT_DIR/venv" ]; then
    log "Activating virtual environment"
    source "$PROJECT_DIR/venv/bin/activate"
elif [ -d "$PROJECT_DIR/.venv" ]; then
    log "Activating virtual environment"
    source "$PROJECT_DIR/.venv/bin/activate"
fi

# Check if .env exists
if [ ! -f "$PROJECT_DIR/config/.env" ]; then
    log "ERROR: config/.env not found. Please copy config/.env.example to config/.env and configure your API keys."
    exit 1
fi

# Run the aggregator
log "Running pipeline..."
python -m src.main 2>&1 | tee -a "$LOG_FILE"

log "Pipeline completed"

# Clean up old logs (keep last 30 days)
find "$LOG_DIR" -name "run-*.log" -mtime +30 -delete 2>/dev/null || true

log "Done"

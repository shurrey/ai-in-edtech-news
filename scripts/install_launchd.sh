#!/bin/bash
# Install the launchd agent for daily news aggregation

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
PLIST_NAME="com.aiedtech.newsaggregator.plist"
PLIST_SOURCE="$SCRIPT_DIR/$PLIST_NAME"
PLIST_DEST="$HOME/Library/LaunchAgents/$PLIST_NAME"

echo "Installing AI in EdTech News Aggregator launchd agent..."

# Create LaunchAgents directory if needed
mkdir -p "$HOME/Library/LaunchAgents"

# Create logs directory
mkdir -p "$PROJECT_DIR/logs"

# Update paths in plist
sed "s|/Users/shurrey/local/ai-in-edtech-news|$PROJECT_DIR|g" "$PLIST_SOURCE" > "$PLIST_DEST"

# Set permissions
chmod 644 "$PLIST_DEST"

# Unload if already loaded
launchctl unload "$PLIST_DEST" 2>/dev/null || true

# Load the agent
launchctl load "$PLIST_DEST"

echo "Installed successfully!"
echo ""
echo "The aggregator will run at 8:00 AM Monday-Friday."
echo ""
echo "Commands:"
echo "  Run now:    launchctl start com.aiedtech.newsaggregator"
echo "  Stop:       launchctl stop com.aiedtech.newsaggregator"
echo "  Disable:    launchctl unload $PLIST_DEST"
echo "  View logs:  tail -f $PROJECT_DIR/logs/launchd-out.log"
echo ""
echo "To run manually: $PROJECT_DIR/scripts/run_daily.sh"

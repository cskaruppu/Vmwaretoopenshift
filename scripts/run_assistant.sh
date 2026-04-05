#!/bin/bash
# =============================================================================
# Launch the AI Migration Assistant
# =============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

# Check for API key
if [ -z "${ANTHROPIC_API_KEY:-}" ]; then
    echo "ERROR: ANTHROPIC_API_KEY environment variable is not set."
    echo ""
    echo "Set it with:"
    echo "  export ANTHROPIC_API_KEY='your-api-key-here'"
    echo ""
    exit 1
fi

# Set paths
export DASHBOARD_DB="$PROJECT_DIR/dashboard/migration.db"
export ANSIBLE_DIR="$PROJECT_DIR/ansible"

MODE="${1:---cli}"

case "$MODE" in
    --cli)
        echo "Starting AI Migration Assistant (CLI mode)..."
        python3 "$PROJECT_DIR/assistant/migration_assistant.py"
        ;;
    --api)
        echo "Starting AI Migration Assistant (API mode on port ${ASSISTANT_PORT:-5001})..."
        python3 "$PROJECT_DIR/assistant/migration_assistant.py" --api
        ;;
    --help|-h)
        echo "Usage: $(basename "$0") [--cli|--api]"
        echo ""
        echo "  --cli   Interactive terminal chat (default)"
        echo "  --api   REST API server for dashboard integration"
        echo ""
        ;;
    *)
        echo "Unknown option: $MODE"
        echo "Use --help for usage."
        exit 1
        ;;
esac

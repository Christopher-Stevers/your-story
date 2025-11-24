#!/bin/bash
# Bash wrapper for the monorepo command runner
# Usage: ./run.sh <command> [service] [options]

# Activate virtual environment if it exists
if [ -f "venv/bin/activate" ]; then
    source venv/bin/activate
fi

# Execute Python runner
python run.py "$@"


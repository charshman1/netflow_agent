#!/bin/bash
# Quick start script for NetFlow agent

cd /home/netflow_agent

# Activate virtual environment
source venv/bin/activate

# Run the agent
python3 main.py "$@"

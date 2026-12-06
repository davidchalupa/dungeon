#!/bin/bash

# Try python3 first, fall back to python if needed
if ! command -v python3 &> /dev/null; then
    if ! command -v python &> /dev/null; then
        echo "Error: No Python interpreter found!" >&2
        exit 1
    fi
    PYTHON_CMD="python"
else
    PYTHON_CMD="python3"
fi

$PYTHON_CMD -m venv .runvenv
source .runvenv/bin/activate
pip install -r requirements.txt
deactivate

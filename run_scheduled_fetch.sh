#!/bin/zsh
set -euo pipefail

PROJECT_DIR="/Users/atluru/Documents/Stocks/Venkata_Projects/PYTHON_LEARN/JOBSEARCH_APP"
LOG_DIR="$HOME/Library/Logs/jobsearch_app"
OUTPUT_DIR="$HOME/Documents/JobSearchAppExports"

mkdir -p "$LOG_DIR" "$OUTPUT_DIR"

/usr/bin/python3 "$PROJECT_DIR/job_app.py" --headless --output-dir "$OUTPUT_DIR" \
  >> "$LOG_DIR/jobsearch_app.log" 2>> "$LOG_DIR/jobsearch_app.error.log"

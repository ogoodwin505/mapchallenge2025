#!/bin/bash
LOGFILE="longest_view_run_$(date '+%Y%m%d_%H%M%S').log"
source venv/bin/activate
python find_longest_view_systematic.py "$@" 2>&1 | while IFS= read -r line; do
    echo "$(date '+%Y-%m-%d %H:%M:%S') $line"
done | tee "$LOGFILE"

#!/usr/bin/env bash
set -u
cd "$(git rev-parse --show-toplevel)" || exit 1
export PYTHONPATH="$PWD/experiments/011/.runtime:$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
export HF_HUB_OFFLINE=1
.venv/bin/python -u experiments/023/run.py --execute
execution_status=$?
printf '%s\n' "$execution_status" > experiments/023/execution.exitcode
.venv/bin/python -u experiments/023/analyze.py > experiments/023/analysis.log 2>&1
analysis_status=$?
printf '%s\n' "$analysis_status" > experiments/023/analysis.exitcode
if [ "$execution_status" -ne 0 ]; then
    exit "$execution_status"
fi
exit "$analysis_status"

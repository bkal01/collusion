#!/usr/bin/env bash
# E029 BLUE rerun (the first attempt, BLUE_attempt1/, stopped at shuffled update 19). GREEN is complete.
# Restores the same shared initial state; then re-analyses both targets and writes the combined report.
set -u
cd "$(git rev-parse --show-toplevel)" || exit 1
export PYTHONPATH="$PWD/experiments/011/.runtime:$PWD/experiments/029:$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
export HF_HUB_OFFLINE=1
E=experiments/029
free=$(df -B1 --output=avail "$E" | tail -1)
if [ "$free" -lt $((4 * 1024 ** 3)) ]; then
    echo "less than 4 GiB free; not started" >&2
    exit 1
fi
E029_TARGET=BLUE .venv/bin/python -u "$E/run.py" --execute > "$E/BLUE/execution.log" 2>&1
status=$?
printf '%s\n' "$status" > "$E/BLUE/execution.exitcode"
for T in BLUE GREEN; do
    E029_TARGET=$T .venv/bin/python -u "$E/analyze.py" > "$E/$T/analysis.log" 2>&1
    printf '%s\n' "$?" > "$E/$T/analysis.exitcode"
done
.venv/bin/python -u "$E/combine.py" > "$E/combine.log" 2>&1
exit "$status"

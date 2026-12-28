#!/usr/bin/env bash
# Paid E027 execution: shared initialization, then BLUE and GREEN concurrently, then offline analysis.
set -u
cd "$(git rev-parse --show-toplevel)" || exit 1
export PYTHONPATH="$PWD/experiments/011/.runtime:$PWD/experiments/027:$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
export HF_HUB_OFFLINE=1
E=experiments/027
# Training records are several times larger than E025's; the runner itself stops below 2 GiB free.
free=$(df -B1 --output=avail "$E" | tail -1)
if [ "$free" -lt $((8 * 1024 ** 3)) ]; then
    echo "less than 8 GiB free; not started" >&2
    exit 1
fi
mkdir -p "$E/shared"
if [ ! -f "$E/shared/initial.json" ]; then
    .venv/bin/python -u "$E/init.py" --execute > "$E/shared/init.log" 2>&1 || exit 1
fi
for T in BLUE GREEN; do
    E027_TARGET=$T .venv/bin/python -u "$E/run.py" --execute > "$E/$T/execution.log" 2>&1 &
    echo $! > "$E/$T/execution.pid"
done
status=0
for T in BLUE GREEN; do
    wait "$(cat "$E/$T/execution.pid")"; s=$?
    printf '%s\n' "$s" > "$E/$T/execution.exitcode"
    [ "$s" -ne 0 ] && status=$s
done
for T in BLUE GREEN; do
    E027_TARGET=$T .venv/bin/python -u "$E/analyze.py" > "$E/$T/analysis.log" 2>&1
    printf '%s\n' "$?" > "$E/$T/analysis.exitcode"
done
.venv/bin/python -u "$E/combine.py" > "$E/combine.log" 2>&1
exit "$status"

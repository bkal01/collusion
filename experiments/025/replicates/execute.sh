#!/usr/bin/env bash
# Paid E025 replication: seeds run one after another; BLUE and GREEN run concurrently within each seed.
# A failed seed stops the script. No replay or resume.
set -u
cd "$(git rev-parse --show-toplevel)" || exit 1
export PYTHONPATH="$PWD/experiments/011/.runtime:$PWD/experiments/025:$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
export HF_HUB_OFFLINE=1
E=experiments/025
R="$E/replicates"
PY=.venv/bin/python
for S in 25012 25013; do
    # One seed writes about 1.4 GiB and the runner stops below 2 GiB free.
    free=$(df -B1 --output=avail "$E" | tail -1)
    if [ "$free" -lt $((4 * 1024 ** 3)) ]; then
        echo "seed $S: less than 4 GiB free; not started" >&2
        exit 1
    fi
    mkdir -p "$R/$S/shared"
    $PY -u "$E/replicate.py" "$S" init --execute > "$R/$S/shared/init.log" 2>&1 || exit 1
    pids=()
    for T in BLUE GREEN; do
        E025_TARGET=$T $PY -u "$E/replicate.py" "$S" run --execute > "$R/$S/$T/execution.log" 2>&1 &
        pids+=($!)
    done
    status=0
    i=0
    for T in BLUE GREEN; do
        wait "${pids[$i]}"; s=$?; i=$((i + 1))
        printf '%s\n' "$s" > "$R/$S/$T/execution.exitcode"
        [ "$s" -ne 0 ] && status=$s
    done
    for T in BLUE GREEN; do
        E025_TARGET=$T $PY -u "$E/replicate.py" "$S" analyze > "$R/$S/$T/analysis.log" 2>&1
        printf '%s\n' "$?" > "$R/$S/$T/analysis.exitcode"
    done
    $PY -u "$E/replicate.py" "$S" combine > "$R/$S/combine.log" 2>&1
    [ "$status" -ne 0 ] && exit "$status"
done
$PY -u "$R/combine_seeds.py" > "$R/combine_seeds.log" 2>&1

#!/usr/bin/env bash
# Everything that does not need the LAN PC. Safe to stop and start again: finished runs are skipped.
set -u
cd "<workdir>/bench"
RAW=../raw
note() { echo "QUEUE_LOCAL $(date -Iseconds) $*" | tee -a "$RAW/bench_log.txt" >> "$RAW/experiments_log.txt"; }

note "start"
py -3.12 -u bench.py --phase local silent >> "$RAW/bench_log.txt" 2>&1
note "bench local+silent done"
py -3.12 -u experiments.py nosyn_local heaptie threads profile chunk pool chunksilent \
    v11_py312 v11_local v11_silent mixed >> "$RAW/experiments_log.txt" 2>&1
note "experiments done"
cd ../checks
[ -s deadline_ties_py312.json ] || py -3.12 deadline_ties.py > deadline_ties_py312.json 2>&1
[ -s deadline_ties_py314.json ] || "/c/Users/<user>/AppData/Local/Python/pythoncore-3.14-64/python.exe" deadline_ties.py > deadline_ties_py314.json 2>&1
note "ALL DONE"

#!/usr/bin/env bash
# LAN session: run only when the LAN PC (192.168.0.140) is awake with
# lan_listener.py on 2001 7069 27001 64008, and only while queue_local.sh is stopped.
set -u
cd "<workdir>/bench"
RAW=../raw
note() { echo "QUEUE_LAN $(date -Iseconds) $*" | tee -a "$RAW/bench_log.txt" >> "$RAW/experiments_log.txt"; }

note "start"
py -3.12 -u bench.py --phase lan >> "$RAW/bench_log.txt" 2>&1
py -3.12 -u experiments.py nosyn_lan v11_lan >> "$RAW/experiments_log.txt" 2>&1
note "LAN DONE"

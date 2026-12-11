# Benchmark data for the TargetPortScanner report

This folder holds the scripts, raw run records and logs behind the report
*TargetPortScanner: Single-Threaded TCP Connect Scanning and Refusal-Latency
Mitigation on Windows* (Burhanuddin, December 2026).

- Scanner code: this repository. **v1.0.0** is the fixed-chunk version and
  **v1.1.0** (commit `b989422`) is the sliding-window version that the report evaluates.
  The v1.1 runs of 10 December 2026 used the v1.1 code before it was committed; the
  committed code is identical to it. The runs of 11 December 2026
  used the committed code.
- The baselines in `bench/baseline_threads.py` (one thread per port, pool of 400
  threads) were written only for this comparison. They are **not** part of the scanner.
- Scans targeted only devices owned by the author (127.0.0.1 and one LAN PC) and one
  unused address on the author's home network. The router was never scanned.

## Test system

One laptop: Intel Core i5-10210U, 7.8 GB RAM, Windows 11 Pro build 26300.
Scans ran on Python 3.14.7, except the Python 3.12 tests (`heaptie`, `v11_py312`), which
ran on Python 3.12.10. The harness used Python 3.12.10 and psutil 7.2.2.

| Target | Address | Known open ports |
|---|---|---|
| Loopback | 127.0.0.1 | 50 from `bench/listener.py` (seed 2026), list in `raw/listener_ports.json` |
| LAN PC | 192.168.0.140 | 2001, 7069, 27001, 64008 (`bench/lan_listener.py`, run on the LAN PC) |
| Silent address | 192.168.0.250 | none (no device; ARP table checked before every run) |
| Mixed target | 127.0.0.1 + silent ports | silent ports from `bench/mixed_listener.py` (`SO_CONDITIONAL_ACCEPT`) |

## Privacy edits in this copy

- The Windows user name is replaced with `<user>`, and private folder paths with
  `<workdir>` (benchmark folder) and `<nmapdir>` (Nmap comparison folder).
- MAC addresses are replaced: in text files with `<router-mac>`, `<lan-pc-mac>` and
  `<laptop-mac>`; in the binary capture `checks/packet_capture.pcapng` with
  `02:00:00:00:00:01` (router), `…:02` (LAN PC) and `…:03` (laptop).
- In `checks/packet_capture.txt`, other hardware addresses, adapter GUIDs, link-local
  and private IPv6 addresses and the names of VPN and Wi-Fi adapters are replaced with
  placeholders such as `<if-guid-1>`. In the `.pcapng` header the laptop model is
  replaced with `<laptop-model>`.
- The raw `.etl` capture is not included; `.pcapng` and `.txt` hold the same packets.
- No numbers or results were changed.

## Folder layout

| Path | Content |
|---|---|
| `bench/` | Harness: `bench.py` (first series), `experiments.py` (extra experiments), `rerun_mains.py` (second series), `rerun_v11.py` (v1.1 profile and silent-address runs), `run_one.py` (one scan per child process), baselines, listeners, `summarize.py` and `summarize_rerun.py` (summaries), `analyze_extra.py` (Figure 2 and model), `make_figures.py` (Figure 1), `queue_local.sh` (runs that need only this PC) and `queue_lan.sh` (runs that need the LAN PC); the actual order of the runs is in `raw/bench_log.txt` and `raw/experiments_log.txt` |
| `checks/` | Single tests: SYN retry timing, packet capture, deadline ties, silent-port listener, bug checks. Each `*_output.txt` is the saved output of the script with the same name. `lan_sweep.txt` and `lan_sweep_2.txt` are ping and ARP checks of the home network (PowerShell, see `raw/commands.txt`). `backlog_test` and `unreachable_test` are extra checks that the report does not cite. |
| `raw/runs.jsonl`, `raw/runs.csv` | First series (`bench.py`), one record per run |
| `raw/experiments.jsonl` | Extra experiments (`experiments.py`), one record per run |
| `raw/runs_rerun_mains.jsonl` | Second series on mains power (`rerun_mains.py`), 11 Dec 2026 |
| `raw/runs_rerun_v11.jsonl`, `raw/profile_v11_10000_r*.txt` | v1.1 profile and v1.1 on the silent address with 65,535 ports (`rerun_v11.py`), 11 Dec 2026, mains power |
| `raw/summary.csv`, `raw/summary.json` | Mean, SD, min, max per target, program and size for the first series |
| `raw/summary_rerun_mains.csv` | Mean and SD of wall time, mean CPU time and memory, and open ports found per target and program for the second series (`bench/summarize_rerun.py`) |
| `raw/extra_summary.json` | Statistics of the extra experiments, the mixed-target model and Figure 2 data |
| `raw/logs*/` | stdout and stderr of every child process |
| `raw/system_*.json` | System state (hardware, versions, power) at the start of each `bench.py` session. `experiments.py` sessions have no such file; `rerun_mains.py` and `rerun_v11.py` record the power state in every run record (`power_plugged_before`, `power_plugged_after`). |
| `nmap_comparison/` | Nmap 7.80 / 7.993 comparison and the matching scanner runs (report Section 5.2) |

## Where each number in the report comes from

Each run record holds the child's own measurements in `child` (`wall_s`, `cpu_user_s`,
`cpu_system_s`, `mem_after_scan.peak_working_set_mb`, `open_ports`) and the watchdog
data in `watchdog`.

**Open ports and false positives.** Compare `child.open_ports` with the known open
ports (`raw/listener_ports.json` for 127.0.0.1, `raw/lan_truth.json` for the LAN PC).
On 127.0.0.1 every run also reports the same Windows service ports: 135, 445 and 5040
in ports 1 to 10,000, and these plus 27000, 27015, 49664 to 49668, 49674, 49676, 55889
and 63026 in ports 1 to 65,535. Do not use the field `unexplained_open` for this check.
It compares the scan with a snapshot of the listening ports that the harness took
before and after each run (psutil), and that snapshot sometimes missed service ports.
In `raw/runs_rerun_mains.jsonl` it also lists the 4 known LAN ports, because
`rerun_mains.py` does not read `lan_truth.json`. One run outside the report tables,
`threads_65535_r2` in `raw/experiments.jsonl` (thread per port, experiment `threads`),
reported 8 more open ports, 49771 to 49778, which no other run reported. These ports
are in the Windows ephemeral range, so the likely cause is a TCP self-connect (a
socket whose source port is the same as its destination port); this is not proven.
The report does not use the open ports of this run.

| Report item | Source |
|---|---|
| Table 1, 127.0.0.1, 10,000 ports (all 3 programs) | `raw/summary_rerun_mains.csv` (second series) |
| Table 1, 127.0.0.1, 65,535 ports, TargetPortScanner | `raw/experiments.jsonl`, `v11_local_v11_65535_r1..r5` |
| Table 1, 127.0.0.1, 65,535 ports, pool and thread per port | `raw/summary.csv`, phase `local` |
| Table 1, LAN PC, 65,535 ports (all 3 programs) | `raw/summary_rerun_mains.csv` (second series) |
| Table 1, silent address, TargetPortScanner | `raw/experiments.jsonl`, `v11_silent_10000_r1..r5` |
| Table 1, silent address, pool and thread per port | `raw/summary.csv`, phase `silent` |
| Table 2, "off" columns | as Table 1 |
| Table 2, "on", TargetPortScanner | `raw/experiments.jsonl`, `v11_local_v11fast_65535_*`, `v11_lan_v11fast_65535_*` |
| Table 2, "on", pool and thread per port | `raw/experiments.jsonl`, experiments `nosyn_local`, `nosyn_lan` |
| Section 5.1, pool memory per task (about 2 KB) and per thread (400 threads, about 14 MB) | `raw/experiments.jsonl`, experiment `pool` (50 to 1,600 workers, 4,000 ports), and `raw/summary.csv`, phase `local`, impl `pool`, 65,535 ports |
| Section 5.1, thread per port from 1,000 to 65,535 ports (11 sizes, 5 runs each), mean times and sampled live threads (about 13,300 to 13,540 from 16,000 ports on) | `raw/experiments.jsonl`, experiment `threads` (`watchdog.max_threads`, `child.extra.max_active_threads_sampled`) |
| Section 5.1, closed ports without an answer on the LAN PC (pool: 1, 11, and 1) | `raw/runs_rerun_mains.jsonl`, `child.extra.result_codes`, code `10035` |
| Section 5.2, filtered ports of the scanner on the LAN PC, with and without fast refusal | `child.extra.summary.filtered` in `raw/runs_rerun_mains.jsonl` (off) and in `raw/experiments.jsonl`, `v11_lan_v11fast_65535_*` (on) |
| Section 5.1, ephemeral-port exhaustion on the silent address | `raw/logs/silent_threads_65535_r*.stdout.txt` (`result_codes`, `max_active_threads_sampled`) |
| Section 5.1, TargetPortScanner on the silent address, 65,535 ports | `raw/runs_rerun_v11.jsonl`, `rerun_v11_silent_65535_r1..r5` |
| Abstract and Section 5.2, profile (share of time in `select()`) | `raw/profile_v11_10000_r1..r3.txt` (records `rerun_v11_profile_10000_r*` in `raw/runs_rerun_v11.jsonl`) |
| Section 5.2, 2.02 s refusal and 0.001 s with the option | `checks/windows_retry_test_output.txt` |
| Section 5.2, packet capture | `checks/packet_capture.pcapng`, `checks/packet_capture.txt`, `checks/packet_capture_analysis.txt`, `checks/packet_capture_test_output.txt` |
| Section 5.2, `TCP_MAXRTMS` gives 10060 | `checks/windows_retry_test_output.txt` (option 14) |
| Section 5.2, Comparison with Nmap | `nmap_comparison/` (see below) |
| Section 5.2, port 137 refused with 10013 (`WSAEACCES`) | `checks/port137_test_output.txt` (`checks/port137_test.py`) |
| Section 5.3, model constant for one refused attempt (2.021 s) | `checks/bugcheck_output.txt` (read by `bench/analyze_extra.py`), also in `raw/extra_summary.json`, key `closed_latency_s` |
| Section 5.1, error 10035 is the timeout code of `connect_ex()` | `raw/runs.jsonl`, phase `silent`, impl `pool` and `threads`: `child.extra.result_codes` is `10035` for every port |
| Section 5.2, live threads of thread per port with and without fast refusal (at most 9; about 11,700 to 13,300) | `watchdog.max_threads` and `child.extra.max_active_threads_sampled` in `raw/experiments.jsonl`, `nosyn_local_threads_65535_*`, and in `raw/runs.jsonl`, `local_threads_65535_*`; the list of finished threads is in `bench/baseline_threads.py`, `scan_thread_per_port` |
| Section 5.3, start cost per socket (0.04 to 0.09 ms) and the 0.8% configuration | `raw/extra_summary.json`, key `mixed`, fields `start_cost_ms` and `model_s` at density 0 (`bench/analyze_extra.py`, function `mixed`) |
| Section 5.3 and Figure 2, mixed target and model | `raw/experiments.jsonl`, experiment `mixed`; `raw/extra_summary.json`, key `mixed` |
| Section 5.3, fixed chunks of size b (50 to 513) | `raw/experiments.jsonl`, experiment `chunk` |
| Section 3, deadline ties on Python 3.12 / 3.14 | `checks/deadline_ties_py312.json`, `checks/deadline_ties_py314.json`; `raw/experiments.jsonl`, experiments `heaptie`, `v11_py312` |
| Section 2, 512 / 513 sockets in `select()` | `raw/experiments.jsonl`, `chunk` with `--batch 512` and `--batch 513` |
| Sections 1 and 5.1, 16,384 ephemeral ports | `checks/ephemeral_range.txt` |
| Section 4, silent ports with `SO_CONDITIONAL_ACCEPT` (no answer in 20 s) | `checks/conditional_accept_test_output.txt` |
| Section 4, test system (CPU, RAM, Windows build, Python and psutil versions) | `raw/system_*.json` |
| Section 4, no false positives in Tables 1 and 2 (other open ports on 127.0.0.1: 3 in 1 to 10,000, 14 in 1 to 65,535) | `child.open_ports` in the source records of Tables 1 and 2, compared with `raw/listener_ports.json` and `raw/lan_truth.json` (see "Open ports and false positives" above) |
| Section 4, CPU load before each run (mean 2%, max 26%) | field `background_cpu_percent` in `runs.jsonl`, `experiments.jsonl`, `runs_rerun_mains.jsonl`, `runs_rerun_v11.jsonl` |

## nmap_comparison/

| File | Content |
|---|---|
| `run_nmap2.py` | Runs one Nmap scan (`-sT -Pn -n`), records wall time and port states; 30-minute watchdog |
| `run_scanner.py` | Runs TargetPortScanner v1.1 through its own `__main__` input, records wall time |
| `listener.py` | 25 test ports on 127.0.0.1 (seed 2026) for these runs |
| `results_2026-12-11/` | Final runs after a restart: `runs_old.log` (Nmap 7.80), `runs_new.log` (Nmap 7.993), `runs_scanner_lo.log`, `runs_scanner_lan.log`, and the Nmap XML output |
| `results_2026-12-10/` | First, preliminary runs with Nmap 7.80 (stopped; repeated on 11 Dec). The loopback runs were made with `run_nmap.py`, the LAN runs with an earlier version of `run_nmap2.py` (before the 30-minute watchdog and the CPU field were added). |
| `single_port_test/` | Nmap 7.80 on one closed port: default timeout and 5 s timeout, 3 attempts each |
| `run_nmap.py` | Early loopback-only version of `run_nmap2.py` (first night) |

`out_lan_old2.xml`, `out_lan_old3.xml` (10 Dec) and `out_old_lan5.xml` (11 Dec) are
incomplete because those runs were stopped: `out_lan_old2.xml` by hand after about
35 minutes (over the 30-minute rule; the script had no watchdog yet), `out_lan_old3.xml`
by hand after about 22 minutes, when all Nmap tests were moved to the next day after a
restart, and `out_old_lan5.xml` by the 30-minute watchdog. The run logs record this.

These wall times include process start, so they are a little longer than the `wall_s`
values of `run_one.py`, which time the scan only (for example 0.88 s against 0.84 s
for 10,000 ports on 127.0.0.1).

## Second series and data not included

- **Second series.** The rows of Table 1 for 127.0.0.1 with 10,000 ports and for the
  LAN PC with 65,535 ports, and the LAN "off" column of Table 2, come from a second
  series on 11 December 2026 (`raw/runs_rerun_mains.jsonl`), with all three programs
  in rotating order and mains power checked before and after every run. The
  first-series runs of these groups stay in `raw/runs.jsonl` but are not used in the
  report.
- **v1.0 results kept for reference.** In the first series (`bench.py`), impl `async`
  is the v1.0 fixed-chunk version. Its profile (`raw/profile_async_10000_r*.txt`) and
  its silent-address runs with 65,535 ports (`silent_async_65535_r*` in
  `raw/runs.jsonl`) are not used in the report; the report uses the v1.1 runs of
  `rerun_v11.py` for both. The v1.0 results are close: 98% of the time in `select()`,
  and 1,234.6 s on the silent address.
- **Not included:** 37 first-series runs of 9–10 December 2026 (23:59 to 01:05). The
  laptop ran on battery during these runs. Battery power is not the test environment of
  the report, which uses only runs on mains power, so these runs are left out. Some
  first-series groups that the report does not use therefore have fewer than 5 runs.
  Also not included: a first LAN attempt while the LAN PC's ports were closed, a full
  scan of the LAN PC with the scanner's own interface, and four manual output files of
  v1.1 checks without a saved script.
- `raw/bench_log.txt`, `raw/experiments_log.txt` and `raw/commands.txt` are the
  console logs and command notes of the included runs.
- `bench/make_figures.py` writes Figure 1 and `bench/analyze_extra.py` writes Figure 2, each
  as PNG and PDF, to `figures/`; the report uses the PDF files. That folder is not included
  here.

## Running the benchmarks again

1. Windows, Python 3.14 (scans) and Python 3.12 with psutil (harness).
2. Put two copies of the scanner next to `bench/`: tag `v1.0.0` in `socket-scanner/`
   and tag `v1.1.0` in `socket-scanner-v1.1/`.
3. In `bench/bench.py`, set `PY314` to your Python 3.14 path and `LAN_MAC` to the MAC
   address of your LAN PC. In `bench/experiments.py`, set `PY312` to your Python 3.12
   path. Change the IP addresses to your own devices only.
4. On the LAN PC: `python lan_listener.py 2001 7069 27001 64008`.
5. From `bench/`:
   - `py -3.12 bench.py --phase local lan silent`
   - `py -3.12 experiments.py <name> [<name> ...]` (names are listed in `experiments.py`)
   - `py -3.12 rerun_mains.py <LAN-PC-MAC>` and `py -3.12 rerun_v11.py`
   - `py -3.12 summarize.py`, `py -3.12 summarize_rerun.py` and `py -3.12 analyze_extra.py`

Scan only devices you own or may test.

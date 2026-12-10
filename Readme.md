# TargetPortScanner

A bare-metal, event-driven port scanner built entirely with Python's standard library. 

No external dependencies. No thread-bloat. Just raw sockets and I/O multiplexing.

## Why I Built This

I knew `nmap` existed, but I wanted to understand what was actually happening under the hood. I wanted to understand how sockets are built, how they function as file descriptors at the OS level, and how network stacks handle timeouts. 

This project was my hands-on transition from basic blocking operations to non-blocking I/O multiplexing.

## Usage

This tool relies exclusively on the Python Standard Library. There is no `requirements.txt`.

It needs Python 3.12 or newer (tested on Python 3.12.10 and 3.14.7, Windows 11).

Simply run the script:
```bash
python Target_scanner.py
```

*Note: A compiled `.exe` is also available in the releases tab if you prefer to run it natively without a Python environment.*


## Under the Hood: Engineering Decisions

When I started, I used a standard blocking approach, spawning threads for every port. For a few ports, it was fine. For thousands, it crashed my system. Threading is a trap for network I/O. Here is how I solved the bottlenecks:

*   **Event-Driven Multiplexing:** Instead of waiting on blocked threads, the scanner uses the `selectors` module. The program registers sockets and goes to sleep, letting the OS kernel wake it up only when a socket's status changes (`DefaultSelector` picks `select()` on Windows and `epoll` on Linux).
*   **Staying Under the 512 Limit:** CPython builds its `select()` for Windows with `FD_SETSIZE = 512` (the Winsock default is 64), so one `select()` call can watch at most 512 sockets; 513 raises `ValueError`. The scanner keeps at most 400 sockets in flight.
*   **Min-Heap Deadline Management:** I/O multiplexing doesn't automatically kill dead connections. If a port silently drops packets (stealth firewall), the socket stays open. I implemented a min-heap priority queue to track timeout deadlines (7.5 s per socket), aggressively culling expired sockets to prevent memory leaks and keep the scanner snappy. Heap entries are `(deadline, counter, socket)`: the counter breaks ties, so two equal deadlines never make `heapq` compare two sockets.

## What Changed in v1.1

*   **Sliding window:** v1.0 scanned fixed chunks of 400 ports, and each chunk waited for its slowest socket. v1.1 starts the next port as soon as any socket finishes, so a few silent ports no longer hold up the whole scan.
*   **Filtered ports:** a port with no answer before the deadline is counted as filtered, not closed. The scan ends with `Summary: open=<n> closed=<n> filtered=<n>`.
*   **Fast refusal (Windows, optional):** Windows retries the SYN for about 2 s after a closed port answers with RST. The `TCP_NOSYNRETRIES` socket option stops that retry, so closed ports fail at once. Trade-off: a SYN lost on the network is not resent either, so use it on reliable networks.
*   **Fixes:** crash on Python 3.12 (equal deadlines in the heap), deadlines use `time.monotonic()`, port input is checked (1 to 65535), bad input prints an error instead of a traceback, and IPv6 targets work.

## Disclaimer

This is a **noisy, direct connection scanner**. It actively completes the TCP handshake (`connect_ex`). Running this against commercial servers or infrastructure you do not own will likely trigger security alerts and may get your IP banned. **Use only on networks you own or have explicit permission to test.**

## Let's Connect

This was a major learning project for me regarding low-level networking. If you have ideas on how to optimize this further (especially regarding Linux `epoll` integration), I'd love to chat. 

Reach out on [LinkedIn](https://www.linkedin.com/in/burhanuddin-cyber/).
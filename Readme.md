# TargetPortScanner

A bare-metal, event-driven port scanner built entirely with Python's standard library. 

No external dependencies. No thread-bloat. Just raw sockets and I/O multiplexing.

## Why I Built This

I knew `nmap` existed, but I wanted to understand what was actually happening under the hood. I wanted to understand how sockets are built, how they function as file descriptors at the OS level, and how network stacks handle timeouts. 

This project was my hands-on transition from basic blocking operations to non-blocking I/O multiplexing.

## Usage

This tool relies exclusively on the Python Standard Library. There is no `requirements.txt`.

Simply run the script:
```bash
python target_scanner.py
```

*Note: A compiled `.exe` is also available in the releases tab if you prefer to run it natively without a Python environment.*


## Under the Hood: Engineering Decisions

When I started, I used a standard blocking approach, spawning threads for every port. For a few ports, it was fine. For thousands, it crashed my system. Threading is a trap for network I/O. Here is how I solved the bottlenecks:

*   **Event-Driven Multiplexing:** Instead of waiting on blocked threads, the scanner uses the `selectors` module. The program registers sockets and goes to sleep, letting the OS kernel wake it up only when a socket's status changes (using `select()` on Windows, with plans for `epoll` on Linux).
*   **Bypassing the Windows 512 Limit:** Windows has a hard limit on the `select()` module—it can only monitor 512 file descriptors at once. To prevent crashes during full-range scans (65,535 ports), the scanner processes ports asynchronously in chunks of 400.
*   **Min-Heap Deadline Management:** I/O multiplexing doesn't automatically kill dead connections. If a port silently drops packets (stealth firewall), the socket stays open. I implemented a min-heap priority queue to track timeout deadlines, aggressively culling expired sockets to prevent memory leaks and keep the scanner snappy.

## Disclaimer

This is a **noisy, direct connection scanner**. It actively completes the TCP handshake (`connect_ex`). Running this against commercial servers or infrastructure you do not own will likely trigger security alerts and may get your IP banned. **Use only on networks you own or have explicit permission to test.**

## Let's Connect

This was a major learning project for me regarding low-level networking. If you have ideas on how to optimize this further (especially regarding Linux `epoll` integration), I'd love to chat. 

Reach out on [LinkedIn](https://www.linkedin.com/in/burhanuddin-cyber/).
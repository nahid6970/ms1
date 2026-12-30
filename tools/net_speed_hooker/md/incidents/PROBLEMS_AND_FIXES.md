# Incident Report: Problems & Fixes — NetSpeed Hooker

## 1. WinDivert Driver Locking & Handle Exhaustion
### Problem
Unexpected termination of `glasswire_monitor.py` or `net_speed_monitor_wd.py` leaves active WinDivert handles open in the Windows kernel, preventing subsequent initialization and causing socket dropping.
### Diagnosis
The underlying ` WinDivert` handle is not explicitly closed when Python intercepts `SIGINT` or `SIGTERM` without a proper teardown sequence.
### Resolution
Implemented explicit shutdown handlers (`shutdown(unlink_shm=True)` / `closeEvent`) across all WinDivert-dependent modules. Ensured `pydivert.WinDivert` context managers are safely closed and shared memory segments are unlinked upon exit.

## 2. Shared Memory Corruption & IPC Segment Collision
### Problem
Multiple instances of desktop monitors colliding or failing to attach to the shared memory segment (`SHM_NAME = "mypygui_netspeed"`), leading to `FileExistsError` or `FileNotFoundError`.
### Diagnosis
Static allocation of a $65536$-byte shared memory segment without pre-check or exception handling for pre-existing segment cleanup.
### Resolution
Added robust try-except wrapping around `SharedMemory` attachment. In the event of a collision during initialization, the system attempts to unlink the stale segment before allocation.

## 3. IPv4-Mapped IPv6 Address Resolution Mismatch
### Problem
Dual-stack network adapters report connections using IPv4-mapped IPv6 addresses (e.g., `::ffff:192.168.1.1`), causing regex and IP classification lookups to fail or misidentify LAN traffic as WAN.
### Diagnosis
Python's `ipaddress` module treats `::ffff:` addresses as native IPv6 unless explicitly normalized, breaking subnet inclusion checks against `_LAN_NETWORKS_V4`.
### Resolution
Implemented `_normalize_ip(ip_str)` utility function. Strips IPv6 mapping prefixes and extracts the underlying IPv4 address before passing addresses to `is_private_ip()`.

## 4. SQLite Database Locking During High-Frequency Flush
### Problem
SQLite database (`traffic.db`) locks up (`sqlite3.OperationalError: database is locked`) during telemetry batch flushes while the frontend is executing long-range historical queries.
### Diagnosis
Default SQLite rollback journal mode blocks concurrent reads during write transactions.
### Resolution
Moved writes to a dedicated queue-backed writer, coalesced queued operations into concise transactions, and provided a separate reader connection. Configured WAL, `synchronous=NORMAL`, a busy timeout, and a 1-second commit cadence to reduce contention during historical queries.

## 5. Python Packet Processing Overhead Under Saturation
### Problem
Parsing every packet and crossing the Python boundary individually can consume substantial CPU at high packet rates.
### Diagnosis
Packet decoding and per-packet Python dispatch sit directly on the capture hot path.
### Resolution
Added an optional Rust native capture/parser library. Native WinDivert threads parse packets into compact records and push them through a preallocated SPSC ring, which Python drains in batches. The monitor retains pydivert and pure-Python fallbacks. The dashboard exposes the active capture engine and ring-drop count.

## 6. Repeated Graph Path Rendering During UI Updates
### Problem
Polling and interaction can repeatedly rebuild the same wave geometry.
### Resolution
Cache the wave layer in an offscreen canvas where available and coalesce graph redraws with `requestAnimationFrame`; invalidate the cache when graph inputs change.

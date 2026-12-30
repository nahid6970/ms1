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
Configured telemetry threads to batch writes into memory dictionaries (`DB_FLUSH_INTERVAL = 5.0`) and enforce concise transactions. Applied PRAGMA journal_mode=WAL (Write-Ahead Logging) to permit simultaneous reader and writer connections.

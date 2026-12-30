# Developer Log & Roadmap — NetSpeed Hooker

## Active Development Status
- Consolidation of telemetry ingestion between PyQt6 native desktop clients (`net_speed_monitor_wd.py`) and the Flask Web Dashboard (`glasswire_monitor.py`).
- Performance tuning of `TrafficEngine._flow_loop` under high-packet saturation ($>100k$ packets/sec).

## Technical Debt & Refactoring Notes
- **WinDivert Native Handles**: Ensure proper cleanup and unlinking of shared memory segments (`SharedMemory.unlink()`) during unexpected process termination.
- **SQLite Concurrency**: Migrate high-frequency metrics buffering from per-bucket memory dictionaries to WAL (Write-Ahead Logging) mode in `traffic.db` to prevent database locking during intensive queries.
- **CSS Variable Encapsulation**: Transition hardcoded theme colors in `style.css` to scoped CSS variables to simplify runtime theme injection.

## Near-Term Roadmap
1. **Packet Injection / Shaping**: Implement bandwidth throttling per process via WinDivert packet queuing.
2. **Export Capabilities**: Add CSV/JSON export functionality for selected temporal ranges in the scrubber interface.
3. **Headless Linux Port**: Evaluate ` eBPF` / `libpcap` hooks to replicate WinDivert functionality on non-Windows environments.

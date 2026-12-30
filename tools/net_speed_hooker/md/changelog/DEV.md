# Developer Log & Roadmap — NetSpeed Hooker

## Active Development Status
- Consolidation of telemetry ingestion between PyQt6 native desktop clients (`net_speed_monitor_wd.py`) and the Flask Web Dashboard (`glasswire_monitor.py`).
- Benchmark and tune the optional Rust capture path, Python batch-drain sizing, and process attribution under high packet rates; observe the exposed ring-drop count.

## Technical Debt & Refactoring Notes
- **WinDivert Native Handles**: Ensure proper cleanup and unlinking of shared memory segments (`SharedMemory.unlink()`) during unexpected process termination.
- **Native Build/Distribution**: The Rust DLL is optional and discovered from Cargo target output or the project root. Cargo `target/` build metadata/artifacts are currently tracked; decide on a clean distribution strategy and whether to remove generated artifacts from version control.
- **SQLite Concurrency**: Monitor queue growth and writer error behavior under prolonged load; current writer coalesces queued operations and commits on a one-second cadence.
- **CSS Variable Encapsulation**: Transition hardcoded theme colors in `style.css` to scoped CSS variables to simplify runtime theme injection.

## Near-Term Roadmap
1. **Packet Injection / Shaping**: Implement bandwidth throttling per process via WinDivert packet queuing.
2. **Export Capabilities**: Add CSV/JSON export functionality for selected temporal ranges in the scrubber interface.
3. **Headless Linux Port**: Evaluate ` eBPF` / `libpcap` hooks to replicate WinDivert functionality on non-Windows environments.

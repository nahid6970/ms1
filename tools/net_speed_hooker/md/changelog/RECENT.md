# Recent Changes — NetSpeed Hooker

## v2.1.0 — WinDivert Architecture Consolidation & Web UI Overhaul
- Migrated primary visualization engine to a Flask-hosted web dashboard (`glasswire_monitor.py`) paired with WinDivert socket interception.
- Implemented GlassWire-inspired aesthetics: multi-theme support (Dark Purple, Clean Light, Cyberpunk), anti-aliased canvas spline graphs, and dual-handle temporal scrubber navigation.
- Added asynchronous lookup workers (`EnrichmentWorker`) for batched GeoIP resolution (`ip-api.com`) and reverse DNS mapping.
- Replaced native HTML dropdowns with frosted glass custom select components (`upgradeSelect`) featuring live search and adaptive positioning.
- Integrated dynamic system font enumeration and typography targeting from Windows Registry hives.

## v2.0.0 — Shared Memory IPC & Firewall Hooking
- Introduced standalone WinDivert monitoring client (`net_speed_monitor_wd.py`) with `multiprocessing.shared_memory` IPC ($65536$ byte segment) for zero-latency statusbar overlay updates.
- Integrated Windows Firewall manipulation (`netsh advfirewall firewall`) for dynamic application blocking/unblocking with persistent state tracking (`blocked.json`).
- Added interactive calendar heatmap (`DailyUsageDialog`) for historical telemetry extraction.

## v1.0.0 — Initial Cyberpunk PyQt6 Prototype
- Initialized core repository with `net_speed_monitor.py` utilizing `scapy` packet sniffing and `psutil` connection mapping.
- Implemented Cyberpunk theme styling (`CP_BG`, `CP_CYAN`, `CP_YELLOW`) and Custom Border Delegates (`CustomBorderDelegate`) to render peak highlight lines under maximum bandwidth consumption columns.
- Configured auto-bootstrapping dependency management (`ensure_dependencies`) supporting `uv` and `pip`.

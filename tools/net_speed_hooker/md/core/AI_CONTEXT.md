# AI Context & Developer Guidelines — NetSpeed Hooker

## Project Mission
To deliver precise, zero-blindspot network traffic observability and firewall control on Windows environments. The codebase balances high-frequency packet interception with responsive UI rendering.

## Architectural Boundaries & Principles
1. **Separation of Concerns**: Keep packet interception engines decoupled from presentation layers. Ensure headless or web-hosted backends (`glasswire_monitor.py`) function independently of UI clients.
2. **Deterministic State Management**: Settings are serialized to JSON (`settings.json`, `glasswire_settings.json`). Telemetry and enrichment writes are queued and coalesced by a dedicated SQLite writer; WAL, separate reader access, and periodic commits reduce contention.
3. **Robust IPC**: Inter-Process Communication between capture threads and GUI widgets utilizes thread-safe locking (`threading.Lock`) and memory-mapped files (`multiprocessing.shared_memory.SharedMemory`).

## Dependency Management Conventions
- GlassWire monitor dependencies are declared in `pyproject.toml` and pinned through `uv.lock`; install explicitly with `uv sync` or `pip install .` before running.
- Runtime code must report missing dependencies without installing packages automatically.
- Optional Rust capture code is a `cdylib` in `native_capture/`; Python capture/parser fallbacks remain available when its DLL is absent or fails to load.
- Supported Python runtime: `>=3.10`.

## UI & Visual Design System
- **Cyberpunk Palette**: `#050505` (Background), `#111111` (Panel), `#FCEE0A` (Yellow), `#00F0FF` (Cyan), `#FF003C` (Red), `#00ff21` (Green), `#ff934b` (Orange).
- **GlassWire Aesthetics**: Frosted glass panels (`backdrop-filter: blur(...)`), velvety spline waves, smooth scrubber navigation, and multi-state active navigation buttons.
- **Dynamic Adaptability**: All UI components must support theme switching (Dark Purple, Clean Light, Cyberpunk Dark) and dynamic system font injection.

## State Directory Layout
```
C:\@delta\output\net_speed_monitor\
├── settings.json          # Desktop client settings
├── glasswire_settings.json# Web dashboard configuration
├── traffic.db             # SQLite telemetry store
├── blocked.json           # Active firewall blocklists
└── icons/                 # Cached application executables icons
```

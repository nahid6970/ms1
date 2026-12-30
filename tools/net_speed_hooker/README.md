# NetSpeed Hooker / NetGuard

A high-performance network monitoring, traffic analysis, and firewall hooking suite for Windows, combining packet capture engines with rich graphical user interfaces.

## Overview

`net_speed_hooker` provides real-time visibility into per-application network utilization, protocol classification, and connection filtering. It addresses the observability gap in standard OS tools by correlating raw socket activity with specific OS process IDs (PIDs) and executable binaries.

## Key Components

| Component | Technology Stack | Primary Purpose |
| :--- | :--- | :--- |
| **`net_speed_monitor.py`** | PyQt6, Scapy, psutil | Cyberpunk-themed desktop monitor displaying real-time per-process DL/UL speeds and total traffic with custom peak highlight borders. |
| **`glasswire_monitor.py`** | Flask, WinDivert, optional Rust capture DLL, SQLite | GlassWire-inspired daemon and web server providing multi-page UI, historical SQLite telemetry, GeoIP enrichment, and firewall control. Uses native Rust capture/parser when available and falls back to Python/pydivert. |
| **`net_speed_monitor_wd.py`** | PyQt6, WinDivert, SharedMemory | Standalone WinDivert desktop client featuring Shared Memory IPC for statusbar popups and calendar-based daily usage tracking. |
| **Frontend UI** | HTML5, CSS3 (Custom Themes), Vanilla JS | Canvas spline graphing, scrubber navigation, frosted glass components, and hardware resource monitoring dashboard. |

## Requirements & Dependencies

- **OS**: Windows (requires Administrator privileges for WinDivert packet interception and firewall manipulation).
- **Python**: `>=3.10`
- **Package Manager**: `uv` (recommended) or `pip`

### Core Python Dependencies
- `psutil`: System and process resource monitoring.
- `PyQt6`: Native GUI framework for desktop clients.
- `scapy`: Packet sniffing and manipulation framework.
- `pydivert`: Python binding for WinDivert (Windows Packet Divert).
- `flask`: Lightweight WSGI web framework for the monitoring dashboard.
- `aiohttp`, `aiodns`: Asynchronous GeoIP and reverse-DNS enrichment support.

The GlassWire monitor's Python dependencies are declared in `pyproject.toml` and locked in `uv.lock`. The optional native capture library is in `native_capture/` and requires Rust/Cargo to build.

## Quick Start Guide

Install the GlassWire monitor dependencies explicitly with `uv sync` (or `pip install .`) from this project directory before launching it. The application does not install packages at startup. The native Rust DLL is optional; without it, capture uses the available Python/pydivert path.

### 1. Launch WinDivert + Flask Web Monitor
```bash
uv run netguard
```
The dashboard defaults to `http://127.0.0.1:5178`; use `--host`, `--port`, or `--no-browser` to change launch behavior. `python glasswire_monitor.py` is also supported.

### 2. Launch Cyberpunk PyQt6 Monitor (Scapy)
```bash
python net_speed_monitor.py
```

### 3. Launch WinDivert PyQt6 Monitor (Shared Memory)
```bash
python net_speed_monitor_wd.py
```

## Architecture Summary

The system is split between real-time packet interception engines (`Scapy` / `WinDivert`, optionally driven by a Rust `cdylib`) and presentation layers (`PyQt6` / Flask web UI). The Rust path parses compact packet records into a preallocated SPSC ring buffer and transfers them to Python in batches; pydivert with the Rust parser or the pure-Python path are fallbacks. Connection/flow tables and `psutil` metadata support process attribution. The Flask monitor queues SQLite writes to a dedicated writer, using WAL and separate reader access for historical queries.

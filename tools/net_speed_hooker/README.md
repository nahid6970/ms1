# NetSpeed Hooker / NetGuard

A high-performance network monitoring, traffic analysis, and firewall hooking suite for Windows, combining packet capture engines with rich graphical user interfaces.

## Overview

`net_speed_hooker` provides real-time visibility into per-application network utilization, protocol classification, and connection filtering. It addresses the observability gap in standard OS tools by correlating raw socket activity with specific OS process IDs (PIDs) and executable binaries.

## Key Components

| Component | Technology Stack | Primary Purpose |
| :--- | :--- | :--- |
| **`net_speed_monitor.py`** | PyQt6, Scapy, psutil | Cyberpunk-themed desktop monitor displaying real-time per-process DL/UL speeds and total traffic with custom peak highlight borders. |
| **`glasswire_monitor.py`** | Flask, WinDivert, SQLite | GlassWire-inspired daemon and web server providing multi-page UI, historical SQLite telemetry, geoIP enrichment, and firewall control. |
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

## Quick Start Guide

Ensure `uv` is installed, then launch any monitor script directly. Dependency resolution is automated at startup.

### 1. Launch WinDivert + Flask Web Monitor
```bash
python glasswire_monitor.py
```
*Access the dashboard at `http://127.0.0.1:5000` in any modern web browser.*

### 2. Launch Cyberpunk PyQt6 Monitor (Scapy)
```bash
python net_speed_monitor.py
```

### 3. Launch WinDivert PyQt6 Monitor (Shared Memory)
```bash
python net_speed_monitor_wd.py
```

## Architecture Summary

The system is split between real-time packet interception engines (`Scapy` / `WinDivert`) and presentation layers (`PyQt6` / `Flask Web UI`). Socket descriptors and connection tables are polled asynchronously via `psutil` and mapped against incoming packet headers ($IP$, $TCP$, $UDP$) to attribute bandwidth consumption accurately. Long-term metrics are spooled to indexed SQLite databases for chronological querying and daily usage aggregation.

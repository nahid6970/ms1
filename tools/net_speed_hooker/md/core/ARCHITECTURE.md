# System Architecture & Pipeline Dataflow — NetSpeed Hooker

## High-Level Pipeline Architecture

The telemetry pipeline consists of four decoupled stages: Interception, Resolution, Aggregation, and Presentation.

```
[Raw Network Packets]
         │
         ▼
[WinDivert / Scapy Capture Thread] ──(psutil connection map)──► [PID Resolution]
         │                                                            │
         ▼                                                            ▼
[Traffic Engine / MonitorStats] ──(Shared Memory / Rest API)──► [Presentation Layer]
         │
         ▼
[Async SQLite Batch Flush (traffic.db)]
```

## Packet Interception Engines

### 1. WinDivert Engine (`pydivert` / `glasswire_monitor.py` / `net_speed_monitor_wd.py`)
- **Mechanism**: Operates at the Windows Network Layer via the WinDivert driver. Intercepts live packets before OS routing.
- **Advantages**: Zero perceptible CPU overhead during saturation; ability to modify or drop (block) packets in real-time.
- **Thread Model**: Dedicated `NetworkThread` running `_flow_loop()` to pull packets and dispatch to the `TrafficEngine`.

### 2. Scapy Engine (`scapy` / `net_speed_monitor.py`)
- **Mechanism**: Libpcap-based passive sniffing (`scapy.sniff`).
- **Use Case**: Lightweight diagnostic monitoring where driver installation is restricted or rapid prototyping is required.

## Telemetry Resolution & PID Mapping
Mapping raw packets ($IP$, ports) to Windows PIDs uses a multi-layered lookup strategy:
1. **Connection Map Synchronization**: Background polling of `psutil.net_connections(kind='inet')` caches local endpoints and their corresponding PIDs.
2. **Packet Extraction**: Extract source/destination IPs, ports, and protocols using `_extract_ip_and_ports`.
3. **Lookup**: Match packet endpoint tuples against the active connection map.
4. **Fallback Handling**: Unmatched or system-level transit is attributed to `[SYSTEM/OTHER/VPN]` with PID $0$.

## Persistent Storage & SQLite Schema (`traffic.db`)

To handle high-frequency writes without locking the UI, telemetry is accumulated in memory buckets and flushed to SQLite asynchronously.

### Core Schema Definition
```sql
CREATE TABLE IF NOT EXISTS hourly_traffic (
    timestamp INTEGER,
    name TEXT,
    exe TEXT,
    dl_bytes INTEGER,
    ul_bytes INTEGER,
    PRIMARY KEY (timestamp, name, exe)
);

CREATE TABLE IF NOT EXISTS seen_apps (
    name TEXT PRIMARY KEY,
    exe TEXT
);

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp REAL,
    type TEXT,
    severity TEXT,
    app TEXT,
    detail TEXT.0
);
```

## Enrichment Worker (`EnrichmentWorker`)

Runs asynchronously to enrich raw traffic data without blocking the network loop:
- **GeoIP Lookup**: Batches IP addresses and queries `ip-api.com` JSON endpoints. Results are cached in memory and persisted to avoid redundant external calls.
- **Reverse DNS**: Performs asynchronous hostname resolution on remote IPs.

## Shared Memory IPC (`net_speed_monitor_wd.py`)
Utilizes `multiprocessing.shared_memory.SharedMemory` (`SHM_NAME = "mypygui_netspeed"`, size $65536$ bytes). The background capture engine serializes live process snapshots to JSON and writes directly to the shared memory segment. GUI statusbar popups read this segment directly, providing zero-latency overlay updates.

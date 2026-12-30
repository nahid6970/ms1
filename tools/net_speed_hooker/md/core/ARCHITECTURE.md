# System Architecture & Pipeline Dataflow — NetSpeed Hooker

## High-Level Pipeline Architecture

The telemetry pipeline consists of four decoupled stages: Interception, Resolution, Aggregation, and Presentation.

```
[Raw Network Packets]
         │
         ▼
[Rust WinDivert / pydivert / Scapy] ──(flow + psutil connection maps)──► [PID Resolution]
         │                                                            │
         ▼                                                            ▼
[Rust SPSC ring → batched Python drain / TrafficEngine] ──(Shared Memory / REST API)──► [Presentation Layer]
         │
         ▼
[Queued SQLite writer (WAL, traffic.db)]
```

## Packet Interception Engines

### 1. WinDivert Engine (`native_capture` / `pydivert` / monitor clients)
- **Mechanism**: Operates at the Windows Network Layer via the WinDivert driver. Intercepts live packets before OS routing.
- **Native path**: Optional Rust `cdylib` loads WinDivert dynamically, runs native NETWORK capture and optional FLOW capture threads, parses packets, and pushes fixed-size records into a preallocated lock-free SPSC ring (capacity 65,536). Python drains up to 1,024 records per call.
- **Fallbacks**: If the native DLL or native WinDivert startup is unavailable, `pydivert` captures packets and can use the Rust parser/ring; without the Rust DLL, Python parses packets directly. FLOW-layer PID mapping falls back to `psutil` connection polling.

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

To handle high-frequency writes without stalling UI reads, operations enter a thread-safe queue and a dedicated writer coalesces batches in transactions about once per second. WAL, `synchronous=NORMAL`, a 32 MB page cache, 256 MB mmap setting, and a dedicated read connection support concurrent dashboard queries. History points are pruned beyond 8 days and hourly history beyond 400 days; events are capped at 500.

### Core Schema Definition
```sql
CREATE TABLE traffic (name TEXT PRIMARY KEY, dl_total INTEGER, ul_total INTEGER);
CREATE TABLE daily_traffic (date TEXT, name TEXT, dl INTEGER, ul INTEGER, PRIMARY KEY(date, name));
CREATE TABLE history_points (ts INTEGER PRIMARY KEY, wan_dl INTEGER, wan_ul INTEGER, lan_dl INTEGER, lan_ul INTEGER);
CREATE TABLE hourly_history (ts INTEGER PRIMARY KEY, wan_dl INTEGER, wan_ul INTEGER, lan_dl INTEGER, lan_ul INTEGER);
CREATE TABLE events (id INTEGER PRIMARY KEY, ts INTEGER, etype TEXT, severity TEXT, app TEXT, detail TEXT, is_read INTEGER);
CREATE TABLE seen_apps (name TEXT PRIMARY KEY, first_seen INTEGER, exe TEXT);
CREATE TABLE geo_cache (ip TEXT PRIMARY KEY, country TEXT, code TEXT, isp TEXT, updated INTEGER);
CREATE TABLE dns_cache (ip TEXT PRIMARY KEY, hostname TEXT, updated INTEGER);
```

## Enrichment Worker (`EnrichmentWorker`)

Runs asynchronously to enrich raw traffic data without blocking the network loop:
- **GeoIP Lookup**: Batches up to 80 IP addresses for `ip-api.com`. Results use bounded 4,096-entry in-memory LRU caches and SQLite persistence.
- **Reverse DNS**: Performs asynchronous hostname resolution on remote IPs, with the same bounded cache and persistence strategy.

## Shared Memory IPC (`net_speed_monitor_wd.py`)
Utilizes `multiprocessing.shared_memory.SharedMemory` (`SHM_NAME = "mypygui_netspeed"`, size $65536$ bytes). The background capture engine serializes live process snapshots to JSON and writes directly to the shared memory segment. GUI statusbar popups read this segment directly, providing zero-latency overlay updates.

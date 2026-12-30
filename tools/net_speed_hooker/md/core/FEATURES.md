# Feature Specifications — NetSpeed Hooker

## 1. Zero-Blindspot Packet Interception & Analysis
- **Protocol Classification**: Deep packet inspection identifies specialized protocols and traffic profiles:
  - Web & Infrastructure: $HTTP$, $HTTPS / TLS$, $DNS$, $DHCP$, $NTP$.
  - Gaming & Voice: $Steam Gaming$ ($27015-27050$), $Discord / Voice$ ($50000-50100$).
  - Tunneling & VPN: $WireGuard VPN$ ($51820$), $OpenVPN$, $IPsec$.
  - File Sharing: $BitTorrent$ ($6881$).
- **Network Scope Filtering**: Granular separation and filtering of WAN vs. LAN traffic.

## 2. Per-Process Bandwidth Attribution
- Aggregation of socket activity mapped directly to OS process metadata (Executables, PIDs).
- Attribution of orphaned traffic, VPN tunnels, and system services to a unified `[SYSTEM/OTHER/VPN]` bucket.
- Execution icon extraction (`_extract_exe_icon_png`) converted to PNG caching for visual identification.
- Optional native Rust WinDivert capture parses IPv4/IPv6 packets on capture threads and transfers compact records over a lock-free SPSC ring in batches. Runtime falls back to pydivert with Rust parsing, then Python parsing if the DLL is unavailable.
- Exposes capture engine and ring-drop status through the state API for dashboard visibility.

## 3. Integrated Firewall Control (`WinDivert` + `netsh`)
- Dynamic blocking and unblocking of application executables.
- Automated generation and execution of Windows Filtering Platform / `netsh advfirewall firewall` rules.
- Persistent blocklist management via `blocked.json`.

## 4. Telemetry Enrichment & Intelligence
- **GeoIP Mapping**: Automated batch resolution of remote IP addresses to geographic locations and country flags.
- **Reverse DNS**: Background translation of remote IP addresses to fully qualified domain names.
- **Smart Caching**: Bounded 4,096-entry in-memory LRU caches and SQLite persistence for lookup results; cache clearing is exposed in the dashboard.

## 5. Hardware Resource & System Monitoring
Concurrent tracking of system telemetry alongside network metrics:
- **CPU**: Total utilization percentage and real-time sparkline history.
- **Memory**: Committed memory usage and allocation metrics.
- **Disk I/O**: Read and write throughput monitoring (`_safe_disk_io`).
- **Network Adapters**: Interface status, IP bindings, link speeds, and individual adapter throughput.

## 6. Long-Term Historical Querying & Calendar Navigation
- Chronological drill-down capabilities ranging from 1-minute live views to annual summaries.
- Interactive calendar heatmaps (`DailyUsageDialog`) highlighting active usage dates.
- Exportable telemetry checkpoints and database reset capabilities.
- Queued and coalesced database writes with a dedicated writer, separate reader connection, WAL mode, and bounded history/event retention.

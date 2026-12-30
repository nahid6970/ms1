"""GlassWire-inspired Network Speed Monitor — WinDivert + Flask + HTML5 Canvas UI.

Features:
  - Dual-stack IPv4 + IPv6 packet capture via WinDivert (Layer.NETWORK + Layer.FLOW PID tracking)
  - Smooth layered spline graph (monotone cubic, zero overshoot) + interactive timeline scrubber
  - GlassWire-style Dark Purple & Clean Light themes + Cyberpunk Dark theme
  - 4-column Traffic Breakdown: Apps, Hosts (async rDNS), Traffic Type (protocol/port), Countries (GeoIP)
  - Arc gauge (DL/UL ratio), WAN/LAN split bars, click-to-filter across any dimension
  - Protect tab: Windows Firewall blocking (direct netsh), First-Seen App & Spike Alerts
  - Live Connections scanner, Daily Calendar history, System/NIC Resources tab
  - Compatible with existing traffic.db, blocked.json, and SharedMemory ("mypygui_netspeed")
  - Opens in frameless desktop app mode via Edge/Chrome --app=... when available
"""
# /// script
# requires-python = ">=3.10"
# dependencies = ["psutil", "pydivert", "flask"]
# ///

import argparse
import collections
import functools
import importlib.util
import ipaddress
import json
import logging
import os
import shutil
import signal
import socket
import sqlite3
import struct
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from datetime import datetime
from multiprocessing.shared_memory import SharedMemory

DEPENDENCIES = (
    ("psutil", "psutil"),
    ("pydivert", "pydivert"),
    ("flask", "flask"),
)


def ensure_dependencies():
    missing = [
        package
        for module, package in DEPENDENCIES
        if importlib.util.find_spec(module) is None
    ]
    if not missing:
        return
    uv = shutil.which("uv")
    if uv:
        command = [uv, "pip", "install", "--python", sys.executable, *missing]
    else:
        command = [sys.executable, "-m", "pip", "install", *missing]
    try:
        subprocess.check_call(command)
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(
            f"Could not install dependencies {', '.join(missing)} "
            f"for interpreter {sys.executable}."
        ) from exc


ensure_dependencies()

import psutil
import pydivert
from flask import Flask, Response, jsonify, request

# Suppress noisy per-second Werkzeug request logs
logging.getLogger("werkzeug").setLevel(logging.ERROR)

SYSTEM_PROC_NAME = "[SYSTEM/OTHER/VPN]"
SETTINGS_DIR = r"C:\@delta\output\net_speed_monitor"
SETTINGS_FILE = os.path.join(SETTINGS_DIR, "settings.json")
GW_SETTINGS_FILE = os.path.join(SETTINGS_DIR, "glasswire_settings.json")
DB_FILE = os.path.join(SETTINGS_DIR, "traffic.db")
BLOCKED_FILE = os.path.join(SETTINGS_DIR, "blocked.json")

# Shared memory IPC — live per-process speed snapshot for statusbar popup
SHM_NAME = "mypygui_netspeed"
SHM_SIZE = 65536

DB_FLUSH_INTERVAL = 5.0
MAX_ITEMS_PER_BUCKET = 64  # Caps memory per second slice for hosts

# ── Network Classification ───────────────────────────────────────────────────
_LAN_NETWORKS_V4 = (
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("169.254.0.0/16"),
    ipaddress.ip_network("100.64.0.0/10"),
    ipaddress.ip_network("224.0.0.0/4"),
    ipaddress.ip_network("255.255.255.255/32"),
)
_LAN_NETWORKS_V6 = (
    ipaddress.ip_network("fc00::/7"),
    ipaddress.ip_network("fe80::/10"),
    ipaddress.ip_network("ff00::/8"),
)

_PORT_PROTO_MAP = {
    (6, 80): "HTTP",
    (6, 8080): "HTTP",
    (6, 443): "HTTPS / TLS",
    (17, 443): "QUIC / HTTP3",
    (6, 8443): "HTTPS / TLS",
    (17, 53): "DNS",
    (6, 53): "DNS",
    (6, 853): "DNS over TLS",
    (17, 5353): "mDNS",
    (17, 5355): "LLMNR",
    (17, 1900): "Microsoft SSDP",
    (17, 137): "NetBIOS Name Service",
    (17, 138): "NetBIOS Datagram",
    (6, 139): "NetBIOS Session",
    (6, 445): "SMB / File Share",
    (17, 67): "DHCP",
    (17, 68): "DHCP",
    (17, 546): "DHCPv6",
    (17, 547): "DHCPv6",
    (17, 123): "NTP Time Sync",
    (6, 22): "SSH",
    (6, 21): "FTP",
    (6, 20): "FTP Data",
    (6, 25): "SMTP",
    (6, 465): "SMTPS",
    (6, 587): "SMTP",
    (6, 110): "POP3",
    (6, 995): "POP3S",
    (6, 143): "IMAP",
    (6, 993): "IMAPS",
    (6, 3389): "Remote Desktop (RDP)",
    (17, 3389): "Remote Desktop (RDP)",
    (17, 3478): "STUN / WebRTC",
    (17, 3479): "STUN / WebRTC",
    (17, 19302): "Google STUN / Voice",
    (17, 51820): "WireGuard VPN",
    (17, 1194): "OpenVPN",
    (6, 1194): "OpenVPN",
    (17, 500): "IPsec IKE",
    (17, 4500): "IPsec NAT-T",
    (6, 5222): "XMPP / Chat",
    (6, 5228): "Google Push (GCM)",
    (6, 6667): "IRC",
    (6, 6881): "BitTorrent",
    (17, 6881): "BitTorrent DHT",
    (6, 3306): "MySQL",
    (6, 5432): "PostgreSQL",
    (6, 6379): "Redis",
    (6, 27017): "MongoDB",
    (6, 1883): "MQTT",
    (6, 8883): "MQTTS",
    (17, 50000): "Voice / RTC",
    (17, 50001): "Voice / RTC",
}


def classify_traffic(proto, sport, dport):
    if proto == 1:
        return "ICMP (Ping)"
    if proto == 58:
        return "ICMPv6"
    if proto == 47:
        return "GRE Tunnel"
    if proto == 50:
        return "IPsec ESP"
    for p in (dport, sport):
        label = _PORT_PROTO_MAP.get((proto, p))
        if label:
            return label
    if proto == 6:
        if 27015 <= dport <= 27050 or 27015 <= sport <= 27050:
            return "Steam Gaming"
        if 6881 <= dport <= 6889 or 6881 <= sport <= 6889:
            return "BitTorrent"
        return "TCP Other"
    if proto == 17:
        if 27000 <= dport <= 27050 or 27000 <= sport <= 27050:
            return "Steam Gaming"
        if 50000 <= dport <= 50100 or 50000 <= sport <= 50100:
            return "Discord / Voice"
        if 6881 <= dport <= 6889 or 6881 <= sport <= 6889:
            return "BitTorrent"
        return "UDP Other"
    return "Other"


def _normalize_ip(ip_str):
    if not ip_str:
        return None
    if ip_str.startswith("::ffff:") or ip_str.startswith("::FFFF:"):
        try:
            addr = ipaddress.ip_address(ip_str)
            if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped:
                return str(addr.ipv4_mapped)
        except ValueError:
            pass
    return ip_str


@functools.lru_cache(maxsize=8192)
def is_private_ip(ip_str):
    if not ip_str:
        return False
    try:
        addr = ipaddress.ip_address(ip_str)
        if isinstance(addr, ipaddress.IPv6Address):
            if addr.ipv4_mapped is not None:
                addr = addr.ipv4_mapped
            else:
                return any(addr in net for net in _LAN_NETWORKS_V6)
        return any(addr in net for net in _LAN_NETWORKS_V4)
    except ValueError:
        return False


def _is_loopback_ip(ip_str):
    return bool(ip_str) and (ip_str.startswith("127.") or ip_str == "::1")


def _is_unspecified_ip(ip_str):
    return not ip_str or ip_str in ("0.0.0.0", "::")


def _parse_flow_addr(raw_addr):
    if raw_addr is None:
        return None
    if isinstance(raw_addr, str):
        return _normalize_ip(raw_addr)
    if isinstance(raw_addr, (bytes, bytearray)) and len(raw_addr) in (4, 16):
        try:
            return _normalize_ip(str(ipaddress.ip_address(bytes(raw_addr))))
        except ValueError:
            return None
    try:
        seq = list(raw_addr)
    except TypeError:
        return None
    if len(seq) == 4 and all(isinstance(x, int) for x in seq):
        if seq[1] == 0 and seq[2] == 0 and seq[3] == 0:
            try:
                return _normalize_ip(str(ipaddress.IPv4Address(seq[0] & 0xFFFFFFFF)))
            except ValueError:
                return None
        try:
            raw_v6 = struct.pack(
                "!IIII",
                seq[3] & 0xFFFFFFFF,
                seq[2] & 0xFFFFFFFF,
                seq[1] & 0xFFFFFFFF,
                seq[0] & 0xFFFFFFFF,
            )
            return _normalize_ip(str(ipaddress.IPv6Address(raw_v6)))
        except ValueError:
            return None
    return None


def load_blocked_json():
    try:
        if os.path.exists(BLOCKED_FILE):
            with open(BLOCKED_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        pass
    return {}


def save_blocked_json(name_exe_map):
    os.makedirs(SETTINGS_DIR, exist_ok=True)
    with open(BLOCKED_FILE, "w", encoding="utf-8") as f:
        json.dump(name_exe_map, f, indent=2)


def load_gw_settings():
    defaults = {
        "theme": "dark",            # "dark" (GlassWire Purple) | "light" | "cyber"
        "unit": "MB/s",             # "MB/s" | "Mbps"
        "geo_enabled": True,
        "dns_enabled": True,
        "alert_new_app": True,
        "alert_spike_mbs": 25.0,    # 0 to disable
        "default_window": 300,      # 5 minutes
    }
    try:
        if os.path.exists(GW_SETTINGS_FILE):
            with open(GW_SETTINGS_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
                if isinstance(saved, dict):
                    defaults.update({k: saved[k] for k in defaults if k in saved})
        elif os.path.exists(SETTINGS_FILE):
            # Import speed unit from legacy PyQt settings if available
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                old = json.load(f)
                if isinstance(old, dict) and old.get("unit") in ("MB/s", "Mbps"):
                    defaults["unit"] = old["unit"]
    except (OSError, json.JSONDecodeError):
        pass
    return defaults


def save_gw_settings(settings):
    os.makedirs(SETTINGS_DIR, exist_ok=True)
    with open(GW_SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2)


# ── SQLite Storage (Backward-compatible with net_speed_monitor_wd.py) ────────
class TrafficDB:
    def __init__(self):
        os.makedirs(SETTINGS_DIR, exist_ok=True)
        self.lock = threading.Lock()
        self.conn = sqlite3.connect(DB_FILE, check_same_thread=False)
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA synchronous=NORMAL")
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS traffic "
            "(name TEXT PRIMARY KEY, dl_total INTEGER DEFAULT 0, ul_total INTEGER DEFAULT 0)"
        )
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS daily_traffic "
            "(date TEXT, name TEXT, dl INTEGER DEFAULT 0, ul INTEGER DEFAULT 0, PRIMARY KEY(date, name))"
        )
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS history_points "
            "(ts INTEGER PRIMARY KEY, wan_dl INTEGER DEFAULT 0, wan_ul INTEGER DEFAULT 0, "
            "lan_dl INTEGER DEFAULT 0, lan_ul INTEGER DEFAULT 0)"
        )
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS events "
            "(id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER, etype TEXT, severity TEXT, "
            "app TEXT, detail TEXT, is_read INTEGER DEFAULT 0)"
        )
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS seen_apps "
            "(name TEXT PRIMARY KEY, first_seen INTEGER, exe TEXT)"
        )
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS geo_cache "
            "(ip TEXT PRIMARY KEY, country TEXT, code TEXT, isp TEXT, updated INTEGER)"
        )
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS dns_cache "
            "(ip TEXT PRIMARY KEY, hostname TEXT, updated INTEGER)"
        )
        self.conn.commit()
        self._seed_seen_apps()

    def _seed_seen_apps(self):
        """Seed seen_apps from existing traffic table so first launch doesn't spam alerts."""
        with self.lock:
            now_ts = int(time.time())
            existing = self.conn.execute("SELECT COUNT(*) FROM seen_apps").fetchone()[0]
            if existing == 0:
                rows = self.conn.execute("SELECT name FROM traffic").fetchall()
                if rows:
                    self.conn.executemany(
                        "INSERT OR IGNORE INTO seen_apps(name, first_seen, exe) VALUES(?,?,?)",
                        [(r[0], now_ts, "") for r in rows],
                    )
                    self.conn.commit()

    def load_traffic(self):
        with self.lock:
            rows = self.conn.execute("SELECT name, dl_total, ul_total FROM traffic").fetchall()
        return {r[0]: (r[1], r[2]) for r in rows}

    def load_seen_apps(self):
        with self.lock:
            rows = self.conn.execute("SELECT name FROM seen_apps").fetchall()
        return {r[0] for r in rows}

    def load_history_points(self, since_ts):
        with self.lock:
            rows = self.conn.execute(
                "SELECT ts, wan_dl, wan_ul, lan_dl, lan_ul FROM history_points "
                "WHERE ts >= ? ORDER BY ts ASC",
                (int(since_ts),),
            ).fetchall()
        return rows

    def load_geo_cache(self):
        with self.lock:
            rows = self.conn.execute("SELECT ip, country, code, isp FROM geo_cache").fetchall()
        return {r[0]: {"country": r[1], "code": r[2], "isp": r[3]} for r in rows}

    def load_dns_cache(self):
        with self.lock:
            rows = self.conn.execute("SELECT ip, hostname FROM dns_cache").fetchall()
        return {r[0]: r[1] for r in rows}

    def save_geo_batch(self, items):
        if not items:
            return
        now_ts = int(time.time())
        with self.lock:
            self.conn.executemany(
                "INSERT INTO geo_cache(ip, country, code, isp, updated) VALUES(?,?,?,?,?) "
                "ON CONFLICT(ip) DO UPDATE SET country=excluded.country, code=excluded.code, "
                "isp=excluded.isp, updated=excluded.updated",
                [(ip, info["country"], info["code"], info["isp"], now_ts) for ip, info in items],
            )
            self.conn.commit()

    def save_dns_batch(self, items):
        if not items:
            return
        now_ts = int(time.time())
        with self.lock:
            self.conn.executemany(
                "INSERT INTO dns_cache(ip, hostname, updated) VALUES(?,?,?) "
                "ON CONFLICT(ip) DO UPDATE SET hostname=excluded.hostname, updated=excluded.updated",
                [(ip, host, now_ts) for ip, host in items],
            )
            self.conn.commit()

    def clear_lookup_caches(self):
        with self.lock:
            self.conn.execute("DELETE FROM geo_cache")
            self.conn.execute("DELETE FROM dns_cache")
            self.conn.commit()

    def add_seen_app(self, name, exe=""):
        with self.lock:
            self.conn.execute(
                "INSERT OR IGNORE INTO seen_apps(name, first_seen, exe) VALUES(?,?,?)",
                (name, int(time.time()), exe or ""),
            )
            self.conn.commit()

    def add_event(self, etype, severity, app, detail):
        now_ts = int(time.time())
        with self.lock:
            cur = self.conn.execute(
                "INSERT INTO events(ts, etype, severity, app, detail, is_read) VALUES(?,?,?,?,?,0)",
                (now_ts, etype, severity, app, detail),
            )
            # Keep last 500 events
            self.conn.execute(
                "DELETE FROM events WHERE id NOT IN (SELECT id FROM events ORDER BY id DESC LIMIT 500)"
            )
            self.conn.commit()
            return cur.lastrowid

    def get_events(self, limit=150):
        with self.lock:
            rows = self.conn.execute(
                "SELECT id, ts, etype, severity, app, detail, is_read "
                "FROM events ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            unread = self.conn.execute(
                "SELECT COUNT(*) FROM events WHERE is_read = 0"
            ).fetchone()[0]
        return [
            {
                "id": r[0],
                "ts": r[1],
                "type": r[2],
                "severity": r[3],
                "app": r[4],
                "detail": r[5],
                "is_read": bool(r[6]),
            }
            for r in rows
        ], unread

    def get_unread_count(self):
        with self.lock:
            return self.conn.execute("SELECT COUNT(*) FROM events WHERE is_read = 0").fetchone()[0]

    def mark_events_read(self):
        with self.lock:
            self.conn.execute("UPDATE events SET is_read = 1 WHERE is_read = 0")
            self.conn.commit()

    def clear_events(self):
        with self.lock:
            self.conn.execute("DELETE FROM events")
            self.conn.commit()

    def flush(self, totals_map, daily_map, history_rows):
        if not totals_map and not daily_map and not history_rows:
            return
        with self.lock:
            if totals_map:
                self.conn.executemany(
                    "INSERT INTO traffic(name, dl_total, ul_total) VALUES(?,?,?) "
                    "ON CONFLICT(name) DO UPDATE SET dl_total=excluded.dl_total, ul_total=excluded.ul_total",
                    [(n, dl, ul) for n, (dl, ul) in totals_map.items()],
                )
            if daily_map:
                self.conn.executemany(
                    "INSERT INTO daily_traffic(date, name, dl, ul) VALUES(?,?,?,?) "
                    "ON CONFLICT(date, name) DO UPDATE SET dl=dl+excluded.dl, ul=ul+excluded.ul",
                    [(d, n, dl, ul) for (d, n), (dl, ul) in daily_map.items() if dl > 0 or ul > 0],
                )
            if history_rows:
                self.conn.executemany(
                    "INSERT INTO history_points(ts, wan_dl, wan_ul, lan_dl, lan_ul) VALUES(?,?,?,?,?) "
                    "ON CONFLICT(ts) DO UPDATE SET wan_dl=wan_dl+excluded.wan_dl, "
                    "wan_ul=wan_ul+excluded.wan_ul, lan_dl=lan_dl+excluded.lan_dl, lan_ul=lan_ul+excluded.lan_ul",
                    history_rows,
                )
                # Keep 8 days of 10-second rollups
                cutoff = int(time.time()) - 8 * 86400
                self.conn.execute("DELETE FROM history_points WHERE ts < ?", (cutoff,))
            self.conn.commit()

    def get_daily_usage(self, date_str):
        with self.lock:
            rows = self.conn.execute(
                "SELECT name, dl, ul FROM daily_traffic WHERE date = ? ORDER BY (dl + ul) DESC",
                (date_str,),
            ).fetchall()
        return [{"name": r[0], "dl": r[1], "ul": r[2]} for r in rows]

    def get_available_dates(self):
        with self.lock:
            rows = self.conn.execute(
                "SELECT date, SUM(dl), SUM(ul) FROM daily_traffic GROUP BY date ORDER BY date DESC"
            ).fetchall()
        return [{"date": r[0], "dl": r[1] or 0, "ul": r[2] or 0} for r in rows]

    def reset_totals(self):
        with self.lock:
            self.conn.execute("DELETE FROM traffic")
            self.conn.execute("DELETE FROM history_points")
            self.conn.commit()

    def close(self):
        with self.lock:
            try:
                self.conn.close()
            except sqlite3.Error:
                pass


# ── Background Async Reverse-DNS & GeoIP Enrichment ──────────────────────────
class EnrichmentWorker:
    def __init__(self, db, settings_getter):
        self.db = db
        self.get_settings = settings_getter
        self.running = True
        self.lock = threading.Lock()
        self.geo_cache = db.load_geo_cache()
        self.dns_cache = db.load_dns_cache()
        self._geo_queue = collections.deque()
        self._geo_queued = set()
        self._dns_queue = collections.deque()
        self._dns_queued = set()
        self._pending_geo_db = []
        self._pending_dns_db = []
        self._geo_thread = threading.Thread(target=self._geo_loop, daemon=True)
        self._dns_thread = threading.Thread(target=self._dns_loop, daemon=True)
        self._geo_thread.start()
        self._dns_thread.start()

    def stop(self):
        self.running = False
        self._flush_caches()

    def clear(self):
        with self.lock:
            self.geo_cache.clear()
            self.dns_cache.clear()
            self._geo_queue.clear()
            self._geo_queued.clear()
            self._dns_queue.clear()
            self._dns_queued.clear()
            self._pending_geo_db.clear()
            self._pending_dns_db.clear()
        self.db.clear_lookup_caches()

    def lookup_geo(self, ip):
        if not ip:
            return {"country": "Unknown", "code": "UNK", "isp": ""}
        if is_private_ip(ip):
            return {"country": "Local Network", "code": "LAN", "isp": "Private / Local"}
        with self.lock:
            cached = self.geo_cache.get(ip)
            if cached:
                return cached
            if self.get_settings().get("geo_enabled", True) and ip not in self._geo_queued and len(self._geo_queue) < 400:
                self._geo_queued.add(ip)
                self._geo_queue.append(ip)
        return {"country": "Resolving...", "code": "UNK", "isp": ""}

    def lookup_host(self, ip):
        if not ip:
            return "Unknown"
        with self.lock:
            cached = self.dns_cache.get(ip)
            if cached is not None:
                return cached or ip
            if self.get_settings().get("dns_enabled", True) and ip not in self._dns_queued and len(self._dns_queue) < 300:
                self._dns_queued.add(ip)
                self._dns_queue.append(ip)
        return ip

    def _flush_caches(self):
        with self.lock:
            g = self._pending_geo_db
            d = self._pending_dns_db
            self._pending_geo_db = []
            self._pending_dns_db = []
        if g:
            self.db.save_geo_batch(g)
        if d:
            self.db.save_dns_batch(d)

    def _geo_loop(self):
        last_flush = time.monotonic()
        while self.running:
            batch = []
            with self.lock:
                while self._geo_queue and len(batch) < 80:
                    batch.append(self._geo_queue.popleft())
            if batch and self.get_settings().get("geo_enabled", True):
                try:
                    payload = json.dumps(
                        [{"query": ip, "fields": "status,query,country,countryCode,isp"} for ip in batch]
                    ).encode("utf-8")
                    req = urllib.request.Request(
                        "http://ip-api.com/batch",
                        data=payload,
                        headers={"Content-Type": "application/json", "User-Agent": "NetGuard/1.0"},
                        method="POST",
                    )
                    with urllib.request.urlopen(req, timeout=6) as resp:
                        results = json.loads(resp.read().decode("utf-8"))
                    if isinstance(results, list):
                        with self.lock:
                            for r in results:
                                q = r.get("query")
                                if not q:
                                    continue
                                self._geo_queued.discard(q)
                                if r.get("status") == "success":
                                    info = {
                                        "country": r.get("country") or "Unknown",
                                        "code": (r.get("countryCode") or "UNK").upper(),
                                        "isp": r.get("isp") or "",
                                    }
                                else:
                                    info = {"country": "Unknown", "code": "UNK", "isp": ""}
                                self.geo_cache[q] = info
                                self._pending_geo_db.append((q, info))
                except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
                    # Back off without dropping forever; mark as temporarily unknown
                    with self.lock:
                        for ip in batch:
                            self._geo_queued.discard(ip)
                    time.sleep(8)
            if time.monotonic() - last_flush >= 10.0:
                self._flush_caches()
                last_flush = time.monotonic()
            time.sleep(4.5 if batch else 1.5)

    def _dns_loop(self):
        old_timeout = socket.getdefaulttimeout()
        last_flush = time.monotonic()
        while self.running:
            ip = None
            with self.lock:
                if self._dns_queue:
                    ip = self._dns_queue.popleft()
            if ip and self.get_settings().get("dns_enabled", True):
                hostname = ip
                try:
                    socket.setdefaulttimeout(1.5)
                    res = socket.gethostbyaddr(ip)
                    if res and res[0]:
                        hostname = res[0]
                except (socket.herror, socket.gaierror, TimeoutError, OSError):
                    hostname = ip
                finally:
                    try:
                        socket.setdefaulttimeout(old_timeout)
                    except OSError:
                        pass
                with self.lock:
                    self._dns_queued.discard(ip)
                    self.dns_cache[ip] = hostname
                    self._pending_dns_db.append((ip, hostname))
            if time.monotonic() - last_flush >= 10.0:
                self._flush_caches()
                last_flush = time.monotonic()
            time.sleep(0.05 if ip else 0.5)


# ── Real-Time Multi-Dimensional Traffic Engine ───────────────────────────────
class TrafficEngine:
    def __init__(self, db, enricher, get_settings, on_new_app_cb):
        self.db = db
        self.enricher = enricher
        self.get_settings = get_settings
        self.on_new_app_cb = on_new_app_cb
        self.lock = threading.Lock()
        self.start_ts = int(time.time())

        # Lifetime per-app totals (loaded from traffic.db)
        self.all_time_totals = {}
        for name, (dl, ul) in db.load_traffic().items():
            self.all_time_totals[name] = [dl, ul]

        self.seen_apps = db.load_seen_apps()
        self.seen_apps.add(SYSTEM_PROC_NAME)
        self.app_exe = {}  # name -> exe path

        # PID metadata cache resolved outside self.lock
        self._pid_cache = {}  # pid -> (name, exe, create_time, resolved_mono)
        self._pid_cache_lock = threading.Lock()

        # Current 1-second accumulator (drained every second by tick())
        self._curr = self._empty_bucket(int(time.time()))

        # Short-window 1s buckets: last 10 minutes (600 slices) with full breakdown
        self.fine_buckets = collections.deque(maxlen=600)
        # Coarse 10s buckets: last 24 hours (8640 slices) with totals + app/proto/country breakdown
        self.coarse_buckets = collections.deque(maxlen=8640)
        self._coarse_acc = self._empty_bucket((int(time.time()) // 10) * 10)

        # Pre-populate coarse timeline from SQLite history_points so graph isn't empty on launch
        since_ts = int(time.time()) - 86400
        for ts, w_dl, w_ul, l_dl, l_ul in db.load_history_points(since_ts):
            b = self._empty_bucket(ts)
            b["wan_dl"] = w_dl
            b["wan_ul"] = w_ul
            b["lan_dl"] = l_dl
            b["lan_ul"] = l_ul
            self.coarse_buckets.append(b)

        # Pending DB persistence queues
        self._pending_totals = {}
        self._pending_daily = {}
        self._pending_history = []
        self._last_flush_mono = time.monotonic()
        self._last_spike_alert = {}  # app -> mono ts
        self._last_tick_mono = time.monotonic()

        # Live speeds snapshot (always combined WAN+LAN for SHM)
        self.last_app_speeds = {}
        self.last_total_dl_speed = 0.0
        self.last_total_ul_speed = 0.0
        self.last_wan_dl_speed = 0.0
        self.last_wan_ul_speed = 0.0
        self.last_lan_dl_speed = 0.0
        self.last_lan_ul_speed = 0.0

        # Active remote IP -> app (for Hosts badge & Connections tab)
        self.host_last_app = {}

    @staticmethod
    def _empty_bucket(ts):
        return {
            "ts": ts,
            "wan_dl": 0,
            "wan_ul": 0,
            "lan_dl": 0,
            "lan_ul": 0,
            # key -> [dl, ul]
            "apps": {},
            "apps_wan": {},
            "apps_lan": {},
            "hosts": {},       # remote_ip -> [dl, ul, is_lan_int, last_app]
            "protos": {},      # proto_label -> [dl, ul, is_lan_int]
            "countries": {},   # country_key (ip if public else "LAN") — resolved at query time or grouped
        }

    def _resolve_pid_meta(self, pid):
        now = time.monotonic()
        with self._pid_cache_lock:
            cached = self._pid_cache.get(pid)
            if cached and (now - cached[3]) < 15.0:
                return cached[0], cached[1], cached[2]
        try:
            p = psutil.Process(pid)
            name = p.name() or f"PID {pid}"
            try:
                exe = p.exe() or ""
            except (psutil.AccessDenied, psutil.NoSuchProcess, OSError):
                exe = ""
            try:
                ctime = p.create_time()
            except (psutil.AccessDenied, psutil.NoSuchProcess, OSError):
                ctime = 0.0
        except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
            if cached:
                return cached[0], cached[1], cached[2]
            name, exe, ctime = f"PID {pid}", "", 0.0
        with self._pid_cache_lock:
            self._pid_cache[pid] = (name, exe, ctime, now)
        return name, exe, ctime

    def record_packet(self, pid, size, direction, is_lan, remote_ip, proto_label):
        if pid and pid > 0:
            name, exe, _ = self._resolve_pid_meta(pid)
        else:
            name, exe = SYSTEM_PROC_NAME, ""

        is_recv = direction == "recv"
        ip_key = remote_ip or "0.0.0.0"
        new_app_exe = None

        with self.lock:
            if exe and name not in self.app_exe:
                self.app_exe[name] = exe
            elif exe and not self.app_exe.get(name):
                self.app_exe[name] = exe

            if name not in self.seen_apps and not is_lan and name != SYSTEM_PROC_NAME:
                self.seen_apps.add(name)
                new_app_exe = exe

            b = self._curr
            idx = 0 if is_recv else 1

            # Aggregate WAN/LAN totals
            if is_lan:
                if is_recv:
                    b["lan_dl"] += size
                else:
                    b["lan_ul"] += size
            else:
                if is_recv:
                    b["wan_dl"] += size
                else:
                    b["wan_ul"] += size

            # Lifetime totals
            tot = self.all_time_totals.get(name)
            if tot is None:
                self.all_time_totals[name] = [size if is_recv else 0, 0 if is_recv else size]
            else:
                tot[idx] += size

            # Per-app breakdown
            ap = b["apps"].get(name)
            if ap is None:
                b["apps"][name] = [size if is_recv else 0, 0 if is_recv else size]
            else:
                ap[idx] += size

            scope_map = b["apps_lan"] if is_lan else b["apps_wan"]
            sa = scope_map.get(name)
            if sa is None:
                scope_map[name] = [size if is_recv else 0, 0 if is_recv else size]
            else:
                sa[idx] += size

            # Per-host breakdown (bounded per second bucket)
            hosts = b["hosts"]
            h = hosts.get(ip_key)
            if h is not None:
                h[idx] += size
                h[3] = name
            elif len(hosts) < MAX_ITEMS_PER_BUCKET:
                hosts[ip_key] = [size if is_recv else 0, 0 if is_recv else size, 1 if is_lan else 0, name]
            self.host_last_app[ip_key] = name

            # Per-protocol breakdown
            pr = b["protos"].get(proto_label)
            if pr is None:
                b["protos"][proto_label] = [size if is_recv else 0, 0 if is_recv else size, 1 if is_lan else 0]
            else:
                pr[idx] += size

            # Track raw IP for country grouping
            if is_lan:
                ck = "LAN"
            else:
                ck = ip_key
            co = b["countries"].get(ck)
            if co is not None:
                co[idx] += size
            elif len(b["countries"]) < MAX_ITEMS_PER_BUCKET:
                b["countries"][ck] = [size if is_recv else 0, 0 if is_recv else size]

        if new_app_exe is not None:
            self.on_new_app_cb(name, new_app_exe, ip_key, proto_label)

    @staticmethod
    def _merge_bucket(dst, src, cap_hosts=True):
        dst["wan_dl"] += src["wan_dl"]
        dst["wan_ul"] += src["wan_ul"]
        dst["lan_dl"] += src["lan_dl"]
        dst["lan_ul"] += src["lan_ul"]
        for field in ("apps", "apps_wan", "apps_lan"):
            dm = dst[field]
            for k, v in src[field].items():
                cur = dm.get(k)
                if cur is None:
                    dm[k] = [v[0], v[1]]
                else:
                    cur[0] += v[0]
                    cur[1] += v[1]
        for k, v in src["protos"].items():
            cur = dst["protos"].get(k)
            if cur is None:
                dst["protos"][k] = [v[0], v[1], v[2]]
            else:
                cur[0] += v[0]
                cur[1] += v[1]
        for k, v in src["hosts"].items():
            cur = dst["hosts"].get(k)
            if cur is not None:
                cur[0] += v[0]
                cur[1] += v[1]
                cur[3] = v[3]
            elif not cap_hosts or len(dst["hosts"]) < 120:
                dst["hosts"][k] = [v[0], v[1], v[2], v[3]]
        for k, v in src["countries"].items():
            cur = dst["countries"].get(k)
            if cur is not None:
                cur[0] += v[0]
                cur[1] += v[1]
            elif not cap_hosts or len(dst["countries"]) < 120:
                dst["countries"][k] = [v[0], v[1]]

    def tick(self):
        """Called every 1 second: finalize bucket, compute B/s, queue DB flush & spike alerts."""
        now_wall = int(time.time())
        now_mono = time.monotonic()
        today = datetime.now().strftime("%Y-%m-%d")

        with self.lock:
            dt = max(now_mono - self._last_tick_mono, 0.2)
            self._last_tick_mono = now_mono
            bucket = self._curr
            bucket["ts"] = now_wall
            self._curr = self._empty_bucket(now_wall + 1)

            self.fine_buckets.append(bucket)

            # Roll into 10-second coarse bucket
            slot_ts = (now_wall // 10) * 10
            if slot_ts != self._coarse_acc["ts"]:
                if (
                    self._coarse_acc["wan_dl"]
                    or self._coarse_acc["wan_ul"]
                    or self._coarse_acc["lan_dl"]
                    or self._coarse_acc["lan_ul"]
                ):
                    self.coarse_buckets.append(self._coarse_acc)
                    self._pending_history.append((
                        self._coarse_acc["ts"],
                        self._coarse_acc["wan_dl"],
                        self._coarse_acc["wan_ul"],
                        self._coarse_acc["lan_dl"],
                        self._coarse_acc["lan_ul"],
                    ))
                self._coarse_acc = self._empty_bucket(slot_ts)
            self._merge_bucket(self._coarse_acc, bucket, cap_hosts=True)

            # Compute live speeds (B/s)
            self.last_wan_dl_speed = bucket["wan_dl"] / dt
            self.last_wan_ul_speed = bucket["wan_ul"] / dt
            self.last_lan_dl_speed = bucket["lan_dl"] / dt
            self.last_lan_ul_speed = bucket["lan_ul"] / dt
            self.last_total_dl_speed = self.last_wan_dl_speed + self.last_lan_dl_speed
            self.last_total_ul_speed = self.last_wan_ul_speed + self.last_lan_ul_speed
            self.last_app_speeds = {
                name: {"d": v[0] / dt, "u": v[1] / dt}
                for name, v in bucket["apps"].items()
            }

            # Queue DB persistence
            for name, (dl_i, ul_i) in bucket["apps"].items():
                tot = self.all_time_totals.get(name, [0, 0])
                self._pending_totals[name] = (tot[0], tot[1])
                if dl_i > 0 or ul_i > 0:
                    key = (today, name)
                    cur = self._pending_daily.get(key)
                    if cur is None:
                        self._pending_daily[key] = [dl_i, ul_i]
                    else:
                        cur[0] += dl_i
                        cur[1] += ul_i

            # Cap host_last_app growth
            if len(self.host_last_app) > 4000:
                keys = list(self.host_last_app.keys())[:1000]
                for k in keys:
                    del self.host_last_app[k]

        # High-bandwidth spike alerts
        spike_mb = float(self.get_settings().get("alert_spike_mbs", 0) or 0)
        if spike_mb > 0:
            threshold_bps = spike_mb * 1048576.0
            for name, sp in self.last_app_speeds.items():
                peak = max(sp["d"], sp["u"])
                if peak >= threshold_bps:
                    last_alert = self._last_spike_alert.get(name, 0.0)
                    if now_mono - last_alert > 60.0:
                        self._last_spike_alert[name] = now_mono
                        direction_word = "Download" if sp["d"] >= sp["u"] else "Upload"
                        self.db.add_event(
                            "spike",
                            "warning",
                            name,
                            f"{direction_word} spike reached {peak / 1048576.0:.2f} MB/s",
                        )

        self.flush_db(force=False)
        return self.last_app_speeds

    def flush_db(self, force=False):
        now = time.monotonic()
        if not force and (now - self._last_flush_mono) < DB_FLUSH_INTERVAL:
            return
        self._last_flush_mono = now
        with self.lock:
            totals = self._pending_totals
            daily = self._pending_daily
            hist = self._pending_history
            self._pending_totals = {}
            self._pending_daily = {}
            self._pending_history = []
        if totals or daily or hist:
            self.db.flush(totals, daily, hist)

    def get_exe_map(self):
        with self.lock:
            return dict(self.app_exe)

    def prune_pid_cache(self):
        with self._pid_cache_lock:
            stale = [pid for pid, meta in self._pid_cache.items() if (time.monotonic() - meta[3]) > 120.0]
            for pid in stale:
                if not psutil.pid_exists(pid):
                    self._pid_cache.pop(pid, None)

    def reset_totals(self):
        with self.lock:
            self.all_time_totals.clear()
            self.fine_buckets.clear()
            self.coarse_buckets.clear()
            self._curr = self._empty_bucket(int(time.time()))
            self._coarse_acc = self._empty_bucket((int(time.time()) // 10) * 10)
            self._pending_totals.clear()
            self._pending_history.clear()
            self.last_app_speeds.clear()
            self.last_total_dl_speed = 0.0
            self.last_total_ul_speed = 0.0
            self.last_wan_dl_speed = 0.0
            self.last_wan_ul_speed = 0.0
            self.last_lan_dl_speed = 0.0
            self.last_lan_ul_speed = 0.0

    def query_state(
        self,
        window_sec=300,
        start_pct=0.0,
        end_pct=1.0,
        scope="all",
        filter_app="",
        filter_host="",
        filter_proto="",
        filter_country="",
        min_bytes=0,
    ):
        window_sec = max(60, min(int(window_sec), 86400))
        start_pct = max(0.0, min(float(start_pct), 0.98))
        end_pct = max(start_pct + 0.02, min(float(end_pct), 1.0))

        now_ts = int(time.time())
        win_start = now_ts - window_sec
        active_start = int(win_start + window_sec * start_pct)
        active_end = int(win_start + window_sec * end_pct)

        with self.lock:
            use_fine = window_sec <= 600
            if use_fine:
                raw_buckets = [b for b in self.fine_buckets if b["ts"] >= win_start]
                bucket_sec = 1.0
            else:
                raw_buckets = [b for b in self.coarse_buckets if b["ts"] >= win_start]
                if self._coarse_acc["ts"] >= win_start:
                    raw_buckets.append(self._coarse_acc)
                bucket_sec = 10.0

            # Shallow-snapshot needed totals while holding lock
            snap_buckets = []
            for b in raw_buckets:
                snap_buckets.append({
                    "ts": b["ts"],
                    "wan_dl": b["wan_dl"],
                    "wan_ul": b["wan_ul"],
                    "lan_dl": b["lan_dl"],
                    "lan_ul": b["lan_ul"],
                    "apps": {k: (v[0], v[1]) for k, v in b["apps"].items()},
                    "apps_wan": {k: (v[0], v[1]) for k, v in b["apps_wan"].items()},
                    "apps_lan": {k: (v[0], v[1]) for k, v in b["apps_lan"].items()},
                    "hosts": {k: (v[0], v[1], v[2], v[3]) for k, v in b["hosts"].items()},
                    "protos": {k: (v[0], v[1], v[2]) for k, v in b["protos"].items()},
                    "countries": {k: (v[0], v[1]) for k, v in b["countries"].items()},
                })

            cur_speeds = {
                "dl": self.last_total_dl_speed,
                "ul": self.last_total_ul_speed,
                "wan_dl": self.last_wan_dl_speed,
                "wan_ul": self.last_wan_ul_speed,
                "lan_dl": self.last_lan_dl_speed,
                "lan_ul": self.last_lan_ul_speed,
                "apps": dict(self.last_app_speeds),
            }
            all_time = {k: (v[0], v[1]) for k, v in self.all_time_totals.items()}

        # Build dense timeline bins (max 120 points for crisp smooth graph)
        target_bins = 120 if window_sec >= 300 else min(window_sec, 90)
        bin_step = max(bucket_sec, window_sec / target_bins)
        bins = []
        for i in range(target_bins):
            t0 = win_start + i * bin_step
            t1 = t0 + bin_step
            bins.append({
                "ts": int(t0 + bin_step * 0.5),
                "dl": 0.0,
                "ul": 0.0,
                "top_app": "",
                "_app_bytes": {},
            })

        # Accumulators for the active scrubbed range [active_start, active_end]
        wan_dl_tot = wan_ul_tot = lan_dl_tot = lan_ul_tot = 0
        apps_acc = {}
        hosts_acc = {}
        protos_acc = {}
        countries_acc = {}

        has_subfilter = bool(filter_app or filter_host or filter_proto or filter_country)

        for b in snap_buckets:
            ts = b["ts"]
            in_range = active_start <= ts <= active_end

            # Determine dl/ul contribution to timeline & summary based on scope + app filter
            if filter_app:
                if scope == "wan":
                    bdl, bul = b["apps_wan"].get(filter_app, (0, 0))
                elif scope == "lan":
                    bdl, bul = b["apps_lan"].get(filter_app, (0, 0))
                else:
                    bdl, bul = b["apps"].get(filter_app, (0, 0))
                w_dl_b, w_ul_b = b["apps_wan"].get(filter_app, (0, 0))
                l_dl_b, l_ul_b = b["apps_lan"].get(filter_app, (0, 0))
            elif filter_proto:
                p_entry = b["protos"].get(filter_proto, (0, 0, 0))
                if (scope == "wan" and p_entry[2] == 1) or (scope == "lan" and p_entry[2] == 0):
                    bdl = bul = 0
                else:
                    bdl, bul = p_entry[0], p_entry[1]
                w_dl_b, w_ul_b = (0, 0) if p_entry[2] == 1 else (p_entry[0], p_entry[1])
                l_dl_b, l_ul_b = (p_entry[0], p_entry[1]) if p_entry[2] == 1 else (0, 0)
            else:
                w_dl_b, w_ul_b = b["wan_dl"], b["wan_ul"]
                l_dl_b, l_ul_b = b["lan_dl"], b["lan_ul"]
                if scope == "wan":
                    bdl, bul = w_dl_b, w_ul_b
                elif scope == "lan":
                    bdl, bul = l_dl_b, l_ul_b
                else:
                    bdl, bul = w_dl_b + l_dl_b, w_ul_b + l_ul_b

            # Fill timeline bin
            bi = int((ts - win_start) / bin_step)
            if 0 <= bi < len(bins):
                bn = bins[bi]
                bn["dl"] += bdl
                bn["ul"] += bul
                for an, av in b["apps"].items():
                    tot_a = av[0] + av[1]
                    if tot_a > 0:
                        bn["_app_bytes"][an] = bn["_app_bytes"].get(an, 0) + tot_a

            if not in_range:
                continue

            wan_dl_tot += w_dl_b
            wan_ul_tot += w_ul_b
            lan_dl_tot += l_dl_b
            lan_ul_tot += l_ul_b

            # Apps breakdown (respects scope)
            app_src = b["apps_wan"] if scope == "wan" else (b["apps_lan"] if scope == "lan" else b["apps"])
            for k, (dl, ul) in app_src.items():
                if filter_app and k != filter_app:
                    continue
                cur = apps_acc.get(k)
                if cur is None:
                    apps_acc[k] = [dl, ul]
                else:
                    cur[0] += dl
                    cur[1] += ul

            # Hosts breakdown
            for ip, (dl, ul, is_lan_i, last_app) in b["hosts"].items():
                if scope == "wan" and is_lan_i == 1:
                    continue
                if scope == "lan" and is_lan_i == 0:
                    continue
                if filter_app and last_app != filter_app:
                    continue
                cur = hosts_acc.get(ip)
                if cur is None:
                    hosts_acc[ip] = [dl, ul, is_lan_i, last_app]
                else:
                    cur[0] += dl
                    cur[1] += ul
                    cur[3] = last_app

            # Traffic type breakdown
            for proto, (dl, ul, is_lan_i) in b["protos"].items():
                if scope == "wan" and is_lan_i == 1:
                    continue
                if scope == "lan" and is_lan_i == 0:
                    continue
                if filter_proto and proto != filter_proto:
                    continue
                cur = protos_acc.get(proto)
                if cur is None:
                    protos_acc[proto] = [dl, ul]
                else:
                    cur[0] += dl
                    cur[1] += ul

            # Country breakdown
            for ck, (dl, ul) in b["countries"].items():
                if scope == "wan" and ck == "LAN":
                    continue
                if scope == "lan" and ck != "LAN":
                    continue
                if ck == "LAN":
                    info = {"country": "Local Network", "code": "LAN"}
                else:
                    info = self.enricher.lookup_geo(ck)
                cname = info["country"]
                if filter_country and cname != filter_country:
                    continue
                cur = countries_acc.get(cname)
                if cur is None:
                    countries_acc[cname] = [dl, ul, info["code"]]
                else:
                    cur[0] += dl
                    cur[1] += ul

        # Convert timeline bins from raw bytes per bin to B/s
        timeline = []
        for bn in bins:
            top_app = ""
            if bn["_app_bytes"]:
                top_app = max(bn["_app_bytes"].items(), key=lambda x: x[1])[0]
            timeline.append({
                "ts": bn["ts"],
                "dl": round(bn["dl"] / bin_step, 1),
                "ul": round(bn["ul"] / bin_step, 1),
                "top_app": top_app,
            })

        # Format ranked lists
        apps_list = []
        for name, (dl, ul) in apps_acc.items():
            tot = dl + ul
            if tot < min_bytes:
                continue
            sp = cur_speeds["apps"].get(name, {"d": 0.0, "u": 0.0})
            lt = all_time.get(name, (0, 0))
            apps_list.append({
                "name": name,
                "dl": dl,
                "ul": ul,
                "total": tot,
                "dl_speed": round(sp["d"], 1),
                "ul_speed": round(sp["u"], 1),
                "all_dl": lt[0],
                "all_ul": lt[1],
            })
        apps_list.sort(key=lambda x: x["total"], reverse=True)

        hosts_list = []
        for ip, (dl, ul, is_lan_i, last_app) in hosts_acc.items():
            tot = dl + ul
            if tot < min_bytes:
                continue
            host_name = self.enricher.lookup_host(ip)
            geo = self.enricher.lookup_geo(ip)
            if filter_host and filter_host.lower() not in host_name.lower() and filter_host not in ip:
                continue
            if filter_country and geo["country"] != filter_country:
                continue
            hosts_list.append({
                "ip": ip,
                "host": host_name,
                "dl": dl,
                "ul": ul,
                "total": tot,
                "code": geo["code"],
                "country": geo["country"],
                "is_lan": bool(is_lan_i),
                "app": last_app,
            })
        hosts_list.sort(key=lambda x: x["total"], reverse=True)

        protos_list = [
            {"name": name, "dl": dl, "ul": ul, "total": dl + ul}
            for name, (dl, ul) in protos_acc.items()
            if (dl + ul) >= min_bytes
        ]
        protos_list.sort(key=lambda x: x["total"], reverse=True)

        countries_list = [
            {"name": cname, "code": code, "dl": dl, "ul": ul, "total": dl + ul}
            for cname, (dl, ul, code) in countries_acc.items()
            if (dl + ul) >= min_bytes
        ]
        countries_list.sort(key=lambda x: x["total"], reverse=True)

        if scope == "wan":
            dl_tot, ul_tot = wan_dl_tot, wan_ul_tot
            dl_spd, ul_spd = cur_speeds["wan_dl"], cur_speeds["wan_ul"]
        elif scope == "lan":
            dl_tot, ul_tot = lan_dl_tot, lan_ul_tot
            dl_spd, ul_spd = cur_speeds["lan_dl"], cur_speeds["lan_ul"]
        else:
            dl_tot = wan_dl_tot + lan_dl_tot
            ul_tot = wan_ul_tot + lan_ul_tot
            dl_spd, ul_spd = cur_speeds["dl"], cur_speeds["ul"]

        if has_subfilter and filter_app:
            sp = cur_speeds["apps"].get(filter_app, {"d": 0.0, "u": 0.0})
            dl_spd, ul_spd = sp["d"], sp["u"]

        all_time_apps = [
            {"name": n, "dl": dl, "ul": ul, "total": dl + ul}
            for n, (dl, ul) in all_time.items()
        ]
        all_time_apps.sort(key=lambda x: x["total"], reverse=True)

        return {
            "timeline": timeline,
            "summary": {
                "dl_total": dl_tot,
                "ul_total": ul_tot,
                "total": dl_tot + ul_tot,
                "dl_speed": round(dl_spd, 1),
                "ul_speed": round(ul_spd, 1),
                "wan_dl": wan_dl_tot,
                "wan_ul": wan_ul_tot,
                "wan_total": wan_dl_tot + wan_ul_tot,
                "lan_dl": lan_dl_tot,
                "lan_ul": lan_ul_tot,
                "lan_total": lan_dl_tot + lan_ul_tot,
                "window_start": win_start,
                "window_end": now_ts,
                "active_start": active_start,
                "active_end": active_end,
            },
            "apps": apps_list[:100],
            "hosts": hosts_list[:100],
            "protos": protos_list[:40],
            "countries": countries_list[:50],
            "all_time_apps": all_time_apps[:100],
        }


# ── Dual-Stack IPv4+IPv6 WinDivert Capture Thread ────────────────────────────
class NetworkThread(threading.Thread):
    def __init__(self, engine):
        super().__init__(daemon=True)
        self.engine = engine
        self.running = True
        self.flow_active = False
        self.capture_error = None
        self._net_handle = None
        self._flow_handle = None
        self._handle_lock = threading.Lock()

        self._flow_map = {}
        self._flow_port_map = {}
        self._flow_lock = threading.Lock()

        self._conn_tuple_map = {}
        self._conn_port_map = {}
        self._conn_lock = threading.Lock()

        self._has_flow_layer = (
            hasattr(pydivert, "Layer")
            and hasattr(pydivert.Layer, "FLOW")
            and hasattr(pydivert, "Flag")
            and hasattr(pydivert.Flag, "RECV_ONLY")
        )

        threading.Thread(target=self._refresh_conns, daemon=True).start()
        threading.Thread(target=self._housekeeping, daemon=True).start()
        if self._has_flow_layer:
            threading.Thread(target=self._flow_loop, daemon=True).start()

    def stop(self):
        self.running = False
        with self._handle_lock:
            for h in (self._net_handle, self._flow_handle):
                if h is not None:
                    try:
                        h.close()
                    except Exception:
                        pass
            self._net_handle = None
            self._flow_handle = None

    def _flow_loop(self):
        try:
            with pydivert.WinDivert(
                "true",
                layer=pydivert.Layer.FLOW,
                flags=pydivert.Flag.SNIFF | pydivert.Flag.RECV_ONLY,
            ) as wf:
                with self._handle_lock:
                    if not self.running:
                        return
                    self._flow_handle = wf
                self.flow_active = True
                for pkt in wf:
                    if not self.running:
                        break
                    flow = getattr(pkt, "flow", None)
                    if flow is None:
                        continue
                    pid = getattr(flow, "process_id", None)
                    if pid is None:
                        pid = getattr(flow, "ProcessId", 0)
                    if not pid:
                        continue
                    lip = _parse_flow_addr(getattr(flow, "local_addr", getattr(flow, "LocalAddr", None)))
                    rip = _parse_flow_addr(getattr(flow, "remote_addr", getattr(flow, "RemoteAddr", None)))
                    lport = int(getattr(flow, "local_port", getattr(flow, "LocalPort", 0)) or 0)
                    rport = int(getattr(flow, "remote_port", getattr(flow, "RemotePort", 0)) or 0)
                    proto = int(getattr(flow, "protocol", getattr(flow, "Protocol", 0)) or 0)
                    ev = str(getattr(pkt, "event", "") or "").upper()
                    is_deleted = "DELETE" in ev
                    now = time.monotonic()

                    with self._flow_lock:
                        if lip and lport and rip and rport:
                            self._flow_map[(lip, lport, rip, rport, proto)] = (pid, now, is_deleted)
                        if lport and not is_deleted:
                            if lip:
                                self._flow_port_map[(lip, lport, proto)] = (pid, now)
                            if _is_unspecified_ip(lip):
                                self._flow_port_map[("*", lport, proto)] = (pid, now)
        except Exception as e:
            self.flow_active = False
            if self.running:
                print(f"[flow layer fallback to psutil] {e}")
        finally:
            with self._handle_lock:
                self._flow_handle = None

    def _refresh_conns(self):
        while self.running:
            t_map = {}
            p_map = {}
            try:
                for c in psutil.net_connections(kind="inet"):
                    if not c.laddr or not c.pid:
                        continue
                    lip = _normalize_ip(c.laddr.ip)
                    lport = c.laddr.port
                    p_map[(lip, lport)] = c.pid
                    if _is_unspecified_ip(lip):
                        p_map[("*", lport)] = c.pid
                    if c.raddr:
                        rip = _normalize_ip(c.raddr.ip)
                        t_map[(lip, lport, rip, c.raddr.port)] = c.pid
            except (psutil.AccessDenied, psutil.Error, OSError):
                pass
            with self._conn_lock:
                self._conn_tuple_map = t_map
                self._conn_port_map = p_map
            time.sleep(0.25)

    def _housekeeping(self):
        while self.running:
            time.sleep(10)
            now = time.monotonic()
            with self._flow_lock:
                stale = [
                    k for k, (_, ts, deleted) in self._flow_map.items()
                    if (deleted and now - ts > 15.0) or (not deleted and now - ts > 120.0)
                ]
                for k in stale:
                    del self._flow_map[k]
                stale_p = [k for k, (_, ts) in self._flow_port_map.items() if now - ts > 120.0]
                for k in stale_p:
                    del self._flow_port_map[k]
            self.engine.prune_pid_cache()

    def _extract(self, packet):
        src_ip = dst_ip = None
        proto = 0
        if packet.ipv4 is not None:
            src_ip = packet.ipv4.src_addr
            dst_ip = packet.ipv4.dst_addr
            proto = int(getattr(packet.ipv4, "protocol", 0) or 0)
        elif packet.ipv6 is not None:
            src_ip = _normalize_ip(packet.ipv6.src_addr)
            dst_ip = _normalize_ip(packet.ipv6.dst_addr)
            proto = int(getattr(packet.ipv6, "next_hdr", 0) or 0)
        else:
            src_ip = _normalize_ip(getattr(packet, "src_addr", None))
            dst_ip = _normalize_ip(getattr(packet, "dst_addr", None))
        sport = dport = 0
        if packet.tcp is not None:
            sport, dport, proto = packet.tcp.src_port, packet.tcp.dst_port, 6
        elif packet.udp is not None:
            sport, dport, proto = packet.udp.src_port, packet.udp.dst_port, 17
        return src_ip, dst_ip, sport, dport, proto

    def _get_pid(self, packet, src_ip, dst_ip, sport, dport, proto):
        direct_pid = getattr(packet, "process_id", None) or 0
        if direct_pid > 0:
            return direct_pid
        if packet.is_outbound:
            lip, lport, rip, rport = src_ip, sport, dst_ip, dport
        else:
            lip, lport, rip, rport = dst_ip, dport, src_ip, sport

        if self.flow_active:
            now = time.monotonic()
            with self._flow_lock:
                entry = self._flow_map.get((lip, lport, rip, rport, proto))
                if entry:
                    self._flow_map[(lip, lport, rip, rport, proto)] = (entry[0], now, entry[2])
                    return entry[0]
                if lport:
                    p_entry = (
                        self._flow_port_map.get((lip, lport, proto))
                        or self._flow_port_map.get(("*", lport, proto))
                    )
                    if p_entry:
                        return p_entry[0]

        with self._conn_lock:
            if lport:
                pid = self._conn_tuple_map.get((lip, lport, rip, rport))
                if pid:
                    return pid
                return self._conn_port_map.get((lip, lport)) or self._conn_port_map.get(("*", lport))
        return None

    def run(self):
        flt = (
            "(ip and ip.SrcAddr != 127.0.0.1 and ip.DstAddr != 127.0.0.1 "
            "and ip.SrcAddr != 0.0.0.0 and ip.DstAddr != 0.0.0.0) or "
            "(ipv6 and ipv6.SrcAddr != ::1 and ipv6.DstAddr != ::1 "
            "and ipv6.SrcAddr != :: and ipv6.DstAddr != ::)"
        )
        try:
            with pydivert.WinDivert(flt, layer=pydivert.Layer.NETWORK, flags=pydivert.Flag.SNIFF) as w:
                with self._handle_lock:
                    if not self.running:
                        return
                    self._net_handle = w
                for packet in w:
                    if not self.running:
                        break
                    if getattr(packet, "is_loopback", False):
                        continue
                    src_ip, dst_ip, sport, dport, proto = self._extract(packet)
                    if _is_loopback_ip(src_ip) or _is_loopback_ip(dst_ip):
                        continue
                    size = len(packet.raw)
                    if size <= 0 or size > 65535:
                        continue
                    pid = self._get_pid(packet, src_ip, dst_ip, sport, dport, proto)
                    direction = "sent" if packet.is_outbound else "recv"
                    remote_ip = dst_ip if packet.is_outbound else src_ip
                    is_lan = is_private_ip(remote_ip)
                    proto_label = classify_traffic(proto, sport, dport)
                    self.engine.record_packet(pid, size, direction, is_lan, remote_ip, proto_label)
        except Exception as e:
            if self.running:
                self.capture_error = str(e)
                print(f"[pydivert error] {e}")
        finally:
            with self._handle_lock:
                self._net_handle = None


# ── Firewall Helper ──────────────────────────────────────────────────────────
def _run_netsh(args):
    try:
        r = subprocess.run(
            ["netsh", "advfirewall", "firewall", *args],
            capture_output=True,
            text=True,
            creationflags=0x08000000 if os.name == "nt" else 0,
        )
        return r.returncode == 0, (r.stdout or r.stderr or "").strip()
    except OSError as e:
        return False, str(e)


def fw_block_exe(exe):
    rule = f"NSH_BLOCK_{os.path.basename(exe)}"
    ok1, m1 = _run_netsh(["add", "rule", f"name={rule}", "dir=out", "action=block", f"program={exe}", "enable=yes"])
    ok2, m2 = _run_netsh(["add", "rule", f"name={rule}_in", "dir=in", "action=block", f"program={exe}", "enable=yes"])
    return ok1 and ok2, (m1 or m2)


def fw_unblock(name, exe=""):
    rule = f"NSH_BLOCK_{os.path.basename(exe) if exe else name}"
    ok1, m1 = _run_netsh(["delete", "rule", f"name={rule}"])
    ok2, m2 = _run_netsh(["delete", "rule", f"name={rule}_in"])
    return ok1 or ok2, (m1 or m2)


# ── Application Controller ───────────────────────────────────────────────────
class MonitorController:
    def __init__(self):
        self.settings = load_gw_settings()
        self.db = TrafficDB()
        self.blocked_exe = load_blocked_json()
        self.enricher = EnrichmentWorker(self.db, lambda: self.settings)
        self.engine = TrafficEngine(
            self.db,
            self.enricher,
            lambda: self.settings,
            self._on_new_app,
        )
        self.monitor = NetworkThread(self.engine)
        self.monitor.start()

        self.running = True
        self._shm = None
        try:
            try:
                self._shm = SharedMemory(name=SHM_NAME, create=False, size=SHM_SIZE)
            except FileNotFoundError:
                self._shm = SharedMemory(name=SHM_NAME, create=True, size=SHM_SIZE)
        except Exception as e:
            print(f"[shm] init failed: {e}")

        # Previous disk/net counters for Resources tab delta speeds
        self._last_res_ts = time.monotonic()
        self._last_disk = self._safe_disk_io()
        self._last_nics = self._safe_nic_io()

        self._ticker = threading.Thread(target=self._tick_loop, daemon=True)
        self._ticker.start()

    @staticmethod
    def _safe_disk_io():
        try:
            return psutil.disk_io_counters()
        except (OSError, RuntimeError):
            return None

    @staticmethod
    def _safe_nic_io():
        try:
            return psutil.net_io_counters(pernic=True)
        except (OSError, RuntimeError):
            return {}

    def _on_new_app(self, name, exe, remote_ip, proto_label):
        self.db.add_seen_app(name, exe)
        # Apply deferred firewall block if user blocked this app while it was offline
        if name in self.blocked_exe and not self.blocked_exe[name] and exe:
            self.blocked_exe[name] = exe
            save_blocked_json(self.blocked_exe)
            threading.Thread(target=fw_block_exe, args=(exe,), daemon=True).start()
            self.db.add_event("firewall", "warning", name, f"Applied deferred block rule on {exe}")
        if self.settings.get("alert_new_app", True):
            self.db.add_event(
                "new_app",
                "info",
                name,
                f"First internet connection ({proto_label} → {remote_ip})",
            )

    def _tick_loop(self):
        while self.running:
            time.sleep(1.0)
            if not self.running:
                break
            speeds = self.engine.tick()
            # Also apply deferred blocks if an already-seen app starts and we learn its exe
            exe_map = self.engine.get_exe_map()
            dirty_blocked = False
            for name, stored_exe in list(self.blocked_exe.items()):
                if not stored_exe and name in exe_map:
                    exe = exe_map[name]
                    self.blocked_exe[name] = exe
                    dirty_blocked = True
                    threading.Thread(target=fw_block_exe, args=(exe,), daemon=True).start()
                    self.db.add_event("firewall", "warning", name, f"Applied block rule on {exe}")
            if dirty_blocked:
                save_blocked_json(self.blocked_exe)

            # Write combined live snapshot to SharedMemory (payload first, then length)
            if self._shm:
                try:
                    shm_snap = [
                        {
                            "n": n,
                            "d": round(sp["d"] / 1048576.0, 4),
                            "u": round(sp["u"] / 1048576.0, 4),
                        }
                        for n, sp in speeds.items()
                        if sp["d"] > 0 or sp["u"] > 0
                    ]
                    raw = json.dumps(shm_snap, separators=(",", ":")).encode("utf-8")
                    ln = len(raw)
                    if ln + 4 <= SHM_SIZE:
                        self._shm.buf[4 : 4 + ln] = raw
                        self._shm.buf[0:4] = ln.to_bytes(4, "little")
                except Exception:
                    pass

    def set_block(self, name, block):
        if not name or name == SYSTEM_PROC_NAME:
            return False, "Cannot block system bucket"
        exe_map = self.engine.get_exe_map()
        if block:
            exe = exe_map.get(name, self.blocked_exe.get(name, ""))
            self.blocked_exe[name] = exe
            save_blocked_json(self.blocked_exe)
            if exe:
                ok, msg = fw_block_exe(exe)
                self.db.add_event("firewall", "warning", name, f"Blocked via Windows Firewall ({os.path.basename(exe)})")
                return ok, msg or "Blocked"
            self.db.add_event("firewall", "info", name, "Marked blocked (will apply when app runs)")
            return True, "Queued (waiting for app exe path)"
        else:
            exe = self.blocked_exe.pop(name, "")
            save_blocked_json(self.blocked_exe)
            ok, msg = fw_unblock(name, exe)
            self.db.add_event("firewall", "info", name, "Unblocked in Windows Firewall")
            return ok, msg or "Unblocked"

    def get_connections(self):
        proc_names = {}
        conns = []
        try:
            raw = psutil.net_connections(kind="inet")
        except (psutil.AccessDenied, OSError) as e:
            return {"error": str(e), "items": []}

        for c in raw:
            if not c.laddr:
                continue
            lip = _normalize_ip(c.laddr.ip) or ""
            lport = c.laddr.port
            rip = _normalize_ip(c.raddr.ip) if c.raddr else ""
            rport = c.raddr.port if c.raddr else 0
            if _is_loopback_ip(lip) or _is_loopback_ip(rip):
                continue
            pid = c.pid or 0
            if pid and pid not in proc_names:
                try:
                    proc_names[pid] = psutil.Process(pid).name()
                except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
                    proc_names[pid] = f"PID {pid}"
            pname = proc_names.get(pid, "System") if pid else "System"
            proto_num = 6 if c.type == socket.SOCK_STREAM else 17
            proto_label = classify_traffic(proto_num, lport, rport)
            is_lan = is_private_ip(rip) if rip else True
            geo = self.enricher.lookup_geo(rip) if rip else {"country": "Listening", "code": "LAN"}
            host = self.enricher.lookup_host(rip) if rip else "*"
            conns.append({
                "app": pname,
                "pid": pid,
                "proto": "TCP" if proto_num == 6 else "UDP",
                "service": proto_label,
                "local": f"{lip}:{lport}",
                "remote": f"{rip}:{rport}" if rip else "*:*",
                "host": host,
                "state": c.status or "NONE",
                "scope": "LAN" if is_lan else "WAN",
                "country": geo["country"],
                "code": geo["code"],
            })
        conns.sort(key=lambda x: (0 if x["state"] == "ESTABLISHED" else 1, 0 if x["scope"] == "WAN" else 1, x["app"].lower()))
        return {"items": conns[:300], "total": len(conns)}

    def get_resources(self):
        now = time.monotonic()
        dt = max(now - self._last_res_ts, 0.1)
        self._last_res_ts = now

        cpu = psutil.cpu_percent(interval=None)
        cpu_count = psutil.cpu_count(logical=True) or 1
        mem = psutil.virtual_memory()

        disk = self._safe_disk_io()
        disk_read_s = disk_write_s = 0.0
        if disk and self._last_disk:
            disk_read_s = max(0.0, (disk.read_bytes - self._last_disk.read_bytes) / dt)
            disk_write_s = max(0.0, (disk.write_bytes - self._last_disk.write_bytes) / dt)
        self._last_disk = disk

        nics = self._safe_nic_io()
        stats = {}
        addrs = {}
        try:
            stats = psutil.net_if_stats()
            addrs = psutil.net_if_addrs()
        except OSError:
            pass

        nic_list = []
        for name, c in nics.items():
            prev = self._last_nics.get(name)
            dl_s = max(0.0, (c.bytes_recv - prev.bytes_recv) / dt) if prev else 0.0
            ul_s = max(0.0, (c.bytes_sent - prev.bytes_sent) / dt) if prev else 0.0
            st = stats.get(name)
            ip_list = [
                a.address for a in addrs.get(name, [])
                if a.family in (socket.AF_INET, socket.AF_INET6) and not a.address.startswith("fe80::")
            ]
            nic_list.append({
                "name": name,
                "is_up": bool(st.isup) if st else True,
                "speed_mbps": st.speed if st else 0,
                "dl_speed": round(dl_s, 1),
                "ul_speed": round(ul_s, 1),
                "bytes_recv": c.bytes_recv,
                "bytes_sent": c.bytes_sent,
                "ips": ip_list[:3],
            })
        self._last_nics = nics
        nic_list.sort(key=lambda x: (0 if x["is_up"] else 1, -(x["dl_speed"] + x["ul_speed"]), -(x["bytes_recv"] + x["bytes_sent"])))

        return {
            "cpu_percent": cpu,
            "cpu_cores": cpu_count,
            "ram_percent": mem.percent,
            "ram_used": mem.used,
            "ram_total": mem.total,
            "disk_read_speed": round(disk_read_s, 1),
            "disk_write_speed": round(disk_write_s, 1),
            "nics": nic_list,
        }

    def shutdown(self, unlink_shm=True):
        if not self.running:
            return
        self.running = False
        self.monitor.stop()
        self.enricher.stop()
        self.engine.flush_db(force=True)
        self.db.close()
        if self._shm:
            try:
                self._shm.buf[:4] = b"\x00\x00\x00\x00"
                self._shm.close()
                if unlink_shm:
                    self._shm.unlink()
            except Exception:
                pass
            self._shm = None


# ── Embedded GlassWire-Inspired SPA (HTML + CSS + Canvas JS) ─────────────────
HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>NetGuard // GlassWire-Style Monitor</title>
<style>
  :root, [data-theme="dark"] {
    --bg-top: #3e3a7a;
    --bg-main: #35316c;
    --bg-surface: #2d295e;
    --bg-card: rgba(255,255,255,0.06);
    --bg-card-hover: rgba(255,255,255,0.11);
    --bg-pill: rgba(255,255,255,0.10);
    --bg-pill-active: #5e8ef7;
    --border: rgba(255,255,255,0.12);
    --text: #f3f4ff;
    --text-muted: #b6b4df;
    --text-dim: #8c8ab8;
    --dl: #5ca2ff;
    --dl-soft: rgba(92,162,255,0.45);
    --dl-fill-top: rgba(78,162,255,0.88);
    --dl-fill-bot: rgba(88,68,214,0.68);
    --ul: #d65db1;
    --ul-soft: rgba(214,93,177,0.45);
    --ul-fill-top: rgba(220,96,178,0.82);
    --ul-fill-bot: rgba(154,60,180,0.62);
    --accent: #6da8ff;
    --good: #34e29a;
    --warn: #ffd166;
    --bad: #ff5c8a;
    --shadow: 0 10px 30px rgba(10,8,35,0.35);
    --scrubber-bg: rgba(15,12,48,0.35);
  }
  [data-theme="light"] {
    --bg-top: #ffffff;
    --bg-main: #ffffff;
    --bg-surface: #f5f7fb;
    --bg-card: #ffffff;
    --bg-card-hover: #f2f5fb;
    --bg-pill: #f1f3f8;
    --bg-pill-active: #5d8ef7;
    --border: #e3e7ef;
    --text: #222838;
    --text-muted: #677087;
    --text-dim: #8f97aa;
    --dl: #f6c90e;
    --dl-soft: rgba(246,201,14,0.35);
    --dl-fill-top: rgba(252,202,20,0.88);
    --dl-fill-bot: rgba(252,158,34,0.52);
    --ul: #f062a6;
    --ul-soft: rgba(240,98,166,0.35);
    --ul-fill-top: rgba(240,98,166,0.80);
    --ul-fill-bot: rgba(240,98,166,0.32);
    --accent: #4c82f7;
    --good: #18a96b;
    --warn: #e09f00;
    --bad: #e63963;
    --shadow: 0 6px 20px rgba(32,45,80,0.08);
    --scrubber-bg: #eef2f8;
  }
  [data-theme="cyber"] {
    --bg-top: #07090e;
    --bg-main: #050608;
    --bg-surface: #0e1118;
    --bg-card: #11151f;
    --bg-card-hover: #192030;
    --bg-pill: #181c26;
    --bg-pill-active: #00f0ff;
    --border: #242a38;
    --text: #eef1f7;
    --text-muted: #8a95ad;
    --text-dim: #5c6579;
    --dl: #00f0ff;
    --dl-soft: rgba(0,240,255,0.28);
    --dl-fill-top: rgba(0,240,255,0.75);
    --dl-fill-bot: rgba(0,115,255,0.22);
    --ul: #ff934b;
    --ul-soft: rgba(255,147,75,0.28);
    --ul-fill-top: rgba(255,147,75,0.78);
    --ul-fill-bot: rgba(255,0,60,0.22);
    --accent: #fcee0a;
    --good: #00ff21;
    --warn: #fcee0a;
    --bad: #ff003c;
    --shadow: 0 10px 30px rgba(0,0,0,0.55);
    --scrubber-bg: #0b0d12;
  }

  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body {
    height: 100%;
    font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
    background: var(--bg-main);
    color: var(--text);
    overflow: hidden;
    user-select: none;
  }
  [data-theme="dark"] body {
    background: linear-gradient(180deg, #433f83 0%, #36326d 55%, #2f2b61 100%);
  }

  .app-shell { display: flex; flex-direction: column; height: 100vh; }

  /* ── Top Navigation Header ─────────────────────────────── */
  .topbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 10px 20px;
    background: var(--bg-top);
    border-bottom: 1px solid var(--border);
    gap: 16px;
    flex-shrink: 0;
  }
  .brand { display: flex; flex-direction: column; min-width: 170px; }
  .brand-title { font-weight: 700; font-size: 16px; letter-spacing: 0.3px; display: flex; align-items: center; gap: 8px; }
  .brand-dot { width: 8px; height: 8px; border-radius: 50%; background: var(--good); box-shadow: 0 0 8px var(--good); }
  .brand-dot.warn { background: var(--warn); box-shadow: 0 0 8px var(--warn); }
  .brand-dot.err { background: var(--bad); box-shadow: 0 0 8px var(--bad); }
  .brand-sub { font-size: 10px; font-weight: 700; letter-spacing: 1px; color: var(--ul); margin-top: 2px; text-transform: uppercase; }

  .nav-tabs { display: flex; align-items: center; gap: 6px; flex-wrap: nowrap; }
  .nav-btn {
    display: flex; align-items: center; gap: 8px;
    padding: 8px 14px; border-radius: 10px;
    border: 1px solid transparent; background: transparent;
    color: var(--text-muted); font-size: 12.5px; font-weight: 600;
    cursor: pointer; transition: all 0.16s ease; position: relative;
  }
  .nav-btn:hover { background: var(--bg-card); color: var(--text); }
  .nav-btn.active { background: var(--bg-pill); color: var(--text); border-color: var(--border); }
  .nav-btn svg { width: 17px; height: 17px; stroke: currentColor; fill: none; stroke-width: 2; }
  .badge {
    min-width: 18px; height: 18px; padding: 0 5px;
    border-radius: 999px; background: var(--bad); color: #fff;
    font-size: 10px; font-weight: 700; display: inline-flex;
    align-items: center; justify-content: center;
  }
  .badge.hidden { display: none; }

  .topbar-right { display: flex; align-items: center; gap: 8px; min-width: 170px; justify-content: flex-end; }
  .icon-btn {
    width: 34px; height: 34px; border-radius: 10px;
    border: 1px solid var(--border); background: var(--bg-pill);
    color: var(--text); cursor: pointer; display: inline-flex;
    align-items: center; justify-content: center; transition: 0.15s;
  }
  .icon-btn:hover { background: var(--bg-card-hover); transform: translateY(-1px); }
  .icon-btn svg { width: 16px; height: 16px; stroke: currentColor; fill: none; stroke-width: 2; }

  /* ── Sub-toolbar (Filter / View Switcher / Timeframe) ──── */
  .subbar {
    display: flex; align-items: center; justify-content: space-between;
    padding: 12px 22px 8px; gap: 12px; flex-shrink: 0;
  }
  .pill-btn, .pill-select {
    display: inline-flex; align-items: center; gap: 7px;
    padding: 7px 14px; border-radius: 999px;
    border: 1px solid var(--border); background: var(--bg-pill);
    color: var(--text); font-size: 12.5px; font-weight: 600;
    cursor: pointer; outline: none; transition: 0.15s;
  }
  .pill-btn:hover, .pill-select:hover { background: var(--bg-card-hover); }
  .pill-select option { background: #262353; color: #fff; }
  [data-theme="light"] .pill-select option { background: #fff; color: #222; }
  [data-theme="cyber"] .pill-select option { background: #0e1118; color: #eef1f7; }

  .segmented {
    display: inline-flex; background: var(--bg-pill);
    border: 1px solid var(--border); border-radius: 999px; padding: 3px; gap: 2px;
  }
  .seg-btn {
    border: none; background: transparent; color: var(--text-muted);
    padding: 6px 14px; border-radius: 999px; cursor: pointer;
    display: inline-flex; align-items: center; gap: 6px;
    font-size: 12px; font-weight: 600; transition: 0.15s;
  }
  .seg-btn.active { background: var(--bg-pill-active); color: #fff; box-shadow: 0 2px 8px rgba(0,0,0,0.22); }
  [data-theme="cyber"] .seg-btn.active { color: #050608; }
  .seg-btn svg { width: 15px; height: 15px; stroke: currentColor; fill: none; stroke-width: 2; }

  .active-filters { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
  .filter-chip {
    display: inline-flex; align-items: center; gap: 6px;
    padding: 4px 10px; border-radius: 999px; font-size: 11px; font-weight: 600;
    background: var(--dl-soft); color: var(--text); border: 1px solid var(--dl);
    cursor: pointer;
  }

  /* ── Filter Popover ────────────────────────────────────── */
  .filter-drawer {
    display: none; align-items: center; gap: 10px; flex-wrap: wrap;
    margin: 0 22px 8px; padding: 10px 14px;
    border-radius: 12px; background: var(--bg-card); border: 1px solid var(--border);
    flex-shrink: 0;
  }
  .filter-drawer.open { display: flex; }
  .filter-drawer label { font-size: 11px; font-weight: 700; color: var(--text-muted); text-transform: uppercase; letter-spacing: 0.5px; }
  .filter-input, .filter-drawer select {
    padding: 5px 10px; border-radius: 8px; border: 1px solid var(--border);
    background: var(--bg-surface); color: var(--text); font-size: 12px; outline: none;
  }

  /* ── Main Content Views ────────────────────────────────── */
  .main-area { flex: 1; display: flex; flex-direction: column; min-height: 0; overflow: hidden; }
  .view-panel { display: none; flex: 1; flex-direction: column; min-height: 0; }
  .view-panel.active { display: flex; }

  /* ── Graph View ────────────────────────────────────────── */
  .graph-wrap {
    flex: 1; position: relative; min-height: 180px; padding: 6px 0 0;
    display: flex; flex-direction: column;
  }
  .y-scale-wrap {
    position: absolute; top: 8px; left: 22px; z-index: 5;
    display: flex; align-items: center; gap: 6px;
  }
  .y-scale-select {
    background: transparent; border: none; color: var(--text-muted);
    font-size: 12px; font-weight: 600; cursor: pointer; outline: none;
  }
  .y-scale-select option { background: #262353; color: #fff; }
  [data-theme="light"] .y-scale-select option { background: #fff; color: #222; }
  canvas#mainGraph { width: 100%; flex: 1; display: block; cursor: crosshair; }
  .graph-axis-line {
    position: relative; height: 26px; display: flex; align-items: center;
    justify-content: space-between; padding: 0 24px;
    font-size: 11px; color: var(--text-dim); border-top: 1px solid var(--border);
    flex-shrink: 0;
  }
  .graph-tooltip {
    position: absolute; pointer-events: none; display: none; z-index: 10;
    background: rgba(18,16,44,0.92); color: #fff;
    border: 1px solid rgba(255,255,255,0.2); border-radius: 10px;
    padding: 8px 12px; font-size: 11.5px; line-height: 1.5;
    box-shadow: var(--shadow); backdrop-filter: blur(8px);
    min-width: 155px;
  }
  [data-theme="light"] .graph-tooltip { background: rgba(255,255,255,0.96); color: #222838; border-color: #dce2ed; }
  .tt-row { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
  .tt-dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; margin-right: 5px; }

  /* ── 4-Column Usage View (Screenshot 2) ────────────────── */
  .usage-grid {
    flex: 1; min-height: 0; overflow-y: auto;
    display: grid; grid-template-columns: repeat(4, minmax(220px, 1fr));
    gap: 0; padding: 6px 22px 12px;
  }
  @media (max-width: 1050px) { .usage-grid { grid-template-columns: repeat(2, 1fr); } }
  .usage-col {
    padding: 6px 18px; border-right: 1px solid var(--border);
    display: flex; flex-direction: column; gap: 6px; min-width: 0;
  }
  .usage-col:last-child { border-right: none; }
  .col-title {
    font-size: 12.5px; font-weight: 700; color: var(--text-muted);
    margin-bottom: 6px; display: flex; align-items: center; justify-content: space-between;
  }
  .col-item {
    display: flex; flex-direction: column; gap: 4px;
    padding: 6px 8px; border-radius: 8px; cursor: pointer;
    transition: background 0.12s;
  }
  .col-item:hover { background: var(--bg-card-hover); }
  .col-item.selected { background: var(--dl-soft); outline: 1px solid var(--dl); }
  .col-item-top { display: flex; align-items: center; gap: 8px; min-width: 0; }
  .app-avatar {
    width: 22px; height: 22px; border-radius: 6px; flex-shrink: 0;
    display: inline-flex; align-items: center; justify-content: center;
    font-size: 10.5px; font-weight: 800; color: #fff;
    box-shadow: 0 2px 5px rgba(0,0,0,0.2);
  }
  .flag-badge {
    width: 22px; text-align: center; font-size: 15px; flex-shrink: 0; line-height: 1;
  }
  .item-name {
    flex: 1; font-size: 12.5px; font-weight: 600;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  .item-val { font-size: 12px; font-weight: 600; color: var(--text-muted); white-space: nowrap; font-variant-numeric: tabular-nums; }
  .item-bars {
    display: flex; align-items: center; height: 4px; width: 100%;
    background: var(--bg-pill); border-radius: 99px; overflow: hidden; gap: 1px;
  }
  .bar-dl { height: 100%; background: var(--dl); border-radius: 99px 0 0 99px; transition: width 0.25s ease; }
  .bar-ul { height: 100%; background: var(--ul); border-radius: 0 99px 99px 0; transition: width 0.25s ease; }
  .item-sub { display: flex; align-items: center; justify-content: space-between; font-size: 10.5px; color: var(--text-dim); }
  .mini-block-btn {
    border: 1px solid var(--border); background: transparent; color: var(--text-dim);
    border-radius: 5px; font-size: 10px; padding: 1px 5px; cursor: pointer;
  }
  .mini-block-btn:hover { border-color: var(--bad); color: var(--bad); }
  .mini-block-btn.blocked { background: var(--bad); border-color: var(--bad); color: #fff; }
  .more-link {
    border: none; background: transparent; color: var(--accent);
    font-size: 12px; font-weight: 700; cursor: pointer; text-align: left;
    padding: 6px 8px;
  }

  /* ── Shared Bottom Summary Bar + Timeline Scrubber ─────── */
  .bottom-dock {
    flex-shrink: 0; padding: 12px 24px 16px;
    background: var(--bg-surface); border-top: 1px solid var(--border);
  }
  .summary-row {
    display: flex; align-items: center; justify-content: space-between;
    gap: 28px; margin-bottom: 12px; flex-wrap: wrap;
  }
  .gauge-cluster { display: flex; align-items: center; gap: 18px; }
  .stat-side { display: flex; flex-direction: column; min-width: 82px; }
  .stat-side.right { text-align: right; }
  .stat-big { font-size: 15px; font-weight: 700; font-variant-numeric: tabular-nums; }
  .stat-sub { font-size: 11.5px; color: var(--text-muted); font-variant-numeric: tabular-nums; margin-top: 2px; }
  .arrow-ind { font-size: 18px; font-weight: 800; }
  .arrow-ind.dl { color: var(--dl); }
  .arrow-ind.ul { color: var(--ul); }
  .arc-box { position: relative; width: 132px; height: 74px; display: flex; align-items: flex-end; justify-content: center; }
  .arc-box svg { position: absolute; top: 0; left: 0; width: 132px; height: 74px; }
  .arc-center { text-align: center; padding-bottom: 2px; }
  .arc-total { font-size: 14.5px; font-weight: 800; font-variant-numeric: tabular-nums; }
  .arc-label { font-size: 9.5px; color: var(--text-dim); text-transform: uppercase; letter-spacing: 0.7px; }

  .summary-divider { width: 1px; height: 48px; background: var(--border); }

  .wan-lan-box { flex: 1; min-width: 240px; display: flex; flex-direction: column; gap: 10px; }
  .wl-row { display: flex; align-items: center; gap: 12px; }
  .wl-tag { width: 36px; font-size: 11.5px; font-weight: 700; color: var(--text-muted); }
  .wl-val { width: 78px; font-size: 13px; font-weight: 700; text-align: right; font-variant-numeric: tabular-nums; }
  .wl-track { flex: 1; height: 6px; border-radius: 99px; background: var(--bg-pill); display: flex; overflow: hidden; gap: 1px; }
  .wl-dl { height: 100%; background: var(--dl); transition: width 0.25s ease; }
  .wl-ul { height: 100%; background: var(--ul); transition: width 0.25s ease; }

  /* ── Timeline Scrubber ─────────────────────────────────── */
  .scrubber-wrap { position: relative; height: 48px; }
  .scrubber-box {
    position: relative; height: 32px; border-radius: 6px;
    background: var(--scrubber-bg); border: 1px solid var(--border); overflow: hidden;
  }
  canvas#miniGraph { width: 100%; height: 100%; display: block; }
  .scrub-mask {
    position: absolute; top: 0; bottom: 0; background: rgba(0,0,0,0.45); pointer-events: none;
  }
  [data-theme="light"] .scrub-mask { background: rgba(255,255,255,0.68); }
  .scrub-window {
    position: absolute; top: 0; bottom: 0; border-left: 2px solid var(--accent); border-right: 2px solid var(--accent);
    background: rgba(109,168,255,0.08); cursor: grab;
  }
  .scrub-window:active { cursor: grabbing; }
  .scrub-track {
    position: relative; height: 16px; display: flex; align-items: center;
  }
  .scrub-rail { position: absolute; left: 0; right: 0; height: 2px; background: var(--border); top: 7px; }
  .scrub-handle {
    position: absolute; top: 0; width: 16px; height: 16px; margin-left: -8px;
    border-radius: 50%; background: var(--bg-surface); border: 2px solid var(--accent);
    box-shadow: 0 2px 6px rgba(0,0,0,0.35); cursor: ew-resize; z-index: 4;
  }
  .scrub-handle:hover { transform: scale(1.15); }
  .scrub-times {
    position: absolute; left: 0; right: 0; top: 18px; display: flex;
    justify-content: space-between; font-size: 10px; color: var(--text-dim); pointer-events: none;
  }

  /* ── Secondary Pages (Calendar / Protect / Connections / Resources / Settings) */
  .page-scroll { flex: 1; overflow-y: auto; padding: 16px 24px 24px; }
  .card {
    background: var(--bg-card); border: 1px solid var(--border);
    border-radius: 14px; padding: 16px 18px; margin-bottom: 14px;
    box-shadow: var(--shadow);
  }
  .card-header {
    display: flex; align-items: center; justify-content: space-between;
    margin-bottom: 12px; gap: 10px;
  }
  .card-title { font-size: 14px; font-weight: 700; }
  .split-2 { display: grid; grid-template-columns: 340px 1fr; gap: 16px; align-items: start; }
  @media (max-width: 900px) { .split-2 { grid-template-columns: 1fr; } }

  .data-table { width: 100%; border-collapse: collapse; font-size: 12px; }
  .data-table th {
    text-align: left; padding: 8px 10px; color: var(--text-muted);
    font-size: 11px; text-transform: uppercase; letter-spacing: 0.4px;
    border-bottom: 1px solid var(--border); position: sticky; top: 0;
    background: var(--bg-surface);
  }
  .data-table td { padding: 8px 10px; border-bottom: 1px solid var(--border); font-variant-numeric: tabular-nums; }
  .data-table tr:hover td { background: var(--bg-card-hover); }

  .btn {
    padding: 7px 14px; border-radius: 8px; border: 1px solid var(--border);
    background: var(--bg-pill); color: var(--text); font-size: 12px; font-weight: 600;
    cursor: pointer; transition: 0.15s;
  }
  .btn:hover { background: var(--bg-card-hover); }
  .btn.primary { background: var(--bg-pill-active); border-color: transparent; color: #fff; }
  .btn.danger { background: var(--bad); border-color: transparent; color: #fff; }
  .tag {
    display: inline-block; padding: 2px 7px; border-radius: 999px;
    font-size: 10px; font-weight: 700; text-transform: uppercase;
  }
  .tag.wan { background: rgba(92,162,255,0.2); color: var(--dl); }
  .tag.lan { background: rgba(52,226,154,0.18); color: var(--good); }
  .tag.info { background: rgba(92,162,255,0.2); color: var(--accent); }
  .tag.warning { background: rgba(255,209,102,0.22); color: var(--warn); }
  .tag.blocked { background: rgba(255,92,138,0.22); color: var(--bad); }

  /* Calendar grid */
  .cal-header { display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px; }
  .cal-grid { display: grid; grid-template-columns: repeat(7, 1fr); gap: 5px; }
  .cal-dow { text-align: center; font-size: 10.5px; color: var(--text-dim); font-weight: 700; padding-bottom: 4px; }
  .cal-day {
    aspect-ratio: 1; border-radius: 8px; border: 1px solid var(--border);
    background: transparent; color: var(--text); cursor: pointer;
    display: flex; flex-direction: column; align-items: center; justify-content: center;
    font-size: 12px; gap: 2px;
  }
  .cal-day.empty { border-color: transparent; cursor: default; }
  .cal-day.has-data { background: var(--dl-soft); border-color: var(--dl); font-weight: 700; }
  .cal-day.selected { background: var(--bg-pill-active); color: #fff; border-color: transparent; }
  .cal-dot { width: 5px; height: 5px; border-radius: 50%; background: var(--ul); }

  /* Resources KPIs */
  .kpi-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 16px; }
  @media (max-width: 900px) { .kpi-grid { grid-template-columns: repeat(2, 1fr); } }
  .kpi-val { font-size: 24px; font-weight: 800; margin: 6px 0 8px; font-variant-numeric: tabular-nums; }
  .meter { height: 7px; border-radius: 99px; background: var(--bg-pill); overflow: hidden; }
  .meter-fill { height: 100%; background: linear-gradient(90deg, var(--dl), var(--ul)); transition: width 0.3s ease; }

  /* Settings form */
  .form-row { display: flex; align-items: center; justify-content: space-between; padding: 10px 0; border-bottom: 1px solid var(--border); gap: 16px; }
  .form-row:last-child { border-bottom: none; }
  .form-label { font-size: 13px; font-weight: 600; }
  .form-desc { font-size: 11px; color: var(--text-dim); margin-top: 2px; }
  .empty-state { padding: 28px; text-align: center; color: var(--text-dim); font-size: 12.5px; }

  /* Scrollbars */
  ::-webkit-scrollbar { width: 7px; height: 7px; }
  ::-webkit-scrollbar-thumb { background: var(--border); border-radius: 99px; }
  ::-webkit-scrollbar-track { background: transparent; }
</style>
</head>
<body>
<div class="app-shell">
  <!-- TOP NAVIGATION -->
  <header class="topbar">
    <div class="brand">
      <div class="brand-title"><span class="brand-dot" id="statusDot"></span>NetGuard</div>
      <div class="brand-sub" id="statusText">INITIALIZING...</div>
    </div>
    <nav class="nav-tabs">
      <button class="nav-btn active" data-page="monitor">
        <svg viewBox="0 0 24 24"><path d="M3 17l6-6 4 4 8-8"/><path d="M3 21h18"/></svg>
        Traffic Monitor
      </button>
      <button class="nav-btn" data-page="protect">
        <svg viewBox="0 0 24 24"><path d="M12 3l7 3v6c0 5-3.5 8-7 9-3.5-1-7-4-7-9V6l7-3z"/></svg>
        Protect <span class="badge hidden" id="alertBadge">0</span>
      </button>
      <button class="nav-btn" data-page="connections">
        <svg viewBox="0 0 24 24"><circle cx="6" cy="12" r="2.5"/><circle cx="18" cy="6" r="2.5"/><circle cx="18" cy="18" r="2.5"/><path d="M8.5 11l7-4M8.5 13l7 4"/></svg>
        Connections
      </button>
      <button class="nav-btn" data-page="resources">
        <svg viewBox="0 0 24 24"><rect x="5" y="5" width="14" height="14" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M9 1v4M15 1v4M9 19v4M15 19v4M1 9h4M1 15h4M19 9h4M19 15h4"/></svg>
        Resources
      </button>
      <button class="nav-btn" data-page="settings">
        <svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33h.01a1.65 1.65 0 0 0 .99-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51h.01a1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82v.01a1.65 1.65 0 0 0 1.51.99H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>
        Settings
      </button>
    </nav>
    <div class="topbar-right">
      <button class="icon-btn" id="pauseBtn" title="Pause / Resume live updates">
        <svg viewBox="0 0 24 24" id="pauseIcon"><rect x="6" y="5" width="4" height="14"/><rect x="14" y="5" width="4" height="14"/></svg>
      </button>
      <button class="icon-btn" id="themeBtn" title="Switch Theme (Dark Purple / Light / Cyber)">
        <svg viewBox="0 0 24 24"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>
      </button>
    </div>
  </header>

  <!-- ══ PAGE 1: TRAFFIC MONITOR ═══════════════════════════ -->
  <section class="main-area view-panel active" id="page-monitor">
    <div class="subbar">
      <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
        <button class="pill-btn" id="filterToggleBtn">☰ Filter</button>
        <div class="active-filters" id="activeFilters"></div>
      </div>
      <div class="segmented">
        <button class="seg-btn active" data-subview="graph" title="Traffic Graph">
          <svg viewBox="0 0 24 24"><path d="M3 14c3-8 6 8 9 0s6-6 9-2"/></svg>
        </button>
        <button class="seg-btn" data-subview="usage" title="Usage Breakdown">
          <svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16M15 4v16"/></svg>
        </button>
        <button class="seg-btn" data-subview="calendar" title="Daily History">
          <svg viewBox="0 0 24 24"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 10h18"/></svg>
        </button>
      </div>
      <select class="pill-select" id="windowSelect">
        <option value="60">1 Minute</option>
        <option value="300" selected>5 Minutes</option>
        <option value="900">15 Minutes</option>
        <option value="3600">1 Hour</option>
        <option value="86400">24 Hours</option>
      </select>
    </div>

    <div class="filter-drawer" id="filterDrawer">
      <label>Scope</label>
      <select id="scopeSelect">
        <option value="all">WAN & LAN</option>
        <option value="wan">WAN Only</option>
        <option value="lan">LAN Only</option>
      </select>
      <label>Min Usage</label>
      <select id="minBytesSelect">
        <option value="0">All (0 B)</option>
        <option value="1024">1 KB+</option>
        <option value="102400">100 KB+</option>
        <option value="1048576">1 MB+</option>
        <option value="10485760">10 MB+</option>
        <option value="104857600">100 MB+</option>
      </select>
      <label>Host Search</label>
      <input class="filter-input" id="hostFilterInput" placeholder="domain or IP..." />
      <button class="btn" id="clearFiltersBtn">Clear Filters</button>
    </div>

    <!-- SUBVIEW: GRAPH -->
    <div class="view-panel active" id="subview-graph">
      <div class="graph-wrap">
        <div class="y-scale-wrap">
          <select class="y-scale-select" id="yScaleSelect">
            <option value="0" selected>Auto Scale</option>
            <option value="102400">100 KB/s</option>
            <option value="409600">400 KB/s</option>
            <option value="1048576">1 MB/s</option>
            <option value="5242880">5 MB/s</option>
            <option value="10485760">10 MB/s</option>
            <option value="52428800">50 MB/s</option>
            <option value="104857600">100 MB/s</option>
          </select>
        </div>
        <canvas id="mainGraph"></canvas>
        <div class="graph-tooltip" id="graphTooltip"></div>
        <div class="graph-axis-line" id="graphAxis"></div>
      </div>
    </div>

    <!-- SUBVIEW: 4-COLUMN USAGE BREAKDOWN -->
    <div class="view-panel" id="subview-usage">
      <div class="usage-grid">
        <div class="usage-col">
          <div class="col-title"><span>Apps</span><span id="cntApps">0</span></div>
          <div id="listApps"></div>
        </div>
        <div class="usage-col">
          <div class="col-title"><span>Hosts</span><span id="cntHosts">0</span></div>
          <div id="listHosts"></div>
        </div>
        <div class="usage-col">
          <div class="col-title"><span>Traffic Type</span><span id="cntProtos">0</span></div>
          <div id="listProtos"></div>
        </div>
        <div class="usage-col">
          <div class="col-title"><span>Countries</span><span id="cntCountries">0</span></div>
          <div id="listCountries"></div>
        </div>
      </div>
    </div>

    <!-- SUBVIEW: CALENDAR HISTORY -->
    <div class="view-panel" id="subview-calendar">
      <div class="page-scroll">
        <div class="split-2">
          <div class="card">
            <div class="cal-header">
              <button class="btn" id="calPrev">&lt;</button>
              <div class="card-title" id="calMonthLabel">Month</div>
              <button class="btn" id="calNext">&gt;</button>
            </div>
            <div class="cal-grid" id="calGrid"></div>
          </div>
          <div class="card">
            <div class="card-header">
              <div class="card-title" id="calDayTitle">Daily Breakdown</div>
              <div id="calDayTotals" style="font-size:12px;color:var(--text-muted);font-weight:700;"></div>
            </div>
            <table class="data-table">
              <thead><tr><th>Application</th><th>Download</th><th>Upload</th><th>Total</th></tr></thead>
              <tbody id="calTableBody"></tbody>
            </table>
          </div>
        </div>
      </div>
    </div>

    <!-- SHARED BOTTOM SUMMARY & TIMELINE SCRUBBER -->
    <div class="bottom-dock" id="bottomDock">
      <div class="summary-row">
        <div class="gauge-cluster">
          <div class="stat-side right">
            <div class="stat-big" id="sumDlTotal">0 B</div>
            <div class="stat-sub" id="sumDlSpeed">0 B/s</div>
          </div>
          <div class="arrow-ind dl">↓</div>
          <div class="arc-box">
            <svg viewBox="0 0 132 74">
              <path d="M 14 68 A 52 52 0 0 1 118 68" fill="none" stroke="var(--bg-pill)" stroke-width="8" stroke-linecap="round"/>
              <path id="arcDl" d="M 14 68 A 52 52 0 0 1 118 68" fill="none" stroke="var(--dl)" stroke-width="8" stroke-linecap="round" stroke-dasharray="163.36" stroke-dashoffset="163.36"/>
              <path id="arcUl" d="M 14 68 A 52 52 0 0 1 118 68" fill="none" stroke="var(--ul)" stroke-width="8" stroke-linecap="round" stroke-dasharray="0 163.36" stroke-dashoffset="0"/>
            </svg>
            <div class="arc-center">
              <div class="arc-label">Total</div>
              <div class="arc-total" id="sumGrandTotal">0 B</div>
            </div>
          </div>
          <div class="arrow-ind ul">↑</div>
          <div class="stat-side">
            <div class="stat-big" id="sumUlTotal">0 B</div>
            <div class="stat-sub" id="sumUlSpeed">0 B/s</div>
          </div>
        </div>
        <div class="summary-divider"></div>
        <div class="wan-lan-box">
          <div class="wl-row">
            <div class="wl-tag">WAN</div>
            <div class="wl-val" id="wanTotal">0 B</div>
            <div class="wl-track"><div class="wl-dl" id="wanBarDl" style="width:0%"></div><div class="wl-ul" id="wanBarUl" style="width:0%"></div></div>
          </div>
          <div class="wl-row">
            <div class="wl-tag">LAN</div>
            <div class="wl-val" id="lanTotal">0 B</div>
            <div class="wl-track"><div class="wl-dl" id="lanBarDl" style="width:0%"></div><div class="wl-ul" id="lanBarUl" style="width:0%"></div></div>
          </div>
        </div>
      </div>

      <div class="scrubber-wrap" id="scrubberWrap">
        <div class="scrubber-box">
          <canvas id="miniGraph"></canvas>
          <div class="scrub-mask" id="maskLeft" style="left:0;width:0%;"></div>
          <div class="scrub-mask" id="maskRight" style="right:0;width:0%;"></div>
          <div class="scrub-window" id="scrubWindow" style="left:0%;width:100%;"></div>
        </div>
        <div class="scrub-track">
          <div class="scrub-rail"></div>
          <div class="scrub-handle" id="handleLeft" style="left:0%;"></div>
          <div class="scrub-handle" id="handleRight" style="left:100%;"></div>
          <div class="scrub-times" id="scrubTimes"></div>
        </div>
      </div>
    </div>
  </section>

  <!-- ══ PAGE 2: PROTECT (FIREWALL & ALERTS) ═══════════════ -->
  <section class="main-area view-panel" id="page-protect">
    <div class="page-scroll">
      <div class="split-2">
        <div class="card">
          <div class="card-header">
            <div class="card-title">Firewall Control</div>
            <input class="filter-input" id="fwSearch" placeholder="Search app..." style="width:140px;" />
          </div>
          <table class="data-table">
            <thead><tr><th>App</th><th>Total</th><th>Status</th><th></th></tr></thead>
            <tbody id="fwTableBody"></tbody>
          </table>
        </div>
        <div class="card">
          <div class="card-header">
            <div class="card-title">Security & Traffic Alerts</div>
            <div style="display:flex;gap:8px;">
              <button class="btn" id="markReadBtn">Mark Read</button>
              <button class="btn" id="clearAlertsBtn">Clear</button>
            </div>
          </div>
          <table class="data-table">
            <thead><tr><th>Time</th><th>Type</th><th>App</th><th>Details</th></tr></thead>
            <tbody id="alertsTableBody"></tbody>
          </table>
        </div>
      </div>
    </div>
  </section>

  <!-- ══ PAGE 3: CONNECTIONS SCANNER ═══════════════════════ -->
  <section class="main-area view-panel" id="page-connections">
    <div class="page-scroll">
      <div class="card">
        <div class="card-header">
          <div class="card-title">Active Network Connections <span id="connCount" style="color:var(--text-dim);font-weight:500;"></span></div>
          <div style="display:flex;gap:8px;">
            <input class="filter-input" id="connSearch" placeholder="Filter app / host / port..." />
            <button class="btn" id="refreshConnBtn">Refresh</button>
          </div>
        </div>
        <table class="data-table">
          <thead><tr><th>App</th><th>PID</th><th>Proto</th><th>Service</th><th>Local</th><th>Remote Host</th><th>Country</th><th>State</th><th>Scope</th></tr></thead>
          <tbody id="connTableBody"></tbody>
        </table>
      </div>
    </div>
  </section>

  <!-- ══ PAGE 4: HARDWARE RESOURCES ════════════════════════ -->
  <section class="main-area view-panel" id="page-resources">
    <div class="page-scroll">
      <div class="kpi-grid">
        <div class="card"><div style="font-size:11px;color:var(--text-muted);font-weight:700;">CPU USAGE</div><div class="kpi-val" id="resCpu">0%</div><div class="meter"><div class="meter-fill" id="resCpuBar" style="width:0%"></div></div><div id="resCpuSub" style="font-size:11px;color:var(--text-dim);margin-top:6px;"></div></div>
        <div class="card"><div style="font-size:11px;color:var(--text-muted);font-weight:700;">MEMORY</div><div class="kpi-val" id="resRam">0%</div><div class="meter"><div class="meter-fill" id="resRamBar" style="width:0%"></div></div><div id="resRamSub" style="font-size:11px;color:var(--text-dim);margin-top:6px;"></div></div>
        <div class="card"><div style="font-size:11px;color:var(--text-muted);font-weight:700;">DISK READ</div><div class="kpi-val" id="resDiskR">0 B/s</div><div style="font-size:11px;color:var(--text-dim);">Throughput</div></div>
        <div class="card"><div style="font-size:11px;color:var(--text-muted);font-weight:700;">DISK WRITE</div><div class="kpi-val" id="resDiskW">0 B/s</div><div style="font-size:11px;color:var(--text-dim);">Throughput</div></div>
      </div>
      <div class="card">
        <div class="card-header"><div class="card-title">Network Adapters</div></div>
        <table class="data-table">
          <thead><tr><th>Adapter</th><th>Status</th><th>IPs</th><th>Link</th><th>DL Speed</th><th>UL Speed</th><th>Total In</th><th>Total Out</th></tr></thead>
          <tbody id="nicTableBody"></tbody>
        </table>
      </div>
    </div>
  </section>

  <!-- ══ PAGE 5: SETTINGS ══════════════════════════════════ -->
  <section class="main-area view-panel" id="page-settings">
    <div class="page-scroll" style="max-width:760px;">
      <div class="card">
        <div class="card-header"><div class="card-title">Appearance & Units</div></div>
        <div class="form-row">
          <div><div class="form-label">Theme</div><div class="form-desc">GlassWire Purple Dark, Clean Light, or Cyberpunk Dark</div></div>
          <select class="filter-input" id="setTheme">
            <option value="dark">Dark Purple (GlassWire)</option>
            <option value="light">Clean Light (GlassWire)</option>
            <option value="cyber">Cyberpunk Dark</option>
          </select>
        </div>
        <div class="form-row">
          <div><div class="form-label">Speed Unit</div><div class="form-desc">Bytes (base 1024) or Networking Bits (base 1000)</div></div>
          <select class="filter-input" id="setUnit">
            <option value="MB/s">MB/s (Bytes)</option>
            <option value="Mbps">Mbps (Bits)</option>
          </select>
        </div>
      </div>
      <div class="card">
        <div class="card-header"><div class="card-title">Privacy & Enrichment</div></div>
        <div class="form-row">
          <div><div class="form-label">GeoIP Country Lookup</div><div class="form-desc">Resolves public IPs via cached ip-api.com batch queries (disable for 100% offline mode)</div></div>
          <input type="checkbox" id="setGeo" />
        </div>
        <div class="form-row">
          <div><div class="form-label">Reverse DNS Hostnames</div><div class="form-desc">Resolves remote IPs to domain names in background</div></div>
          <input type="checkbox" id="setDns" />
        </div>
      </div>
      <div class="card">
        <div class="card-header"><div class="card-title">Protect Alerts</div></div>
        <div class="form-row">
          <div><div class="form-label">First-Seen App Alert</div><div class="form-desc">Notify in Protect tab when a new executable accesses the internet</div></div>
          <input type="checkbox" id="setNewApp" />
        </div>
        <div class="form-row">
          <div><div class="form-label">High-Bandwidth Spike Threshold (MB/s)</div><div class="form-desc">0 disables spike alerts (60s cooldown per app)</div></div>
          <input type="number" class="filter-input" id="setSpike" min="0" step="1" style="width:90px;" />
        </div>
        <div style="margin-top:12px;display:flex;justify-content:flex-end;">
          <button class="btn primary" id="saveSettingsBtn">Save Settings</button>
        </div>
      </div>
      <div class="card">
        <div class="card-header"><div class="card-title">Maintenance & Controls</div></div>
        <div style="display:flex;gap:10px;flex-wrap:wrap;">
          <button class="btn" id="clearCacheBtn">Clear DNS / GeoIP Cache</button>
          <button class="btn" id="restartBtn">Restart Monitor</button>
          <button class="btn danger" id="resetDbBtn">Reset Traffic DB</button>
          <button class="btn danger" id="shutdownBtn">Exit App</button>
        </div>
      </div>
    </div>
  </section>
</div>

<script>
const STATE = {
  page: "monitor",
  subview: "graph",
  paused: false,
  windowSec: 300,
  startPct: 0.0,
  endPct: 1.0,
  scope: "all",
  minBytes: 0,
  yScaleMax: 0,
  filterApp: "",
  filterHost: "",
  filterProto: "",
  filterCountry: "",
  expand: { apps: false, hosts: false, protos: false, countries: false },
  settings: { theme: "dark", unit: "MB/s", geo_enabled: true, dns_enabled: true, alert_new_app: true, alert_spike_mbs: 25 },
  lastData: null,
  hoverIdx: -1,
  calYear: new Date().getFullYear(),
  calMonth: new Date().getMonth(),
  calDate: new Date().toISOString().slice(0, 10),
  calDatesMap: {},
};

const THEMES = ["dark", "light", "cyber"];

function cssVar(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, c => ({ "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;" }[c]));
}

function fmtBytes(b, isSpeed = false, unitOverride = null) {
  const unit = unitOverride || STATE.settings.unit || "MB/s";
  const isBits = isSpeed && unit.toLowerCase().includes("bps");
  const suffix = isSpeed && !isBits ? "/s" : "";
  if (!b || b <= 0) return `0 ${isBits ? "bps" : "B"}${suffix}`;
  const base = isBits ? 1000 : 1024;
  const val = isBits ? b * 8 : b;
  const names = isBits ? ["bps","Kbps","Mbps","Gbps","Tbps"] : ["B","KB","MB","GB","TB"];
  const i = Math.min(Math.floor(Math.log(val) / Math.log(base)), names.length - 1);
  const num = val / Math.pow(base, Math.max(0, i));
  return `${num >= 100 ? num.toFixed(0) : num >= 10 ? num.toFixed(1) : num.toFixed(2)} ${names[Math.max(0, i)]}${suffix}`;
}

function fmtClock(ts) {
  const d = new Date(ts * 1000);
  return d.toLocaleTimeString([], { hour12: false, hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

function countryFlag(code) {
  if (!code || code === "LAN") return "🏠";
  if (code === "UNK" || code.length !== 2) return "🌐";
  const base = 0x1F1E6;
  return String.fromCodePoint(base + code.charCodeAt(0) - 65, base + code.charCodeAt(1) - 65);
}

function avatarColor(str) {
  let h = 0;
  for (let i = 0; i < str.length; i++) h = (h * 31 + str.charCodeAt(i)) >>> 0;
  const palette = ["#4f8cff","#e056fd","#20bf6b","#fa8231","#eb3b5a","#0fb9b1","#8854d0","#3867d6","#f7b731"];
  return palette[h % palette.length];
}

function appGlyph(name) {
  const n = name.toLowerCase();
  if (n.includes("chrome")) return "C";
  if (n.includes("firefox")) return "F";
  if (n.includes("edge")) return "E";
  if (n.includes("spotify")) return "♪";
  if (n.includes("telegram")) return "✈";
  if (n.includes("discord")) return "D";
  if (n.includes("system")) return "S";
  if (n.includes("python")) return "Py";
  return (name[0] || "?").toUpperCase();
}

// ── Monotone Cubic Spline (smooth GlassWire curves, zero negative overshoot) ──
function buildMonotonePath(ctx, pts, baselineY) {
  const n = pts.length;
  if (n === 0) return;
  if (n === 1) {
    ctx.beginPath();
    ctx.moveTo(pts[0].x, baselineY);
    ctx.lineTo(pts[0].x, pts[0].y);
    ctx.lineTo(pts[0].x, baselineY);
    ctx.closePath();
    return;
  }
  const dx = [], dy = [], m = [], t = new Array(n).fill(0);
  for (let i = 0; i < n - 1; i++) {
    const d = pts[i + 1].x - pts[i].x || 1e-6;
    dx.push(d);
    dy.push(pts[i + 1].y - pts[i].y);
    m.push(dy[i] / d);
  }
  t[0] = m[0];
  t[n - 1] = m[n - 2];
  for (let i = 1; i < n - 1; i++) {
    if (m[i - 1] * m[i] <= 0) t[i] = 0;
    else t[i] = (m[i - 1] + m[i]) * 0.5;
  }
  for (let i = 0; i < n - 1; i++) {
    if (Math.abs(m[i]) < 1e-9) { t[i] = 0; t[i + 1] = 0; continue; }
    const a = t[i] / m[i], b = t[i + 1] / m[i];
    const s = a * a + b * b;
    if (s > 9) {
      const k = 3 / Math.sqrt(s);
      t[i] = k * a * m[i];
      t[i + 1] = k * b * m[i];
    }
  }
  ctx.beginPath();
  ctx.moveTo(pts[0].x, baselineY);
  ctx.lineTo(pts[0].x, pts[0].y);
  for (let i = 0; i < n - 1; i++) {
    const d = dx[i];
    ctx.bezierCurveTo(
      pts[i].x + d / 3, pts[i].y + t[i] * d / 3,
      pts[i + 1].x - d / 3, pts[i + 1].y - t[i + 1] * d / 3,
      pts[i + 1].x, pts[i + 1].y
    );
  }
  ctx.lineTo(pts[n - 1].x, baselineY);
  ctx.closePath();
}

function drawSplineChart(canvas, timeline, opts = {}) {
  const rect = canvas.getBoundingClientRect();
  if (rect.width < 10 || rect.height < 10) return null;
  const dpr = window.devicePixelRatio || 1;
  const w = Math.round(rect.width), h = Math.round(rect.height);
  if (canvas.width !== w * dpr || canvas.height !== h * dpr) {
    canvas.width = w * dpr;
    canvas.height = h * dpr;
  }
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);

  if (!timeline || timeline.length < 2) return null;

  let maxVal = opts.fixedMax || 0;
  if (!maxVal) {
    for (const p of timeline) maxVal = Math.max(maxVal, p.dl, p.ul);
    maxVal = Math.max(maxVal * 1.18, 10240); // min 10 KB/s scale
  }

  const topPad = opts.mini ? 4 : 28;
  const botPad = 0;
  const plotH = h - topPad - botPad;

  // Horizontal subtle grid lines
  if (!opts.mini) {
    ctx.strokeStyle = cssVar("--border");
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(0, topPad);
    ctx.lineTo(w, topPad);
    ctx.stroke();
  }

  const dlPts = timeline.map((p, i) => ({
    x: (i / (timeline.length - 1)) * w,
    y: h - botPad - Math.min(1, p.dl / maxVal) * plotH,
  }));
  const ulPts = timeline.map((p, i) => ({
    x: (i / (timeline.length - 1)) * w,
    y: h - botPad - Math.min(1, p.ul / maxVal) * plotH,
  }));

  // Download area
  const gDl = ctx.createLinearGradient(0, topPad, 0, h);
  gDl.addColorStop(0, cssVar("--dl-fill-top"));
  gDl.addColorStop(1, cssVar("--dl-fill-bot"));
  buildMonotonePath(ctx, dlPts, h);
  ctx.fillStyle = gDl;
  ctx.fill();

  // Upload area
  const gUl = ctx.createLinearGradient(0, topPad, 0, h);
  gUl.addColorStop(0, cssVar("--ul-fill-top"));
  gUl.addColorStop(1, cssVar("--ul-fill-bot"));
  buildMonotonePath(ctx, ulPts, h);
  ctx.fillStyle = gUl;
  ctx.fill();

  // Crisp top glow strokes on main graph
  if (!opts.mini) {
    ctx.lineWidth = 1.6;
    ctx.strokeStyle = cssVar("--dl");
    ctx.beginPath();
    dlPts.forEach((p, i) => i === 0 ? ctx.moveTo(p.x, p.y) : ctx.lineTo(p.x, p.y));
    ctx.stroke();

    ctx.strokeStyle = cssVar("--ul");
    ctx.beginPath();
    ulPts.forEach((p, i) => i === 0 ? ctx.moveTo(p.x, p.y) : ctx.lineTo(p.x, p.y));
    ctx.stroke();
  }

  // Hover crosshair
  if (!opts.mini && opts.hoverIdx >= 0 && opts.hoverIdx < timeline.length) {
    const dp = dlPts[opts.hoverIdx];
    const up = ulPts[opts.hoverIdx];
    ctx.strokeStyle = "rgba(255,255,255,0.4)";
    ctx.setLineDash([4, 4]);
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(dp.x, topPad);
    ctx.lineTo(dp.x, h);
    ctx.stroke();
    ctx.setLineDash([]);
    [ [dp, cssVar("--dl")], [up, cssVar("--ul")] ].forEach(([pt, col]) => {
      ctx.beginPath();
      ctx.arc(pt.x, pt.y, 4.5, 0, Math.PI * 2);
      ctx.fillStyle = col;
      ctx.fill();
      ctx.lineWidth = 2;
      ctx.strokeStyle = "#fff";
      ctx.stroke();
    });
  }

  return { maxVal, dlPts, ulPts };
}

function renderGraphs() {
  const data = STATE.lastData;
  if (!data) return;
  const tl = data.timeline || [];

  // Sliced timeline for main graph according to scrubber handles
  const i0 = Math.floor(STATE.startPct * (tl.length - 1));
  const i1 = Math.max(i0 + 2, Math.ceil(STATE.endPct * tl.length));
  const sliced = tl.slice(i0, i1);

  if (STATE.page === "monitor" && STATE.subview === "graph") {
    const meta = drawSplineChart(document.getElementById("mainGraph"), sliced, {
      fixedMax: STATE.yScaleMax || 0,
      hoverIdx: STATE.hoverIdx,
    });
    if (meta && STATE.yScaleMax === 0) {
      const sel = document.getElementById("yScaleSelect");
      sel.options[0].textContent = `Auto (${fmtBytes(meta.maxVal, true)})`;
    }
    const axis = document.getElementById("graphAxis");
    if (sliced.length >= 2) {
      const ticks = 6;
      const html = [];
      for (let i = 0; i < ticks; i++) {
        const idx = Math.round((i / (ticks - 1)) * (sliced.length - 1));
        html.push(`<span>${fmtClock(sliced[idx].ts)}</span>`);
      }
      axis.innerHTML = html.join("");
    }
  }

  // Mini scrubber graph always shows full window
  drawSplineChart(document.getElementById("miniGraph"), tl, { mini: true });
  const st = document.getElementById("scrubTimes");
  if (tl.length >= 2) {
    const marks = [0, 0.33, 0.66, 1].map(f => fmtClock(tl[Math.round(f * (tl.length - 1))].ts));
    st.innerHTML = marks.map(m => `<span>${m}</span>`).join("");
  }
}

function renderSummary(s) {
  document.getElementById("sumDlTotal").textContent = fmtBytes(s.dl_total, false);
  document.getElementById("sumDlSpeed").textContent = fmtBytes(s.dl_speed, true);
  document.getElementById("sumUlTotal").textContent = fmtBytes(s.ul_total, false);
  document.getElementById("sumUlSpeed").textContent = fmtBytes(s.ul_speed, true);
  document.getElementById("sumGrandTotal").textContent = fmtBytes(s.total, false);

  const arcLen = 163.36;
  const tot = s.total || 0;
  const dlFrac = tot > 0 ? s.dl_total / tot : 0;
  const ulFrac = tot > 0 ? s.ul_total / tot : 0;
  document.getElementById("arcDl").setAttribute("stroke-dasharray", `${(dlFrac * arcLen).toFixed(2)} ${arcLen}`);
  document.getElementById("arcDl").setAttribute("stroke-dashoffset", "0");
  document.getElementById("arcUl").setAttribute("stroke-dasharray", `${(ulFrac * arcLen).toFixed(2)} ${arcLen}`);
  document.getElementById("arcUl").setAttribute("stroke-dashoffset", `${(-(dlFrac * arcLen)).toFixed(2)}`);

  document.getElementById("wanTotal").textContent = fmtBytes(s.wan_total, false);
  document.getElementById("lanTotal").textContent = fmtBytes(s.lan_total, false);
  const maxWL = Math.max(s.wan_total, s.lan_total, 1);
  document.getElementById("wanBarDl").style.width = `${(s.wan_dl / maxWL) * 100}%`;
  document.getElementById("wanBarUl").style.width = `${(s.wan_ul / maxWL) * 100}%`;
  document.getElementById("lanBarDl").style.width = `${(s.lan_dl / maxWL) * 100}%`;
  document.getElementById("lanBarUl").style.width = `${(s.lan_ul / maxWL) * 100}%`;
}

function renderColumn(elId, countId, items, kind, blockedMap) {
  const el = document.getElementById(elId);
  document.getElementById(countId).textContent = items.length;
  if (!items.length) {
    el.innerHTML = `<div class="empty-state">No traffic in range</div>`;
    return;
  }
  const maxT = Math.max(...items.map(x => x.total), 1);
  const limit = STATE.expand[kind] ? 60 : 8;
  const shown = items.slice(0, limit);
  const rows = shown.map(it => {
    const dlW = (it.dl / maxT) * 100;
    const ulW = (it.ul / maxT) * 100;
    let lead = "", label = "", sub = "", isSel = false, clickAttr = "";
    if (kind === "apps") {
      isSel = STATE.filterApp === it.name;
      const isBlocked = it.name in blockedMap;
      lead = `<span class="app-avatar" style="background:${avatarColor(it.name)}">${esc(appGlyph(it.name))}</span>`;
      label = it.name;
      const liveSpd = (it.dl_speed + it.ul_speed) > 0 ? `${fmtBytes(it.dl_speed + it.ul_speed, true)}` : "idle";
      const blkBtn = it.name === "[SYSTEM/OTHER/VPN]" ? "" :
        `<button class="mini-block-btn ${isBlocked ? "blocked" : ""}" onclick="event.stopPropagation();toggleBlock(${JSON.stringify(it.name)}, ${!isBlocked})">${isBlocked ? "BLOCKED" : "Block"}</button>`;
      sub = `<span>${liveSpd}</span>${blkBtn}`;
      clickAttr = `onclick="toggleFilter('filterApp', ${JSON.stringify(it.name)})"`;
    } else if (kind === "hosts") {
      isSel = STATE.filterHost === it.host || STATE.filterHost === it.ip;
      lead = `<span class="flag-badge">${countryFlag(it.code)}</span>`;
      label = it.host || it.ip;
      sub = `<span>${esc(it.app || "")}</span><span>${esc(it.ip)}</span>`;
      clickAttr = `onclick="toggleFilter('filterHost', ${JSON.stringify(it.ip)})"`;
    } else if (kind === "protos") {
      isSel = STATE.filterProto === it.name;
      label = it.name;
      sub = `<span>↓ ${fmtBytes(it.dl)}</span><span>↑ ${fmtBytes(it.ul)}</span>`;
      clickAttr = `onclick="toggleFilter('filterProto', ${JSON.stringify(it.name)})"`;
    } else {
      isSel = STATE.filterCountry === it.name;
      lead = `<span class="flag-badge">${countryFlag(it.code)}</span>`;
      label = it.name;
      sub = `<span>↓ ${fmtBytes(it.dl)}</span><span>↑ ${fmtBytes(it.ul)}</span>`;
      clickAttr = `onclick="toggleFilter('filterCountry', ${JSON.stringify(it.name)})"`;
    }
    return `
      <div class="col-item ${isSel ? "selected" : ""}" ${clickAttr}>
        <div class="col-item-top">
          ${lead}
          <span class="item-name" title="${esc(label)}">${esc(label)}</span>
          <span class="item-val">${fmtBytes(it.total)}</span>
        </div>
        <div class="item-bars"><div class="bar-dl" style="width:${dlW.toFixed(1)}%"></div><div class="bar-ul" style="width:${ulW.toFixed(1)}%"></div></div>
        <div class="item-sub">${sub}</div>
      </div>`;
  });
  if (items.length > 8) {
    rows.push(`<button class="more-link" onclick="STATE.expand.${kind}=!STATE.expand.${kind};renderUsage();">${STATE.expand[kind] ? "Show less" : `+${items.length - 8} more`}</button>`);
  }
  el.innerHTML = rows.join("");
}

function renderUsage() {
  const d = STATE.lastData;
  if (!d) return;
  const blk = d.blocked || {};
  renderColumn("listApps", "cntApps", d.apps || [], "apps", blk);
  renderColumn("listHosts", "cntHosts", d.hosts || [], "hosts", blk);
  renderColumn("listProtos", "cntProtos", d.protos || [], "protos", blk);
  renderColumn("listCountries", "cntCountries", d.countries || [], "countries", blk);
}

function renderFilterChips() {
  const chips = [];
  if (STATE.scope !== "all") chips.push(["scope", `Scope: ${STATE.scope.toUpperCase()}`]);
  if (STATE.filterApp) chips.push(["filterApp", `App: ${STATE.filterApp}`]);
  if (STATE.filterHost) chips.push(["filterHost", `Host: ${STATE.filterHost}`]);
  if (STATE.filterProto) chips.push(["filterProto", `Type: ${STATE.filterProto}`]);
  if (STATE.filterCountry) chips.push(["filterCountry", `Country: ${STATE.filterCountry}`]);
  document.getElementById("activeFilters").innerHTML = chips.map(([k, label]) =>
    `<span class="filter-chip" onclick="clearOneFilter('${k}')">${esc(label)} ✕</span>`
  ).join("");
}

function clearOneFilter(k) {
  if (k === "scope") { STATE.scope = "all"; document.getElementById("scopeSelect").value = "all"; }
  else { STATE[k] = ""; if (k === "filterHost") document.getElementById("hostFilterInput").value = ""; }
  renderFilterChips();
  pollState();
}

function toggleFilter(key, val) {
  STATE[key] = STATE[key] === val ? "" : val;
  renderFilterChips();
  pollState();
}

function updateStatus(st, unread) {
  const dot = document.getElementById("statusDot");
  const txt = document.getElementById("statusText");
  if (st.error) {
    dot.className = "brand-dot err";
    txt.textContent = "RUN AS ADMINISTRATOR";
  } else if (st.flow_active) {
    dot.className = "brand-dot";
    txt.textContent = "IPv4+IPv6 • FLOW+CONN";
  } else {
    dot.className = "brand-dot warn";
    txt.textContent = "IPv4+IPv6 • CONN MODE";
  }
  const badge = document.getElementById("alertBadge");
  if (unread > 0) { badge.textContent = unread > 99 ? "99+" : unread; badge.classList.remove("hidden"); }
  else badge.classList.add("hidden");
}

function applyTheme(theme) {
  STATE.settings.theme = theme;
  document.documentElement.setAttribute("data-theme", theme);
  renderGraphs();
}

async function pollState() {
  if (STATE.paused && STATE.lastData) return;
  const qs = new URLSearchParams({
    window: STATE.windowSec,
    start_pct: STATE.startPct.toFixed(4),
    end_pct: STATE.endPct.toFixed(4),
    scope: STATE.scope,
    filter_app: STATE.filterApp,
    filter_host: STATE.filterHost,
    filter_proto: STATE.filterProto,
    filter_country: STATE.filterCountry,
    min_bytes: STATE.minBytes,
  });
  try {
    const res = await fetch(`/api/state?${qs}`);
    const data = await res.json();
    STATE.lastData = data;
    if (data.settings && data.settings.theme !== STATE.settings.theme) {
      STATE.settings = data.settings;
      applyTheme(data.settings.theme);
    } else if (data.settings) {
      STATE.settings = data.settings;
    }
    updateStatus(data.status, data.unread_alerts);
    if (STATE.page === "monitor") {
      renderSummary(data.summary);
      renderGraphs();
      if (STATE.subview === "usage") renderUsage();
    } else if (STATE.page === "protect") {
      renderFirewallTable();
    }
  } catch (err) {
    document.getElementById("statusDot").className = "brand-dot err";
    document.getElementById("statusText").textContent = "DISCONNECTED";
  }
}

// ── Firewall & Protect ──────────────────────────────────────
async function toggleBlock(name, block) {
  await fetch("/api/block", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, block }),
  });
  await pollState();
  if (STATE.page === "protect") loadEvents();
}

function renderFirewallTable() {
  const d = STATE.lastData;
  if (!d) return;
  const q = (document.getElementById("fwSearch").value || "").toLowerCase();
  const blk = d.blocked || {};
  const map = {};
  (d.all_time_apps || []).forEach(a => { if (a.name !== "[SYSTEM/OTHER/VPN]") map[a.name] = a.total; });
  Object.keys(blk).forEach(n => { if (!(n in map)) map[n] = 0; });
  const list = Object.entries(map)
    .filter(([n]) => !q || n.toLowerCase().includes(q))
    .sort((a, b) => (b[0] in blk) - (a[0] in blk) || b[1] - a[1]);
  document.getElementById("fwTableBody").innerHTML = list.length ? list.map(([name, tot]) => {
    const isB = name in blk;
    return `<tr>
      <td><div style="display:flex;align-items:center;gap:8px;"><span class="app-avatar" style="background:${avatarColor(name)}">${esc(appGlyph(name))}</span><b>${esc(name)}</b></div></td>
      <td>${fmtBytes(tot)}</td>
      <td>${isB ? `<span class="tag blocked">Blocked</span>` : `<span class="tag lan">Allowed</span>`}</td>
      <td style="text-align:right;"><button class="btn ${isB ? "" : "danger"}" onclick="toggleBlock(${JSON.stringify(name)}, ${!isB})">${isB ? "Unblock" : "Block"}</button></td>
    </tr>`;
  }).join("") : `<tr><td colspan="4" class="empty-state">No apps found</td></tr>`;
}

async function loadEvents() {
  const res = await fetch("/api/events");
  const data = await res.json();
  document.getElementById("alertsTableBody").innerHTML = data.items.length ? data.items.map(e => `
    <tr style="${e.is_read ? "" : "font-weight:700;"}">
      <td style="white-space:nowrap;color:var(--text-muted);">${new Date(e.ts * 1000).toLocaleString()}</td>
      <td><span class="tag ${esc(e.severity)}">${esc(e.type)}</span></td>
      <td>${esc(e.app)}</td>
      <td>${esc(e.detail)}</td>
    </tr>`).join("") : `<tr><td colspan="4" class="empty-state">No alerts logged yet</td></tr>`;
  updateStatus(STATE.lastData ? STATE.lastData.status : {}, data.unread);
}

// ── Connections Scanner ─────────────────────────────────────
async function loadConnections() {
  const res = await fetch("/api/connections");
  const data = await res.json();
  const q = (document.getElementById("connSearch").value || "").toLowerCase();
  const items = (data.items || []).filter(c =>
    !q || `${c.app} ${c.host} ${c.remote} ${c.service} ${c.country}`.toLowerCase().includes(q)
  );
  document.getElementById("connCount").textContent = `(${items.length} shown / ${data.total || 0} total)`;
  document.getElementById("connTableBody").innerHTML = items.length ? items.map(c => `
    <tr>
      <td><b>${esc(c.app)}</b></td>
      <td>${c.pid || "-"}</td>
      <td>${esc(c.proto)}</td>
      <td>${esc(c.service)}</td>
      <td style="color:var(--text-muted);">${esc(c.local)}</td>
      <td title="${esc(c.remote)}">${esc(c.host)}</td>
      <td>${countryFlag(c.code)} ${esc(c.country)}</td>
      <td>${esc(c.state)}</td>
      <td><span class="tag ${c.scope.toLowerCase()}">${c.scope}</span></td>
    </tr>`).join("") : `<tr><td colspan="9" class="empty-state">No matching connections</td></tr>`;
}

// ── Resources Tab ───────────────────────────────────────────
async function loadResources() {
  const res = await fetch("/api/resources");
  const d = await res.json();
  document.getElementById("resCpu").textContent = `${d.cpu_percent.toFixed(1)}%`;
  document.getElementById("resCpuBar").style.width = `${d.cpu_percent}%`;
  document.getElementById("resCpuSub").textContent = `${d.cpu_cores} logical cores`;
  document.getElementById("resRam").textContent = `${d.ram_percent.toFixed(1)}%`;
  document.getElementById("resRamBar").style.width = `${d.ram_percent}%`;
  document.getElementById("resRamSub").textContent = `${fmtBytes(d.ram_used)} / ${fmtBytes(d.ram_total)}`;
  document.getElementById("resDiskR").textContent = fmtBytes(d.disk_read_speed, true);
  document.getElementById("resDiskW").textContent = fmtBytes(d.disk_write_speed, true);
  document.getElementById("nicTableBody").innerHTML = (d.nics || []).map(n => `
    <tr>
      <td><b>${esc(n.name)}</b></td>
      <td><span class="tag ${n.is_up ? "lan" : "blocked"}">${n.is_up ? "UP" : "DOWN"}</span></td>
      <td style="color:var(--text-muted);font-size:11px;">${esc((n.ips || []).join(", ") || "-")}</td>
      <td>${n.speed_mbps ? `${n.speed_mbps} Mbps` : "-"}</td>
      <td style="color:var(--dl);font-weight:700;">${fmtBytes(n.dl_speed, true)}</td>
      <td style="color:var(--ul);font-weight:700;">${fmtBytes(n.ul_speed, true)}</td>
      <td>${fmtBytes(n.bytes_recv)}</td>
      <td>${fmtBytes(n.bytes_sent)}</td>
    </tr>`).join("");
}

// ── Calendar History ────────────────────────────────────────
async function loadCalendar() {
  const res = await fetch(`/api/calendar?date=${STATE.calDate}`);
  const d = await res.json();
  STATE.calDatesMap = {};
  (d.dates || []).forEach(x => STATE.calDatesMap[x.date] = x);
  renderCalendarGrid();
  const rows = d.usage || [];
  let tDl = 0, tUl = 0;
  rows.forEach(r => { tDl += r.dl; tUl += r.ul; });
  document.getElementById("calDayTitle").textContent = `Usage on ${STATE.calDate}`;
  document.getElementById("calDayTotals").textContent = `↓ ${fmtBytes(tDl)}  •  ↑ ${fmtBytes(tUl)}  •  Total ${fmtBytes(tDl + tUl)}`;
  document.getElementById("calTableBody").innerHTML = rows.length ? rows.map(r => `
    <tr>
      <td><b>${esc(r.name)}</b></td>
      <td style="color:var(--dl);">${fmtBytes(r.dl)}</td>
      <td style="color:var(--ul);">${fmtBytes(r.ul)}</td>
      <td><b>${fmtBytes(r.dl + r.ul)}</b></td>
    </tr>`).join("") : `<tr><td colspan="4" class="empty-state">No data recorded on ${STATE.calDate}</td></tr>`;
}

function renderCalendarGrid() {
  const y = STATE.calYear, m = STATE.calMonth;
  const label = new Date(y, m, 1).toLocaleDateString([], { month: "long", year: "numeric" });
  document.getElementById("calMonthLabel").textContent = label;
  const firstDow = new Date(y, m, 1).getDay();
  const days = new Date(y, m + 1, 0).getDate();
  const cells = ["Sun","Mon","Tue","Wed","Thu","Fri","Sat"].map(d => `<div class="cal-dow">${d}</div>`);
  for (let i = 0; i < firstDow; i++) cells.push(`<div class="cal-day empty"></div>`);
  for (let day = 1; day <= days; day++) {
    const ds = `${y}-${String(m + 1).padStart(2,"0")}-${String(day).padStart(2,"0")}`;
    const has = ds in STATE.calDatesMap;
    const sel = ds === STATE.calDate;
    cells.push(`<button class="cal-day ${has ? "has-data" : ""} ${sel ? "selected" : ""}" onclick="STATE.calDate='${ds}';loadCalendar();">${day}${has ? `<span class="cal-dot"></span>` : ""}</button>`);
  }
  document.getElementById("calGrid").innerHTML = cells.join("");
}

// ── Settings Sync ───────────────────────────────────────────
async function loadSettingsUI() {
  const res = await fetch("/api/settings");
  const s = await res.json();
  STATE.settings = s;
  document.getElementById("setTheme").value = s.theme;
  document.getElementById("setUnit").value = s.unit;
  document.getElementById("setGeo").checked = !!s.geo_enabled;
  document.getElementById("setDns").checked = !!s.dns_enabled;
  document.getElementById("setNewApp").checked = !!s.alert_new_app;
  document.getElementById("setSpike").value = s.alert_spike_mbs ?? 25;
}

// ── Timeline Scrubber Dragging ──────────────────────────────
function updateScrubberUI() {
  document.getElementById("handleLeft").style.left = `${STATE.startPct * 100}%`;
  document.getElementById("handleRight").style.left = `${STATE.endPct * 100}%`;
  document.getElementById("maskLeft").style.width = `${STATE.startPct * 100}%`;
  document.getElementById("maskRight").style.width = `${(1 - STATE.endPct) * 100}%`;
  const win = document.getElementById("scrubWindow");
  win.style.left = `${STATE.startPct * 100}%`;
  win.style.width = `${(STATE.endPct - STATE.startPct) * 100}%`;
}

function initScrubber() {
  const wrap = document.getElementById("scrubberWrap");
  let mode = null, startX = 0, initStart = 0, initEnd = 1;
  const startDrag = (m, e) => { mode = m; startX = e.clientX; initStart = STATE.startPct; initEnd = STATE.endPct; e.preventDefault(); };
  document.getElementById("handleLeft").addEventListener("mousedown", e => startDrag("left", e));
  document.getElementById("handleRight").addEventListener("mousedown", e => startDrag("right", e));
  document.getElementById("scrubWindow").addEventListener("mousedown", e => startDrag("pan", e));
  window.addEventListener("mousemove", e => {
    if (!mode) return;
    const dx = (e.clientX - startX) / (wrap.getBoundingClientRect().width || 1);
    if (mode === "left") STATE.startPct = Math.max(0, Math.min(initEnd - 0.04, initStart + dx));
    else if (mode === "right") STATE.endPct = Math.min(1, Math.max(initStart + 0.04, initEnd + dx));
    else {
      const span = initEnd - initStart;
      const ns = Math.max(0, Math.min(1 - span, initStart + dx));
      STATE.startPct = ns;
      STATE.endPct = ns + span;
    }
    updateScrubberUI();
    renderGraphs();
  });
  window.addEventListener("mouseup", () => { if (mode) { mode = null; pollState(); } });
}

// ── Graph Hover Tooltip ─────────────────────────────────────
function initGraphHover() {
  const canvas = document.getElementById("mainGraph");
  const tt = document.getElementById("graphTooltip");
  canvas.addEventListener("mousemove", e => {
    const tl = STATE.lastData?.timeline || [];
    if (tl.length < 2) return;
    const i0 = Math.floor(STATE.startPct * (tl.length - 1));
    const i1 = Math.max(i0 + 2, Math.ceil(STATE.endPct * tl.length));
    const sliced = tl.slice(i0, i1);
    const rect = canvas.getBoundingClientRect();
    const x = e.clientX - rect.left;
    const idx = Math.max(0, Math.min(sliced.length - 1, Math.round((x / rect.width) * (sliced.length - 1))));
    STATE.hoverIdx = idx;
    const p = sliced[idx];
    tt.style.display = "block";
    tt.innerHTML = `
      <div style="font-weight:700;margin-bottom:4px;">${fmtClock(p.ts)}</div>
      <div class="tt-row"><span><span class="tt-dot" style="background:var(--dl)"></span>Download</span><b>${fmtBytes(p.dl, true)}</b></div>
      <div class="tt-row"><span><span class="tt-dot" style="background:var(--ul)"></span>Upload</span><b>${fmtBytes(p.ul, true)}</b></div>
      ${p.top_app ? `<div style="margin-top:4px;font-size:10.5px;opacity:0.78;">Top: ${esc(p.top_app)}</div>` : ""}`;
    const tx = Math.min(rect.width - 175, Math.max(10, x + 14));
    tt.style.left = `${tx}px`;
    tt.style.top = `36px`;
    renderGraphs();
  });
  canvas.addEventListener("mouseleave", () => {
    STATE.hoverIdx = -1;
    tt.style.display = "none";
    renderGraphs();
  });
}

// ── Navigation & Events ─────────────────────────────────────
document.querySelectorAll(".nav-btn").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".nav-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    STATE.page = btn.dataset.page;
    document.querySelectorAll(".app-shell > .view-panel").forEach(p => p.classList.remove("active"));
    document.getElementById(`page-${STATE.page}`).classList.add("active");
    if (STATE.page === "monitor") pollState();
    if (STATE.page === "protect") { renderFirewallTable(); loadEvents(); }
    if (STATE.page === "connections") loadConnections();
    if (STATE.page === "resources") loadResources();
    if (STATE.page === "settings") loadSettingsUI();
  });
});

document.querySelectorAll(".seg-btn").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".seg-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    STATE.subview = btn.dataset.subview;
    document.querySelectorAll("#page-monitor .view-panel").forEach(v => v.classList.remove("active"));
    document.getElementById(`subview-${STATE.subview}`).classList.add("active");
    document.getElementById("bottomDock").style.display = STATE.subview === "calendar" ? "none" : "block";
    if (STATE.subview === "calendar") loadCalendar();
    else { renderGraphs(); if (STATE.subview === "usage") renderUsage(); }
  });
});

document.getElementById("filterToggleBtn").addEventListener("click", () => {
  document.getElementById("filterDrawer").classList.toggle("open");
});
document.getElementById("scopeSelect").addEventListener("change", e => { STATE.scope = e.target.value; renderFilterChips(); pollState(); });
document.getElementById("minBytesSelect").addEventListener("change", e => { STATE.minBytes = Number(e.target.value) || 0; pollState(); });
document.getElementById("hostFilterInput").addEventListener("input", e => { STATE.filterHost = e.target.value.trim(); renderFilterChips(); });
document.getElementById("clearFiltersBtn").addEventListener("click", () => {
  STATE.scope = "all"; STATE.minBytes = 0; STATE.filterApp = ""; STATE.filterHost = ""; STATE.filterProto = ""; STATE.filterCountry = "";
  document.getElementById("scopeSelect").value = "all";
  document.getElementById("minBytesSelect").value = "0";
  document.getElementById("hostFilterInput").value = "";
  renderFilterChips();
  pollState();
});
document.getElementById("windowSelect").addEventListener("change", e => {
  STATE.windowSec = Number(e.target.value) || 300;
  STATE.startPct = 0; STATE.endPct = 1; updateScrubberUI(); pollState();
});
document.getElementById("yScaleSelect").addEventListener("change", e => { STATE.yScaleMax = Number(e.target.value) || 0; renderGraphs(); });
document.getElementById("pauseBtn").addEventListener("click", () => {
  STATE.paused = !STATE.paused;
  document.getElementById("pauseIcon").innerHTML = STATE.paused
    ? `<polygon points="7,5 19,12 7,19"/>`
    : `<rect x="6" y="5" width="4" height="14"/><rect x="14" y="5" width="4" height="14"/>`;
});
document.getElementById("themeBtn").addEventListener("click", async () => {
  const next = THEMES[(THEMES.indexOf(STATE.settings.theme) + 1) % THEMES.length];
  applyTheme(next);
  await fetch("/api/settings", { method:"POST", headers:{"Content-Type":"application/json"}, body: JSON.stringify({ theme: next }) });
});
document.getElementById("fwSearch").addEventListener("input", renderFirewallTable);
document.getElementById("markReadBtn").addEventListener("click", async () => { await fetch("/api/events/read", { method:"POST" }); loadEvents(); });
document.getElementById("clearAlertsBtn").addEventListener("click", async () => { await fetch("/api/events/clear", { method:"POST" }); loadEvents(); });
document.getElementById("connSearch").addEventListener("input", loadConnections);
document.getElementById("refreshConnBtn").addEventListener("click", loadConnections);
document.getElementById("calPrev").addEventListener("click", () => {
  STATE.calMonth--; if (STATE.calMonth < 0) { STATE.calMonth = 11; STATE.calYear--; } renderCalendarGrid();
});
document.getElementById("calNext").addEventListener("click", () => {
  STATE.calMonth++; if (STATE.calMonth > 11) { STATE.calMonth = 0; STATE.calYear++; } renderCalendarGrid();
});
document.getElementById("saveSettingsBtn").addEventListener("click", async () => {
  const payload = {
    theme: document.getElementById("setTheme").value,
    unit: document.getElementById("setUnit").value,
    geo_enabled: document.getElementById("setGeo").checked,
    dns_enabled: document.getElementById("setDns").checked,
    alert_new_app: document.getElementById("setNewApp").checked,
    alert_spike_mbs: Number(document.getElementById("setSpike").value) || 0,
  };
  await fetch("/api/settings", { method:"POST", headers:{"Content-Type":"application/json"}, body: JSON.stringify(payload) });
  applyTheme(payload.theme);
  pollState();
});
document.getElementById("clearCacheBtn").addEventListener("click", async () => {
  await fetch("/api/cache/clear", { method:"POST" });
  alert("DNS & GeoIP caches cleared.");
});
document.getElementById("resetDbBtn").addEventListener("click", async () => {
  if (!confirm("Reset all traffic totals, timeline history, and firewall blocks?")) return;
  await fetch("/api/reset", { method:"POST" });
  pollState();
});
document.getElementById("restartBtn").addEventListener("click", async () => {
  await fetch("/api/restart", { method:"POST" });
  setTimeout(() => location.reload(), 1800);
});
document.getElementById("shutdownBtn").addEventListener("click", async () => {
  if (!confirm("Stop monitoring and exit NetGuard?")) return;
  await fetch("/api/shutdown", { method:"POST" });
  document.body.innerHTML = `<div style="display:flex;height:100vh;align-items:center;justify-content:center;font-family:sans-serif;color:#ccc;background:#111;">NetGuard stopped. You can close this window.</div>`;
});

window.addEventListener("resize", () => renderGraphs());

initScrubber();
initGraphHover();
loadSettingsUI().then(() => applyTheme(STATE.settings.theme));
pollState();
setInterval(() => {
  if (STATE.page === "monitor") pollState();
  else if (STATE.page === "protect") pollState();
  else if (STATE.page === "connections") loadConnections();
  else if (STATE.page === "resources") loadResources();
}, 1000);
</script>
</body>
</html>
"""


# ── Flask Server Factory ─────────────────────────────────────────────────────
def create_flask_app(ctrl, on_restart, on_shutdown):
    app = Flask(__name__)

    @app.route("/")
    def index():
        return Response(HTML_PAGE, mimetype="text/html; charset=utf-8")

    @app.route("/api/state")
    def api_state():
        data = ctrl.engine.query_state(
            window_sec=request.args.get("window", 300, type=int),
            start_pct=request.args.get("start_pct", 0.0, type=float),
            end_pct=request.args.get("end_pct", 1.0, type=float),
            scope=request.args.get("scope", "all"),
            filter_app=request.args.get("filter_app", ""),
            filter_host=request.args.get("filter_host", ""),
            filter_proto=request.args.get("filter_proto", ""),
            filter_country=request.args.get("filter_country", ""),
            min_bytes=request.args.get("min_bytes", 0, type=int),
        )
        data["status"] = {
            "flow_active": ctrl.monitor.flow_active,
            "error": ctrl.monitor.capture_error,
            "uptime_sec": int(time.time()) - ctrl.engine.start_ts,
        }
        data["settings"] = ctrl.settings
        data["blocked"] = ctrl.blocked_exe
        data["unread_alerts"] = ctrl.db.get_unread_count()
        return jsonify(data)

    @app.route("/api/connections")
    def api_connections():
        return jsonify(ctrl.get_connections())

    @app.route("/api/events")
    def api_events():
        items, unread = ctrl.db.get_events(limit=150)
        return jsonify({"items": items, "unread": unread})

    @app.route("/api/events/read", methods=["POST"])
    def api_events_read():
        ctrl.db.mark_events_read()
        return jsonify({"ok": True})

    @app.route("/api/events/clear", methods=["POST"])
    def api_events_clear():
        ctrl.db.clear_events()
        return jsonify({"ok": True})

    @app.route("/api/calendar")
    def api_calendar():
        date_str = request.args.get("date") or datetime.now().strftime("%Y-%m-%d")
        ctrl.engine.flush_db(force=True)
        return jsonify({
            "date": date_str,
            "dates": ctrl.db.get_available_dates(),
            "usage": ctrl.db.get_daily_usage(date_str),
        })

    @app.route("/api/resources")
    def api_resources():
        return jsonify(ctrl.get_resources())

    @app.route("/api/block", methods=["POST"])
    def api_block():
        body = request.get_json(silent=True) or {}
        ok, msg = ctrl.set_block(body.get("name", ""), bool(body.get("block", False)))
        return jsonify({"ok": ok, "message": msg})

    @app.route("/api/settings", methods=["GET", "POST"])
    def api_settings():
        if request.method == "POST":
            body = request.get_json(silent=True) or {}
            allowed = ("theme", "unit", "geo_enabled", "dns_enabled", "alert_new_app", "alert_spike_mbs", "default_window")
            for k in allowed:
                if k in body:
                    ctrl.settings[k] = body[k]
            save_gw_settings(ctrl.settings)
        return jsonify(ctrl.settings)

    @app.route("/api/reset", methods=["POST"])
    def api_reset():
        ctrl.db.reset_totals()
        ctrl.engine.reset_totals()
        for name, exe in list(ctrl.blocked_exe.items()):
            threading.Thread(target=fw_unblock, args=(name, exe), daemon=True).start()
        ctrl.blocked_exe.clear()
        save_blocked_json({})
        ctrl.db.add_event("system", "warning", "NetGuard", "Traffic database and firewall blocks reset")
        return jsonify({"ok": True})

    @app.route("/api/cache/clear", methods=["POST"])
    def api_cache_clear():
        ctrl.enricher.clear()
        return jsonify({"ok": True})

    @app.route("/api/restart", methods=["POST"])
    def api_restart():
        threading.Thread(target=lambda: (time.sleep(0.3), on_restart()), daemon=True).start()
        return jsonify({"ok": True})

    @app.route("/api/shutdown", methods=["POST"])
    def api_shutdown():
        threading.Thread(target=lambda: (time.sleep(0.3), on_shutdown()), daemon=True).start()
        return jsonify({"ok": True})

    return app


def open_desktop_window(url):
    """Launch in frameless app mode (Edge/Chrome) if installed, else default browser."""
    candidates = [
        shutil.which("msedge"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        shutil.which("chrome"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    for exe in candidates:
        if exe and os.path.exists(exe):
            try:
                subprocess.Popen(
                    [exe, f"--app={url}", "--window-size=1220,780"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                return
            except OSError:
                continue
    webbrowser.open(url)


def main():
    parser = argparse.ArgumentParser(description="GlassWire-style WinDivert Network Monitor")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5178)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    ctrl = MonitorController()
    url = f"http://{args.host}:{args.port}"

    def do_shutdown():
        ctrl.shutdown(unlink_shm=True)
        os._exit(0)

    def do_restart():
        ctrl.shutdown(unlink_shm=False)
        os.execl(sys.executable, sys.executable, *sys.argv)

    def _sig_handler(*_):
        do_shutdown()

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(sig, _sig_handler)
        except (ValueError, OSError):
            pass

    app = create_flask_app(ctrl, do_restart, do_shutdown)
    print(f"[NetGuard] Running at {url}")
    if not args.no_browser:
        threading.Timer(0.7, open_desktop_window, args=(url,)).start()

    try:
        app.run(host=args.host, port=args.port, debug=False, threaded=True, use_reloader=False)
    finally:
        ctrl.shutdown(unlink_shm=True)


if __name__ == "__main__":
    main()
"""GlassWire-inspired Network Speed Monitor — Rust Ring Buffer + WinDivert + Flask.

Dependencies are managed via pyproject.toml (install with `uv sync` or `pip install .`).

Layout:
  glasswire_monitor.py        — Capture orchestration, async enrichment, batched SQLite, Flask API
  native_capture/src/lib.rs   — Rust zero-alloc packet parser, SPSC ring buffer & WinDivert thread
  pyproject.toml              — Standardized Python project & dependency manifest
  templates/index.html        — Frontend HTML markup
  static/style.css            — Themes & styling (Dark Purple, Clean Light, Cyber)
  static/app.js               — Offscreen-cached spline graphs, rAF batching & polling
"""

import argparse
import asyncio
import collections
import ctypes
import functools
import hashlib
import importlib.util
import ipaddress
import json
import logging
import os
import queue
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

try:
    import psutil
    import pydivert
    from flask import Flask, Response, jsonify, render_template, request, send_file
except ImportError as exc:
    raise SystemExit(
        f"Missing dependency ({exc.name}). Install project dependencies from pyproject.toml "
        f"using `uv sync` or `pip install .`."
    ) from exc

try:
    import aiohttp
except ImportError:
    aiohttp = None

try:
    import aiodns
except ImportError:
    aiodns = None

logging.getLogger("werkzeug").setLevel(logging.ERROR)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SYSTEM_PROC_NAME = "[SYSTEM/OTHER/VPN]"
SETTINGS_DIR = r"C:\@delta\output\net_speed_monitor"
SETTINGS_FILE = os.path.join(SETTINGS_DIR, "settings.json")
GW_SETTINGS_FILE = os.path.join(SETTINGS_DIR, "glasswire_settings.json")
DB_FILE = os.path.join(SETTINGS_DIR, "traffic.db")
BLOCKED_FILE = os.path.join(SETTINGS_DIR, "blocked.json")
ICONS_DIR = os.path.join(SETTINGS_DIR, "icons")

SHM_NAME = "mypygui_netspeed"
SHM_SIZE = 65536

DB_FLUSH_INTERVAL = 1.0
MAX_ITEMS_PER_BUCKET = 64
ENRICH_LRU_MAXSIZE = 4096
RUST_RING_CAPACITY = 65536
RUST_BATCH_SIZE = 1024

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


DEFAULT_FONTS = {
    "body": {"family": "", "size": 13},
    "headings": {"family": "", "size": 14},
    "numbers": {"family": "", "size": 14},
    "tables": {"family": "", "size": 12},
    "nav": {"family": "", "size": 12.5},
    "graph": {"family": "", "size": 11},
}


def list_system_fonts():
    """Return sorted unique font family names installed on the system."""
    families = set()
    if os.name == "nt":
        try:
            import winreg
            import re

            reg_paths = (
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts"),
                (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts"),
            )
            strip_re = re.compile(
                r"\s*\((TrueType|OpenType|All res)\)\s*$"
                r"|\s+(Bold|Italic|Oblique|Regular|Light|Medium|SemiBold|Semibold|"
                r"ExtraBold|Black|Thin|Narrow|Condensed|Demi|Book|Roman|ExtraLight|Heavy)+\b.*$",
                re.IGNORECASE,
            )
            for root, path in reg_paths:
                try:
                    with winreg.OpenKey(root, path) as key:
                        i = 0
                        while True:
                            try:
                                name, _, _ = winreg.EnumValue(key, i)
                            except OSError:
                                break
                            i += 1
                            if "&" in name:
                                # Collection entries like "Arial & Arial Bold"
                                parts = [p.strip() for p in name.split("&")]
                            else:
                                parts = [name]
                            for part in parts:
                                clean = strip_re.sub("", part).strip(" -_,")
                                if clean and not clean.startswith("@"):
                                    families.add(clean)
                except OSError:
                    continue
        except ImportError:
            pass
    if not families:
        families.update((
            "Segoe UI", "Segoe UI Variable", "Inter", "Roboto", "Calibri",
            "Candara", "Arial", "Verdana", "Tahoma", "Trebuchet MS",
            "Consolas", "Cascadia Code", "Cascadia Mono", "Courier New",
            "Georgia", "Times New Roman",
        ))
    return sorted(families, key=lambda s: s.lower())


def load_gw_settings():
    defaults = {
        "theme": "dark",
        "unit": "MB/s",
        "geo_enabled": True,
        "dns_enabled": True,
        "alert_new_app": True,
        "alert_spike_mbs": 25.0,
        "default_window": 300,
        "time_format": "24h",
        "fonts": {k: dict(v) for k, v in DEFAULT_FONTS.items()},
    }
    try:
        if os.path.exists(GW_SETTINGS_FILE):
            with open(GW_SETTINGS_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
                if isinstance(saved, dict):
                    for k in defaults:
                        if k == "fonts" and isinstance(saved.get("fonts"), dict):
                            for fk, fdef in DEFAULT_FONTS.items():
                                sv = saved["fonts"].get(fk)
                                if isinstance(sv, dict):
                                    defaults["fonts"][fk] = {
                                        "family": str(sv.get("family", fdef["family"]) or ""),
                                        "size": float(sv.get("size", fdef["size"]) or fdef["size"]),
                                    }
                        elif k in saved:
                            defaults[k] = saved[k]
        elif os.path.exists(SETTINGS_FILE):
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                old = json.load(f)
                if isinstance(old, dict) and old.get("unit") in ("MB/s", "Mbps"):
                    defaults["unit"] = old["unit"]
    except (OSError, json.JSONDecodeError, ValueError, TypeError):
        pass
    return defaults


def save_gw_settings(settings):
    os.makedirs(SETTINGS_DIR, exist_ok=True)
    with open(GW_SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=2)


# ── Batched Memory-Mapped SQLite Storage (WAL + 1s async writer thread) ──────
class TrafficDB:
    @staticmethod
    def _configure_conn(conn):
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("PRAGMA temp_store=MEMORY")
        conn.execute("PRAGMA cache_size=-32768")      # 32 MB page cache
        conn.execute("PRAGMA mmap_size=268435456")    # 256 MB memory-mapped I/O
        conn.execute("PRAGMA busy_timeout=5000")

    def __init__(self):
        os.makedirs(SETTINGS_DIR, exist_ok=True)
        self._read_lock = threading.Lock()
        self._write_queue = queue.Queue()
        self._running = True
        self._last_prune_ts = 0.0

        # Dedicated writer connection (owned exclusively by _writer_loop after init)
        self._wconn = sqlite3.connect(DB_FILE, check_same_thread=False)
        self._configure_conn(self._wconn)
        self._wconn.execute(
            "CREATE TABLE IF NOT EXISTS traffic "
            "(name TEXT PRIMARY KEY, dl_total INTEGER DEFAULT 0, ul_total INTEGER DEFAULT 0)"
        )
        self._wconn.execute(
            "CREATE TABLE IF NOT EXISTS daily_traffic "
            "(date TEXT, name TEXT, dl INTEGER DEFAULT 0, ul INTEGER DEFAULT 0, PRIMARY KEY(date, name))"
        )
        self._wconn.execute(
            "CREATE TABLE IF NOT EXISTS history_points "
            "(ts INTEGER PRIMARY KEY, wan_dl INTEGER DEFAULT 0, wan_ul INTEGER DEFAULT 0, "
            "lan_dl INTEGER DEFAULT 0, lan_ul INTEGER DEFAULT 0)"
        )
        self._wconn.execute(
            "CREATE TABLE IF NOT EXISTS hourly_history "
            "(ts INTEGER PRIMARY KEY, wan_dl INTEGER DEFAULT 0, wan_ul INTEGER DEFAULT 0, "
            "lan_dl INTEGER DEFAULT 0, lan_ul INTEGER DEFAULT 0)"
        )
        self._wconn.execute(
            "CREATE TABLE IF NOT EXISTS events "
            "(id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER, etype TEXT, severity TEXT, "
            "app TEXT, detail TEXT, is_read INTEGER DEFAULT 0)"
        )
        self._wconn.execute(
            "CREATE TABLE IF NOT EXISTS seen_apps "
            "(name TEXT PRIMARY KEY, first_seen INTEGER, exe TEXT)"
        )
        self._wconn.execute(
            "CREATE TABLE IF NOT EXISTS geo_cache "
            "(ip TEXT PRIMARY KEY, country TEXT, code TEXT, isp TEXT, updated INTEGER)"
        )
        self._wconn.execute(
            "CREATE TABLE IF NOT EXISTS dns_cache "
            "(ip TEXT PRIMARY KEY, hostname TEXT, updated INTEGER)"
        )
        self._wconn.commit()
        self._seed_seen_apps()

        # Dedicated reader connection so UI reads never stall behind write commits
        self._rconn = sqlite3.connect(DB_FILE, check_same_thread=False)
        self._configure_conn(self._rconn)

        self._writer_thread = threading.Thread(target=self._writer_loop, name="ng-db-writer", daemon=True)
        self._writer_thread.start()

    def _seed_seen_apps(self):
        now_ts = int(time.time())
        existing = self._wconn.execute("SELECT COUNT(*) FROM seen_apps").fetchone()[0]
        if existing == 0:
            rows = self._wconn.execute("SELECT name FROM traffic").fetchall()
            if rows:
                self._wconn.executemany(
                    "INSERT OR IGNORE INTO seen_apps(name, first_seen, exe) VALUES(?,?,?)",
                    [(r[0], now_ts, "") for r in rows],
                )
                self._wconn.commit()

    def _apply_ops(self, ops):
        """Apply a batch of queued DB write operations inside a single transaction."""
        totals_agg = {}
        daily_agg = {}
        history_agg = {}
        hourly_agg = {}
        geo_agg = {}
        dns_agg = {}
        seen_agg = {}
        events_new = []
        barriers = []
        prune_history = False
        prune_events = False
        dirty = False

        for op in ops:
            kind = op[0]
            if kind == "flush":
                _, totals_map, daily_map, history_rows = op
                if totals_map:
                    totals_agg.update(totals_map)
                if daily_map:
                    for key, (dl, ul) in daily_map.items():
                        if dl > 0 or ul > 0:
                            cur = daily_agg.get(key)
                            if cur is None:
                                daily_agg[key] = [dl, ul]
                            else:
                                cur[0] += dl
                                cur[1] += ul
                if history_rows:
                    prune_history = True
                    for ts, w_dl, w_ul, l_dl, l_ul in history_rows:
                        its = int(ts)
                        cur = history_agg.get(its)
                        if cur is None:
                            history_agg[its] = [w_dl, w_ul, l_dl, l_ul]
                        else:
                            cur[0] += w_dl
                            cur[1] += w_ul
                            cur[2] += l_dl
                            cur[3] += l_ul
                        hts = (its // 3600) * 3600
                        hcur = hourly_agg.get(hts)
                        if hcur is None:
                            hourly_agg[hts] = [w_dl, w_ul, l_dl, l_ul]
                        else:
                            hcur[0] += w_dl
                            hcur[1] += w_ul
                            hcur[2] += l_dl
                            hcur[3] += l_ul
            elif kind == "geo":
                for ip, info, ts in op[1]:
                    geo_agg[ip] = (info["country"], info["code"], info["isp"], ts)
            elif kind == "dns":
                for ip, host, ts in op[1]:
                    dns_agg[ip] = (host, ts)
            elif kind == "seen":
                _, name, ts, exe = op
                prev = seen_agg.get(name)
                if prev is None or (exe and not prev[1]):
                    seen_agg[name] = (ts, exe)
            elif kind == "event":
                events_new.append(op[1])
                prune_events = True
            elif kind == "barrier":
                barriers.append(op[1])
                continue
            elif kind == "exec":
                # Execute ordered maintenance ops after flushing pending coalesced batches
                self._commit_coalesced(
                    totals_agg, daily_agg, history_agg, hourly_agg,
                    geo_agg, dns_agg, seen_agg, events_new, prune_history, prune_events,
                )
                totals_agg.clear(); daily_agg.clear(); history_agg.clear(); hourly_agg.clear()
                geo_agg.clear(); dns_agg.clear(); seen_agg.clear(); events_new.clear()
                prune_history = prune_events = False
                for sql in op[1]:
                    self._wconn.execute(sql)
                dirty = True
                continue
            dirty = True

        wrote = self._commit_coalesced(
            totals_agg, daily_agg, history_agg, hourly_agg,
            geo_agg, dns_agg, seen_agg, events_new, prune_history, prune_events,
        )
        if dirty or wrote:
            self._wconn.commit()
        for ev in barriers:
            ev.set()

    def _commit_coalesced(
        self,
        totals_agg, daily_agg, history_agg, hourly_agg,
        geo_agg, dns_agg, seen_agg, events_new, prune_history, prune_events,
    ):
        wrote = False
        if totals_agg:
            self._wconn.executemany(
                "INSERT INTO traffic(name, dl_total, ul_total) VALUES(?,?,?) "
                "ON CONFLICT(name) DO UPDATE SET dl_total=excluded.dl_total, ul_total=excluded.ul_total",
                [(n, dl, ul) for n, (dl, ul) in totals_agg.items()],
            )
            wrote = True
        if daily_agg:
            self._wconn.executemany(
                "INSERT INTO daily_traffic(date, name, dl, ul) VALUES(?,?,?,?) "
                "ON CONFLICT(date, name) DO UPDATE SET dl=dl+excluded.dl, ul=ul+excluded.ul",
                [(d, n, v[0], v[1]) for (d, n), v in daily_agg.items()],
            )
            wrote = True
        if history_agg:
            self._wconn.executemany(
                "INSERT INTO history_points(ts, wan_dl, wan_ul, lan_dl, lan_ul) VALUES(?,?,?,?,?) "
                "ON CONFLICT(ts) DO UPDATE SET wan_dl=wan_dl+excluded.wan_dl, "
                "wan_ul=wan_ul+excluded.wan_ul, lan_dl=lan_dl+excluded.lan_dl, lan_ul=lan_ul+excluded.lan_ul",
                [(ts, v[0], v[1], v[2], v[3]) for ts, v in history_agg.items()],
            )
            wrote = True
        if hourly_agg:
            self._wconn.executemany(
                "INSERT INTO hourly_history(ts, wan_dl, wan_ul, lan_dl, lan_ul) VALUES(?,?,?,?,?) "
                "ON CONFLICT(ts) DO UPDATE SET wan_dl=wan_dl+excluded.wan_dl, "
                "wan_ul=wan_ul+excluded.wan_ul, lan_dl=lan_dl+excluded.lan_dl, lan_ul=lan_ul+excluded.lan_ul",
                [(hts, v[0], v[1], v[2], v[3]) for hts, v in hourly_agg.items()],
            )
            wrote = True
        if geo_agg:
            self._wconn.executemany(
                "INSERT INTO geo_cache(ip, country, code, isp, updated) VALUES(?,?,?,?,?) "
                "ON CONFLICT(ip) DO UPDATE SET country=excluded.country, code=excluded.code, "
                "isp=excluded.isp, updated=excluded.updated",
                [(ip, c, code, isp, ts) for ip, (c, code, isp, ts) in geo_agg.items()],
            )
            wrote = True
        if dns_agg:
            self._wconn.executemany(
                "INSERT INTO dns_cache(ip, hostname, updated) VALUES(?,?,?) "
                "ON CONFLICT(ip) DO UPDATE SET hostname=excluded.hostname, updated=excluded.updated",
                [(ip, host, ts) for ip, (host, ts) in dns_agg.items()],
            )
            wrote = True
        if seen_agg:
            self._wconn.executemany(
                "INSERT INTO seen_apps(name, first_seen, exe) VALUES(?,?,?) "
                "ON CONFLICT(name) DO UPDATE SET exe=CASE WHEN excluded.exe != '' THEN excluded.exe ELSE seen_apps.exe END",
                [(name, ts, exe or "") for name, (ts, exe) in seen_agg.items()],
            )
            wrote = True
        if events_new:
            self._wconn.executemany(
                "INSERT INTO events(ts, etype, severity, app, detail, is_read) VALUES(?,?,?,?,?,0)",
                events_new,
            )
            wrote = True
        now_mono = time.monotonic()
        if prune_history and (now_mono - self._last_prune_ts) > 60.0:
            now_ts = int(time.time())
            self._wconn.execute("DELETE FROM history_points WHERE ts < ?", (now_ts - 8 * 86400,))
            self._wconn.execute("DELETE FROM hourly_history WHERE ts < ?", (now_ts - 400 * 86400,))
            self._last_prune_ts = now_mono
            wrote = True
        if prune_events:
            self._wconn.execute(
                "DELETE FROM events WHERE id NOT IN (SELECT id FROM events ORDER BY id DESC LIMIT 500)"
            )
            wrote = True
        return wrote

    def _writer_loop(self):
        pending = []
        next_commit = time.monotonic() + DB_FLUSH_INTERVAL
        while True:
            timeout = max(0.05, next_commit - time.monotonic())
            has_barrier = False
            try:
                item = self._write_queue.get(timeout=timeout)
                if item is None:
                    self._running = False
                else:
                    pending.append(item)
                    if item[0] == "barrier":
                        has_barrier = True
                while True:
                    try:
                        nxt = self._write_queue.get_nowait()
                        if nxt is None:
                            self._running = False
                        else:
                            pending.append(nxt)
                            if nxt[0] == "barrier":
                                has_barrier = True
                    except queue.Empty:
                        break
            except queue.Empty:
                pass

            now = time.monotonic()
            if pending and (now >= next_commit or has_barrier or not self._running):
                batch = pending
                pending = []
                try:
                    self._apply_ops(batch)
                except sqlite3.Error as exc:
                    print(f"[db writer error] {exc}")
                    for op in batch:
                        if op[0] == "barrier":
                            op[1].set()
                next_commit = now + DB_FLUSH_INTERVAL
            elif now >= next_commit:
                next_commit = now + DB_FLUSH_INTERVAL

            if not self._running and self._write_queue.empty() and not pending:
                break

    def flush_sync(self, timeout=5.0):
        if not self._running:
            return
        ev = threading.Event()
        self._write_queue.put(("barrier", ev))
        ev.wait(timeout=timeout)

    def load_traffic(self):
        with self._read_lock:
            rows = self._rconn.execute("SELECT name, dl_total, ul_total FROM traffic").fetchall()
        return {r[0]: (r[1], r[2]) for r in rows}

    def load_seen_apps(self):
        with self._read_lock:
            rows = self._rconn.execute("SELECT name FROM seen_apps").fetchall()
        return {r[0] for r in rows}

    def load_history_points(self, since_ts, until_ts=None):
        with self._read_lock:
            if until_ts is None:
                return self._rconn.execute(
                    "SELECT ts, wan_dl, wan_ul, lan_dl, lan_ul FROM history_points "
                    "WHERE ts >= ? ORDER BY ts ASC",
                    (int(since_ts),),
                ).fetchall()
            return self._rconn.execute(
                "SELECT ts, wan_dl, wan_ul, lan_dl, lan_ul FROM history_points "
                "WHERE ts >= ? AND ts <= ? ORDER BY ts ASC",
                (int(since_ts), int(until_ts)),
            ).fetchall()

    def load_hourly_points(self, since_ts, until_ts):
        with self._read_lock:
            return self._rconn.execute(
                "SELECT ts, wan_dl, wan_ul, lan_dl, lan_ul FROM hourly_history "
                "WHERE ts >= ? AND ts <= ? ORDER BY ts ASC",
                (int(since_ts), int(until_ts)),
            ).fetchall()

    def get_daily_range_apps(self, start_date, end_date):
        with self._read_lock:
            rows = self._rconn.execute(
                "SELECT name, SUM(dl), SUM(ul) FROM daily_traffic "
                "WHERE date >= ? AND date <= ? GROUP BY name ORDER BY SUM(dl + ul) DESC",
                (start_date, end_date),
            ).fetchall()
        return [(r[0], r[1] or 0, r[2] or 0) for r in rows]

    def get_daily_range_totals(self, start_date, end_date):
        with self._read_lock:
            rows = self._rconn.execute(
                "SELECT date, SUM(dl), SUM(ul) FROM daily_traffic "
                "WHERE date >= ? AND date <= ? GROUP BY date ORDER BY date ASC",
                (start_date, end_date),
            ).fetchall()
        return [(r[0], r[1] or 0, r[2] or 0) for r in rows]

    def load_geo_cache(self):
        with self._read_lock:
            rows = self._rconn.execute("SELECT ip, country, code, isp FROM geo_cache ORDER BY updated DESC LIMIT ?", (ENRICH_LRU_MAXSIZE,)).fetchall()
        return {r[0]: {"country": r[1], "code": r[2], "isp": r[3]} for r in rows}

    def load_dns_cache(self):
        with self._read_lock:
            rows = self._rconn.execute("SELECT ip, hostname FROM dns_cache ORDER BY updated DESC LIMIT ?", (ENRICH_LRU_MAXSIZE,)).fetchall()
        return {r[0]: r[1] for r in rows}

    def save_geo_batch(self, items):
        if not items:
            return
        now_ts = int(time.time())
        self._write_queue.put(("geo", [(ip, info, now_ts) for ip, info in items]))

    def save_dns_batch(self, items):
        if not items:
            return
        now_ts = int(time.time())
        self._write_queue.put(("dns", [(ip, host, now_ts) for ip, host in items]))

    def clear_lookup_caches(self):
        self._write_queue.put(("exec", ("DELETE FROM geo_cache", "DELETE FROM dns_cache")))
        self.flush_sync()

    def add_seen_app(self, name, exe=""):
        self._write_queue.put(("seen", name, int(time.time()), exe or ""))

    def get_app_exe(self, name):
        with self._read_lock:
            row = self._rconn.execute("SELECT exe FROM seen_apps WHERE name = ?", (name,)).fetchone()
        return row[0] if row and row[0] else ""

    def load_app_exes(self):
        with self._read_lock:
            rows = self._rconn.execute("SELECT name, exe FROM seen_apps WHERE exe IS NOT NULL AND exe != ''").fetchall()
        return {r[0]: r[1] for r in rows}

    def add_event(self, etype, severity, app, detail):
        self._write_queue.put(("event", (int(time.time()), etype, severity, app, detail)))

    def get_events(self, limit=150):
        with self._read_lock:
            rows = self._rconn.execute(
                "SELECT id, ts, etype, severity, app, detail, is_read "
                "FROM events ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
            unread = self._rconn.execute(
                "SELECT COUNT(*) FROM events WHERE is_read = 0"
            ).fetchone()[0]
        return [
            {
                "id": r[0], "ts": r[1], "type": r[2], "severity": r[3],
                "app": r[4], "detail": r[5], "is_read": bool(r[6]),
            }
            for r in rows
        ], unread

    def get_unread_count(self):
        with self._read_lock:
            return self._rconn.execute("SELECT COUNT(*) FROM events WHERE is_read = 0").fetchone()[0]

    def mark_events_read(self):
        self._write_queue.put(("exec", ("UPDATE events SET is_read = 1 WHERE is_read = 0",)))
        self.flush_sync()

    def clear_events(self):
        self._write_queue.put(("exec", ("DELETE FROM events",)))
        self.flush_sync()

    def flush(self, totals_map, daily_map, history_rows):
        if not totals_map and not daily_map and not history_rows:
            return
        self._write_queue.put(("flush", totals_map, daily_map, history_rows))

    def get_daily_usage(self, date_str):
        with self._read_lock:
            rows = self._rconn.execute(
                "SELECT name, dl, ul FROM daily_traffic WHERE date = ? ORDER BY (dl + ul) DESC",
                (date_str,),
            ).fetchall()
        return [{"name": r[0], "dl": r[1], "ul": r[2]} for r in rows]

    def get_available_dates(self):
        with self._read_lock:
            rows = self._rconn.execute(
                "SELECT date, SUM(dl), SUM(ul) FROM daily_traffic GROUP BY date ORDER BY date DESC"
            ).fetchall()
        return [{"date": r[0], "dl": r[1] or 0, "ul": r[2] or 0} for r in rows]

    def reset_totals(self):
        self._write_queue.put((
            "exec",
            ("DELETE FROM traffic", "DELETE FROM history_points", "DELETE FROM hourly_history"),
        ))
        self.flush_sync()

    def close(self):
        if self._running:
            self._running = False
            self._write_queue.put(None)
            self._writer_thread.join(timeout=5.0)
        with self._read_lock:
            try:
                self._rconn.close()
            except sqlite3.Error:
                pass
        try:
            self._wconn.close()
        except sqlite3.Error:
            pass


# ── Asyncio Reverse-DNS & GeoIP Enrichment (aiohttp + aiodns + LRU cache) ────
class EnrichmentWorker:
    def __init__(self, db, settings_getter):
        self.db = db
        self.get_settings = settings_getter
        self.running = True
        self.lock = threading.Lock()
        self.geo_cache = collections.OrderedDict(db.load_geo_cache())
        self.dns_cache = collections.OrderedDict(db.load_dns_cache())
        self._geo_pending = collections.deque()
        self._geo_queued = set()
        self._dns_pending = collections.deque()
        self._dns_queued = set()
        self._pending_geo_db = []
        self._pending_dns_db = []
        self._loop = None
        self._thread = threading.Thread(target=self._run_loop, name="ng-enrich-async", daemon=True)
        self._thread.start()

    def stop(self):
        self.running = False
        self._flush_caches()
        if self._thread.is_alive():
            self._thread.join(timeout=3.0)

    def clear(self):
        with self.lock:
            self.geo_cache.clear()
            self.dns_cache.clear()
            self._geo_pending.clear()
            self._geo_queued.clear()
            self._dns_pending.clear()
            self._dns_queued.clear()
            self._pending_geo_db.clear()
            self._pending_dns_db.clear()
        self.db.clear_lookup_caches()

    def _lru_set(self, cache, key, val):
        cache[key] = val
        cache.move_to_end(key)
        while len(cache) > ENRICH_LRU_MAXSIZE:
            cache.popitem(last=False)

    def lookup_geo(self, ip):
        if not ip:
            return {"country": "Unknown", "code": "UNK", "isp": ""}
        if is_private_ip(ip):
            return {"country": "Local Network", "code": "LAN", "isp": "Private / Local"}
        with self.lock:
            cached = self.geo_cache.get(ip)
            if cached is not None:
                self.geo_cache.move_to_end(ip)
                return cached
            if (
                self.get_settings().get("geo_enabled", True)
                and ip not in self._geo_queued
                and len(self._geo_pending) < 400
            ):
                self._geo_queued.add(ip)
                self._geo_pending.append(ip)
        return {"country": "Resolving...", "code": "UNK", "isp": ""}

    def lookup_host(self, ip):
        if not ip:
            return "Unknown"
        with self.lock:
            cached = self.dns_cache.get(ip)
            if cached is not None:
                self.dns_cache.move_to_end(ip)
                return cached or ip
            if (
                self.get_settings().get("dns_enabled", True)
                and ip not in self._dns_queued
                and len(self._dns_pending) < 300
            ):
                self._dns_queued.add(ip)
                self._dns_pending.append(ip)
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

    def _run_loop(self):
        # aiodns relies on SelectorEventLoop on Windows for c-ares callbacks
        if os.name == "nt" and aiodns is not None and hasattr(asyncio, "WindowsSelectorEventLoopPolicy"):
            asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        self._loop = loop
        try:
            loop.run_until_complete(self._async_main())
        finally:
            loop.close()
            self._loop = None

    async def _async_main(self):
        session = None
        if aiohttp is not None:
            session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=6),
                headers={"Content-Type": "application/json", "User-Agent": "NetGuard/1.0"},
            )
        resolver = None
        if aiodns is not None:
            try:
                resolver = aiodns.DNSResolver(timeout=2.0, tries=1)
            except Exception:
                resolver = None

        try:
            await asyncio.gather(
                self._geo_task(session),
                self._dns_task(resolver),
                self._flush_task(),
            )
        finally:
            if session is not None:
                await session.close()

    async def _flush_task(self):
        while self.running:
            await asyncio.sleep(3.0)
            self._flush_caches()

    async def _fetch_geo_batch_sync(self, batch):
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
            return json.loads(resp.read().decode("utf-8"))

    async def _geo_task(self, session):
        while self.running:
            batch = []
            with self.lock:
                while self._geo_pending and len(batch) < 80:
                    batch.append(self._geo_pending.popleft())
            if batch and self.get_settings().get("geo_enabled", True):
                try:
                    if session is not None:
                        payload = [
                            {"query": ip, "fields": "status,query,country,countryCode,isp"}
                            for ip in batch
                        ]
                        async with session.post("http://ip-api.com/batch", json=payload) as resp:
                            results = await resp.json()
                    else:
                        results = await asyncio.to_thread(self._fetch_geo_batch_sync, batch)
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
                                self._lru_set(self.geo_cache, q, info)
                                self._pending_geo_db.append((q, info))
                except (Exception,):
                    with self.lock:
                        for ip in batch:
                            self._geo_queued.discard(ip)
                    await asyncio.sleep(6.0)
                    continue
                await asyncio.sleep(4.2)
            else:
                await asyncio.sleep(1.0)

    async def _resolve_one_dns(self, ip, resolver, sem):
        async with sem:
            hostname = ip
            if resolver is not None:
                try:
                    res = await resolver.gethostbyaddr(ip)
                    if res and getattr(res, "name", None):
                        hostname = res.name
                except Exception:
                    hostname = ip
            else:
                def _sync_rdns():
                    try:
                        r = socket.gethostbyaddr(ip)
                        return r[0] if r and r[0] else ip
                    except (socket.herror, socket.gaierror, TimeoutError, OSError):
                        return ip
                hostname = await asyncio.to_thread(_sync_rdns)
            with self.lock:
                self._dns_queued.discard(ip)
                self._lru_set(self.dns_cache, ip, hostname)
                self._pending_dns_db.append((ip, hostname))

    async def _dns_task(self, resolver):
        sem = asyncio.Semaphore(16)
        in_flight = set()
        while self.running:
            batch = []
            with self.lock:
                while self._dns_pending and len(batch) < 16:
                    batch.append(self._dns_pending.popleft())
            if batch and self.get_settings().get("dns_enabled", True):
                for ip in batch:
                    t = asyncio.create_task(self._resolve_one_dns(ip, resolver, sem))
                    in_flight.add(t)
                    t.add_done_callback(in_flight.discard)
                await asyncio.sleep(0.05)
            else:
                await asyncio.sleep(0.35)
        if in_flight:
            await asyncio.gather(*in_flight, return_exceptions=True)


# ── Real-Time Multi-Dimensional Traffic Engine ───────────────────────────────
class TrafficEngine:
    def __init__(self, db, enricher, get_settings, on_new_app_cb):
        self.db = db
        self.enricher = enricher
        self.get_settings = get_settings
        self.on_new_app_cb = on_new_app_cb
        self.lock = threading.Lock()
        self.start_ts = int(time.time())

        self.all_time_totals = {n: [dl, ul] for n, (dl, ul) in db.load_traffic().items()}
        self.seen_apps = db.load_seen_apps()
        self.seen_apps.add(SYSTEM_PROC_NAME)
        self.app_exe = {}

        self._pid_cache = {}
        self._pid_cache_lock = threading.Lock()

        self._curr = self._empty_bucket(int(time.time()))
        self.fine_buckets = collections.deque(maxlen=600)
        self.coarse_buckets = collections.deque(maxlen=8640)
        self._coarse_acc = self._empty_bucket((int(time.time()) // 10) * 10)

        for ts, w_dl, w_ul, l_dl, l_ul in db.load_history_points(int(time.time()) - 86400):
            b = self._empty_bucket(ts)
            b["wan_dl"], b["wan_ul"], b["lan_dl"], b["lan_ul"] = w_dl, w_ul, l_dl, l_ul
            self.coarse_buckets.append(b)

        self._pending_totals = {}
        self._pending_daily = {}
        self._pending_history = []
        self._last_flush_mono = time.monotonic()
        self._last_spike_alert = {}
        self._last_tick_mono = time.monotonic()

        self.last_app_speeds = {}
        self.last_total_dl_speed = 0.0
        self.last_total_ul_speed = 0.0
        self.last_wan_dl_speed = 0.0
        self.last_wan_ul_speed = 0.0
        self.last_lan_dl_speed = 0.0
        self.last_lan_ul_speed = 0.0
        self.host_last_app = {}

    @staticmethod
    def _empty_bucket(ts):
        return {
            "ts": ts,
            "wan_dl": 0, "wan_ul": 0, "lan_dl": 0, "lan_ul": 0,
            "apps": {}, "apps_wan": {}, "apps_lan": {},
            "hosts": {}, "protos": {}, "countries": {},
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
            if exe and not self.app_exe.get(name):
                self.app_exe[name] = exe

            if name not in self.seen_apps and not is_lan and name != SYSTEM_PROC_NAME:
                self.seen_apps.add(name)
                new_app_exe = exe

            b = self._curr
            idx = 0 if is_recv else 1

            if is_lan:
                b["lan_dl" if is_recv else "lan_ul"] += size
            else:
                b["wan_dl" if is_recv else "wan_ul"] += size

            tot = self.all_time_totals.get(name)
            if tot is None:
                self.all_time_totals[name] = [size if is_recv else 0, 0 if is_recv else size]
            else:
                tot[idx] += size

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

            hosts = b["hosts"]
            h = hosts.get(ip_key)
            if h is not None:
                h[idx] += size
                h[3] = name
            elif len(hosts) < MAX_ITEMS_PER_BUCKET:
                hosts[ip_key] = [size if is_recv else 0, 0 if is_recv else size, 1 if is_lan else 0, name]
            self.host_last_app[ip_key] = name

            pr = b["protos"].get(proto_label)
            if pr is None:
                b["protos"][proto_label] = [size if is_recv else 0, 0 if is_recv else size, 1 if is_lan else 0]
            else:
                pr[idx] += size

            ck = "LAN" if is_lan else ip_key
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

            if len(self.host_last_app) > 4000:
                for k in list(self.host_last_app.keys())[:1000]:
                    del self.host_last_app[k]

        spike_mb = float(self.get_settings().get("alert_spike_mbs", 0) or 0)
        if spike_mb > 0:
            threshold_bps = spike_mb * 1048576.0
            for name, sp in self.last_app_speeds.items():
                peak = max(sp["d"], sp["u"])
                if peak >= threshold_bps and (now_mono - self._last_spike_alert.get(name, 0.0)) > 60.0:
                    self._last_spike_alert[name] = now_mono
                    direction_word = "Download" if sp["d"] >= sp["u"] else "Upload"
                    self.db.add_event("spike", "warning", name, f"{direction_word} spike reached {peak / 1048576.0:.2f} MB/s")

        self.flush_db(force=False)
        return self.last_app_speeds

    def flush_db(self, force=False):
        now = time.monotonic()
        if not force and (now - self._last_flush_mono) < DB_FLUSH_INTERVAL:
            return
        self._last_flush_mono = now
        with self.lock:
            totals, daily, hist = self._pending_totals, self._pending_daily, self._pending_history
            self._pending_totals, self._pending_daily, self._pending_history = {}, {}, []
        if totals or daily or hist:
            self.db.flush(totals, daily, hist)
        if force:
            self.db.flush_sync()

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
            self.last_total_dl_speed = self.last_total_ul_speed = 0.0
            self.last_wan_dl_speed = self.last_wan_ul_speed = 0.0
            self.last_lan_dl_speed = self.last_lan_ul_speed = 0.0

    def _query_long_range(
        self,
        win_start,
        win_end,
        start_pct,
        end_pct,
        scope,
        filter_app,
        min_bytes,
    ):
        """Serve 1 Month / 1 Year / Custom Start→End Date views from SQLite rollups & daily_traffic."""
        span = max(3600, win_end - win_start)
        active_start = int(win_start + span * start_pct)
        active_end = int(win_start + span * end_pct)

        start_date = datetime.fromtimestamp(active_start).strftime("%Y-%m-%d")
        end_date = datetime.fromtimestamp(active_end).strftime("%Y-%m-%d")
        full_start_date = datetime.fromtimestamp(win_start).strftime("%Y-%m-%d")
        full_end_date = datetime.fromtimestamp(win_end).strftime("%Y-%m-%d")

        with self.lock:
            cur_speeds = {
                "dl": self.last_total_dl_speed, "ul": self.last_total_ul_speed,
                "wan_dl": self.last_wan_dl_speed, "wan_ul": self.last_wan_ul_speed,
                "lan_dl": self.last_lan_dl_speed, "lan_ul": self.last_lan_ul_speed,
                "apps": dict(self.last_app_speeds),
            }
            all_time = {k: (v[0], v[1]) for k, v in self.all_time_totals.items()}

        # Build timeline bins from hourly_history (fallback to daily_traffic if older dates lack hourly data)
        target_bins = 120 if span <= 40 * 86400 else 140
        bin_step = max(3600.0, span / target_bins)
        bins = [
            {"ts": int(win_start + (i + 0.5) * bin_step), "dl": 0.0, "ul": 0.0}
            for i in range(target_bins)
        ]

        hourly_rows = self.db.load_hourly_points(win_start, win_end)
        wan_dl_tot = wan_ul_tot = lan_dl_tot = lan_ul_tot = 0
        has_hourly_in_active = False

        for ts, w_dl, w_ul, l_dl, l_ul in hourly_rows:
            if scope == "wan":
                bdl, bul = w_dl, w_ul
            elif scope == "lan":
                bdl, bul = l_dl, l_ul
            else:
                bdl, bul = w_dl + l_dl, w_ul + l_ul
            bi = int((ts - win_start) / bin_step)
            if 0 <= bi < len(bins):
                bins[bi]["dl"] += bdl
                bins[bi]["ul"] += bul
            if active_start <= ts <= active_end:
                has_hourly_in_active = True
                wan_dl_tot += w_dl
                wan_ul_tot += w_ul
                lan_dl_tot += l_dl
                lan_ul_tot += l_ul

        # Also incorporate daily_traffic for older historical days not yet in hourly_history
        daily_rows = self.db.get_daily_range_totals(full_start_date, full_end_date)
        hourly_dates = {datetime.fromtimestamp(r[0]).strftime("%Y-%m-%d") for r in hourly_rows}
        daily_dl_sum = daily_ul_sum = 0
        for d_str, d_dl, d_ul in daily_rows:
            try:
                day_dt = datetime.strptime(d_str, "%Y-%m-%d")
                day_ts = int(day_dt.timestamp()) + 43200  # noon midpoint
            except ValueError:
                continue
            if d_str not in hourly_dates:
                bi = int((day_ts - win_start) / bin_step)
                if 0 <= bi < len(bins):
                    bins[bi]["dl"] += d_dl
                    bins[bi]["ul"] += d_ul
            if start_date <= d_str <= end_date:
                daily_dl_sum += d_dl
                daily_ul_sum += d_ul

        if not has_hourly_in_active or (daily_dl_sum + daily_ul_sum) > (wan_dl_tot + wan_ul_tot + lan_dl_tot + lan_ul_tot):
            # Preserve WAN/LAN ratio if hourly exists partially, otherwise attribute historical daily totals to WAN
            if scope == "lan":
                pass
            else:
                rem_dl = max(0, daily_dl_sum - (wan_dl_tot + lan_dl_tot))
                rem_ul = max(0, daily_ul_sum - (wan_ul_tot + lan_ul_tot))
                wan_dl_tot += rem_dl
                wan_ul_tot += rem_ul

        daily_apps = self.db.get_daily_range_apps(start_date, end_date)
        apps_list = []
        for name, dl, ul in daily_apps:
            if filter_app and name != filter_app:
                continue
            tot = dl + ul
            if tot < min_bytes:
                continue
            sp = cur_speeds["apps"].get(name, {"d": 0.0, "u": 0.0})
            lt = all_time.get(name, (0, 0))
            apps_list.append({
                "name": name, "dl": dl, "ul": ul, "total": tot,
                "dl_speed": round(sp["d"], 1), "ul_speed": round(sp["u"], 1),
                "all_dl": lt[0], "all_ul": lt[1],
            })

        if filter_app and apps_list:
            dl_tot, ul_tot = apps_list[0]["dl"], apps_list[0]["ul"]
            sp = cur_speeds["apps"].get(filter_app, {"d": 0.0, "u": 0.0})
            dl_spd, ul_spd = sp["d"], sp["u"]
        elif scope == "wan":
            dl_tot, ul_tot, dl_spd, ul_spd = wan_dl_tot, wan_ul_tot, cur_speeds["wan_dl"], cur_speeds["wan_ul"]
        elif scope == "lan":
            dl_tot, ul_tot, dl_spd, ul_spd = lan_dl_tot, lan_ul_tot, cur_speeds["lan_dl"], cur_speeds["lan_ul"]
        else:
            dl_tot, ul_tot, dl_spd, ul_spd = wan_dl_tot + lan_dl_tot, wan_ul_tot + lan_ul_tot, cur_speeds["dl"], cur_speeds["ul"]

        all_time_apps = sorted(
            [{"name": n, "dl": dl, "ul": ul, "total": dl + ul} for n, (dl, ul) in all_time.items()],
            key=lambda x: x["total"], reverse=True,
        )

        return {
            "timeline": [
                {"ts": bn["ts"], "dl": round(bn["dl"] / bin_step, 1), "ul": round(bn["ul"] / bin_step, 1), "top_app": ""}
                for bn in bins
            ],
            "summary": {
                "dl_total": dl_tot, "ul_total": ul_tot, "total": dl_tot + ul_tot,
                "dl_speed": round(dl_spd, 1), "ul_speed": round(ul_spd, 1),
                "wan_dl": wan_dl_tot, "wan_ul": wan_ul_tot, "wan_total": wan_dl_tot + wan_ul_tot,
                "lan_dl": lan_dl_tot, "lan_ul": lan_ul_tot, "lan_total": lan_dl_tot + lan_ul_tot,
                "window_start": win_start, "window_end": win_end,
                "active_start": active_start, "active_end": active_end,
                "is_historical": True,
            },
            "apps": apps_list[:100],
            "hosts": [],
            "protos": [],
            "countries": [],
            "all_time_apps": all_time_apps[:100],
        }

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
        start_date="",
        end_date="",
    ):
        start_pct = max(0.0, min(float(start_pct), 0.98))
        end_pct = max(start_pct + 0.02, min(float(end_pct), 1.0))

        # Custom Start Date → End Date mode
        if start_date and end_date:
            try:
                dt0 = datetime.strptime(start_date, "%Y-%m-%d")
                dt1 = datetime.strptime(end_date, "%Y-%m-%d")
                if dt1 < dt0:
                    dt0, dt1 = dt1, dt0
                win_start = int(dt0.timestamp())
                win_end = int(dt1.timestamp()) + 86399
                return self._query_long_range(win_start, win_end, start_pct, end_pct, scope, filter_app, min_bytes)
            except ValueError:
                pass

        window_sec = max(60, min(int(window_sec), 366 * 86400))
        now_ts = int(time.time())
        win_start = now_ts - window_sec

        # 1 Month / 1 Year historical mode
        if window_sec > 86400:
            self.flush_db(force=False)
            return self._query_long_range(win_start, now_ts, start_pct, end_pct, scope, filter_app, min_bytes)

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

            snap_buckets = [
                {
                    "ts": b["ts"],
                    "wan_dl": b["wan_dl"], "wan_ul": b["wan_ul"],
                    "lan_dl": b["lan_dl"], "lan_ul": b["lan_ul"],
                    "apps": {k: (v[0], v[1]) for k, v in b["apps"].items()},
                    "apps_wan": {k: (v[0], v[1]) for k, v in b["apps_wan"].items()},
                    "apps_lan": {k: (v[0], v[1]) for k, v in b["apps_lan"].items()},
                    "hosts": {k: (v[0], v[1], v[2], v[3]) for k, v in b["hosts"].items()},
                    "protos": {k: (v[0], v[1], v[2]) for k, v in b["protos"].items()},
                    "countries": {k: (v[0], v[1]) for k, v in b["countries"].items()},
                }
                for b in raw_buckets
            ]
            cur_speeds = {
                "dl": self.last_total_dl_speed, "ul": self.last_total_ul_speed,
                "wan_dl": self.last_wan_dl_speed, "wan_ul": self.last_wan_ul_speed,
                "lan_dl": self.last_lan_dl_speed, "lan_ul": self.last_lan_ul_speed,
                "apps": dict(self.last_app_speeds),
            }
            all_time = {k: (v[0], v[1]) for k, v in self.all_time_totals.items()}

        target_bins = 120 if window_sec >= 300 else min(window_sec, 90)
        bin_step = max(bucket_sec, window_sec / target_bins)
        bins = [
            {"ts": int(win_start + (i + 0.5) * bin_step), "dl": 0.0, "ul": 0.0, "_app_bytes": {}}
            for i in range(target_bins)
        ]

        wan_dl_tot = wan_ul_tot = lan_dl_tot = lan_ul_tot = 0
        apps_acc, hosts_acc, protos_acc, countries_acc = {}, {}, {}, {}

        for b in snap_buckets:
            ts = b["ts"]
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
                w_dl_b, w_ul_b, l_dl_b, l_ul_b = b["wan_dl"], b["wan_ul"], b["lan_dl"], b["lan_ul"]
                bdl, bul = (w_dl_b, w_ul_b) if scope == "wan" else ((l_dl_b, l_ul_b) if scope == "lan" else (w_dl_b + l_dl_b, w_ul_b + l_ul_b))

            bi = int((ts - win_start) / bin_step)
            if 0 <= bi < len(bins):
                bn = bins[bi]
                bn["dl"] += bdl
                bn["ul"] += bul
                for an, av in b["apps"].items():
                    tot_a = av[0] + av[1]
                    if tot_a > 0:
                        bn["_app_bytes"][an] = bn["_app_bytes"].get(an, 0) + tot_a

            if not (active_start <= ts <= active_end):
                continue

            wan_dl_tot += w_dl_b
            wan_ul_tot += w_ul_b
            lan_dl_tot += l_dl_b
            lan_ul_tot += l_ul_b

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

            for ip, (dl, ul, is_lan_i, last_app) in b["hosts"].items():
                if (scope == "wan" and is_lan_i == 1) or (scope == "lan" and is_lan_i == 0):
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

            for proto, (dl, ul, is_lan_i) in b["protos"].items():
                if (scope == "wan" and is_lan_i == 1) or (scope == "lan" and is_lan_i == 0):
                    continue
                if filter_proto and proto != filter_proto:
                    continue
                cur = protos_acc.get(proto)
                if cur is None:
                    protos_acc[proto] = [dl, ul]
                else:
                    cur[0] += dl
                    cur[1] += ul

            for ck, (dl, ul) in b["countries"].items():
                if (scope == "wan" and ck == "LAN") or (scope == "lan" and ck != "LAN"):
                    continue
                info = {"country": "Local Network", "code": "LAN"} if ck == "LAN" else self.enricher.lookup_geo(ck)
                cname = info["country"]
                if filter_country and cname != filter_country:
                    continue
                cur = countries_acc.get(cname)
                if cur is None:
                    countries_acc[cname] = [dl, ul, info["code"]]
                else:
                    cur[0] += dl
                    cur[1] += ul

        timeline = [
            {
                "ts": bn["ts"],
                "dl": round(bn["dl"] / bin_step, 1),
                "ul": round(bn["ul"] / bin_step, 1),
                "top_app": max(bn["_app_bytes"].items(), key=lambda x: x[1])[0] if bn["_app_bytes"] else "",
            }
            for bn in bins
        ]

        apps_list = []
        for name, (dl, ul) in apps_acc.items():
            tot = dl + ul
            if tot < min_bytes:
                continue
            sp = cur_speeds["apps"].get(name, {"d": 0.0, "u": 0.0})
            lt = all_time.get(name, (0, 0))
            apps_list.append({
                "name": name, "dl": dl, "ul": ul, "total": tot,
                "dl_speed": round(sp["d"], 1), "ul_speed": round(sp["u"], 1),
                "all_dl": lt[0], "all_ul": lt[1],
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
                "ip": ip, "host": host_name, "dl": dl, "ul": ul, "total": tot,
                "code": geo["code"], "country": geo["country"],
                "is_lan": bool(is_lan_i), "app": last_app,
            })
        hosts_list.sort(key=lambda x: x["total"], reverse=True)

        protos_list = sorted(
            [{"name": n, "dl": dl, "ul": ul, "total": dl + ul} for n, (dl, ul) in protos_acc.items() if (dl + ul) >= min_bytes],
            key=lambda x: x["total"], reverse=True,
        )
        countries_list = sorted(
            [{"name": cn, "code": code, "dl": dl, "ul": ul, "total": dl + ul} for cn, (dl, ul, code) in countries_acc.items() if (dl + ul) >= min_bytes],
            key=lambda x: x["total"], reverse=True,
        )

        if scope == "wan":
            dl_tot, ul_tot, dl_spd, ul_spd = wan_dl_tot, wan_ul_tot, cur_speeds["wan_dl"], cur_speeds["wan_ul"]
        elif scope == "lan":
            dl_tot, ul_tot, dl_spd, ul_spd = lan_dl_tot, lan_ul_tot, cur_speeds["lan_dl"], cur_speeds["lan_ul"]
        else:
            dl_tot, ul_tot, dl_spd, ul_spd = wan_dl_tot + lan_dl_tot, wan_ul_tot + lan_ul_tot, cur_speeds["dl"], cur_speeds["ul"]

        if filter_app:
            sp = cur_speeds["apps"].get(filter_app, {"d": 0.0, "u": 0.0})
            dl_spd, ul_spd = sp["d"], sp["u"]

        all_time_apps = sorted(
            [{"name": n, "dl": dl, "ul": ul, "total": dl + ul} for n, (dl, ul) in all_time.items()],
            key=lambda x: x["total"], reverse=True,
        )

        return {
            "timeline": timeline,
            "summary": {
                "dl_total": dl_tot, "ul_total": ul_tot, "total": dl_tot + ul_tot,
                "dl_speed": round(dl_spd, 1), "ul_speed": round(ul_spd, 1),
                "wan_dl": wan_dl_tot, "wan_ul": wan_ul_tot, "wan_total": wan_dl_tot + wan_ul_tot,
                "lan_dl": lan_dl_tot, "lan_ul": lan_ul_tot, "lan_total": lan_dl_tot + lan_ul_tot,
                "window_start": win_start, "window_end": now_ts,
                "active_start": active_start, "active_end": active_end,
            },
            "apps": apps_list[:100],
            "hosts": hosts_list[:100],
            "protos": protos_list[:40],
            "countries": countries_list[:50],
            "all_time_apps": all_time_apps[:100],
        }


    def query_ts_range(self, start_ts, end_ts, scope="all"):
        """Return exact DL/UL totals and top apps for a user-dragged [start_ts, end_ts] slice."""
        start_ts = int(min(start_ts, end_ts))
        end_ts = int(max(start_ts, end_ts))
        if end_ts <= start_ts:
            end_ts = start_ts + 1

        apps_acc = {}
        wan_dl = wan_ul = lan_dl = lan_ul = 0
        used_fine = False

        with self.lock:
            oldest_fine = self.fine_buckets[0]["ts"] if self.fine_buckets else None
            oldest_coarse = self.coarse_buckets[0]["ts"] if self.coarse_buckets else None

            if oldest_fine is not None and start_ts >= oldest_fine - 1:
                used_fine = True
                src = [b for b in self.fine_buckets if start_ts <= b["ts"] <= end_ts]
                if start_ts <= self._curr["ts"] <= end_ts:
                    src.append(self._curr)
            elif oldest_coarse is not None and start_ts >= oldest_coarse - 10:
                src = [b for b in self.coarse_buckets if (b["ts"] + 10) >= start_ts and b["ts"] <= end_ts]
                if (self._coarse_acc["ts"] + 10) >= start_ts and self._coarse_acc["ts"] <= end_ts:
                    src.append(self._coarse_acc)
            else:
                src = []

            for b in src:
                wan_dl += b["wan_dl"]
                wan_ul += b["wan_ul"]
                lan_dl += b["lan_dl"]
                lan_ul += b["lan_ul"]
                app_map = b["apps_wan"] if scope == "wan" else (b["apps_lan"] if scope == "lan" else b["apps"])
                for name, (dl, ul) in app_map.items():
                    cur = apps_acc.get(name)
                    if cur is None:
                        apps_acc[name] = [dl, ul]
                    else:
                        cur[0] += dl
                        cur[1] += ul

        source = "live_1s" if used_fine else ("live_10s" if src else "daily")
        if not src:
            # Older historical selection: read from daily_traffic
            sd = datetime.fromtimestamp(start_ts).strftime("%Y-%m-%d")
            ed = datetime.fromtimestamp(end_ts).strftime("%Y-%m-%d")
            for name, dl, ul in self.db.get_daily_range_apps(sd, ed):
                apps_acc[name] = [dl, ul]
                wan_dl += dl
                wan_ul += ul

        if scope == "wan":
            tot_dl, tot_ul = wan_dl, wan_ul
        elif scope == "lan":
            tot_dl, tot_ul = lan_dl, lan_ul
        else:
            tot_dl, tot_ul = wan_dl + lan_dl, wan_ul + lan_ul

        apps = [
            {"name": n, "dl": v[0], "ul": v[1], "total": v[0] + v[1]}
            for n, v in apps_acc.items()
            if (v[0] + v[1]) > 0
        ]
        apps.sort(key=lambda x: x["total"], reverse=True)

        return {
            "start_ts": start_ts,
            "end_ts": end_ts,
            "duration_sec": max(1, end_ts - start_ts),
            "source": source,
            "dl_total": tot_dl,
            "ul_total": tot_ul,
            "total": tot_dl + tot_ul,
            "wan_total": wan_dl + wan_ul,
            "lan_total": lan_dl + lan_ul,
            "apps": apps[:40],
        }


# ── Rust Native Ring Buffer Bridge (ctypes) ──────────────────────────────────
class _RustPacketRecord(ctypes.Structure):
    _fields_ = [
        ("size", ctypes.c_uint32),
        ("pid", ctypes.c_uint32),
        ("sport", ctypes.c_uint16),
        ("dport", ctypes.c_uint16),
        ("proto", ctypes.c_uint8),
        ("direction", ctypes.c_uint8),
        ("is_ipv6", ctypes.c_uint8),
        ("is_lan", ctypes.c_uint8),
        ("remote_ip", ctypes.c_uint8 * 16),
    ]


def _find_rust_dll():
    candidates = [
        os.path.join(BASE_DIR, "native_capture", "target", "release", "netguard_capture.dll"),
        os.path.join(BASE_DIR, "native_capture", "target", "debug", "netguard_capture.dll"),
        os.path.join(BASE_DIR, "netguard_capture.dll"),
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return None


def _find_windivert_dll():
    spec = importlib.util.find_spec("pydivert")
    if not spec or not spec.origin:
        return None
    pkg_dir = os.path.dirname(spec.origin)
    is_64 = struct.calcsize("P") == 8
    arch_dir = "x64" if is_64 else "x86"
    arch_dll = "WinDivert64.dll" if is_64 else "WinDivert32.dll"
    candidates = [
        os.path.join(pkg_dir, "windivert_dll", arch_dir, "WinDivert.dll"),
        os.path.join(pkg_dir, "windivert_dll", arch_dll),
        os.path.join(pkg_dir, "windivert_dll", "WinDivert.dll"),
        os.path.join(pkg_dir, arch_dll),
        os.path.join(pkg_dir, "WinDivert.dll"),
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    for root, _, files in os.walk(pkg_dir):
        for fn in files:
            low = fn.lower()
            if low.endswith(".dll") and "windivert" in low:
                if is_64 and "32" not in low:
                    return os.path.join(root, fn)
                if not is_64 and "64" not in low:
                    return os.path.join(root, fn)
    return None
    pkg_dir = os.path.dirname(spec.origin)
    arch_dir = "x64" if struct.calcsize("P") == 8 else "x86"
    candidates = [
        os.path.join(pkg_dir, "windivert_dll", arch_dir, "WinDivert.dll"),
        os.path.join(pkg_dir, "windivert_dll", "WinDivert.dll"),
        os.path.join(pkg_dir, "WinDivert.dll"),
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    return None


class _RustCaptureBridge:
    def __init__(self, dll_path, capacity=RUST_RING_CAPACITY):
        self.dll_path = dll_path
        self.lib = ctypes.CDLL(dll_path)

        self.lib.ng_ring_create.argtypes = [ctypes.c_size_t]
        self.lib.ng_ring_create.restype = ctypes.c_void_p

        self.lib.ng_ring_destroy.argtypes = [ctypes.c_void_p]
        self.lib.ng_ring_destroy.restype = None

        self.lib.ng_ring_parse_push.argtypes = [
            ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint8, ctypes.c_uint32
        ]
        self.lib.ng_ring_parse_push.restype = ctypes.c_uint8

        self.lib.ng_ring_pop_batch.argtypes = [
            ctypes.c_void_p, ctypes.POINTER(_RustPacketRecord), ctypes.c_size_t
        ]
        self.lib.ng_ring_pop_batch.restype = ctypes.c_size_t

        self.lib.ng_ring_dropped.argtypes = [ctypes.c_void_p]
        self.lib.ng_ring_dropped.restype = ctypes.c_uint64

        self.lib.ng_ring_is_capturing.argtypes = [ctypes.c_void_p]
        self.lib.ng_ring_is_capturing.restype = ctypes.c_uint8

        self.lib.ng_ring_flow_active.argtypes = [ctypes.c_void_p]
        self.lib.ng_ring_flow_active.restype = ctypes.c_uint8

        self.lib.ng_ring_last_error.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t]
        self.lib.ng_ring_last_error.restype = ctypes.c_size_t

        self.lib.ng_ring_start_windivert.argtypes = [
            ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint8
        ]
        self.lib.ng_ring_start_windivert.restype = ctypes.c_uint8

        self.lib.ng_ring_stop_windivert.argtypes = [ctypes.c_void_p]
        self.lib.ng_ring_stop_windivert.restype = None

        self.handle = self.lib.ng_ring_create(capacity)
        if not self.handle:
            raise RuntimeError("ng_ring_create returned NULL")
        self._batch = (_RustPacketRecord * RUST_BATCH_SIZE)()

    def start_native_windivert(self, wd_dll_path, flt, enable_flow=True):
        ok = self.lib.ng_ring_start_windivert(
            self.handle,
            wd_dll_path.encode("utf-8"),
            flt.encode("utf-8"),
            1 if enable_flow else 0,
        )
        return bool(ok)

    def stop_native_windivert(self):
        if self.handle:
            self.lib.ng_ring_stop_windivert(self.handle)

    def parse_push(self, raw_bytes, is_outbound, pid=0):
        return bool(
            self.lib.ng_ring_parse_push(
                self.handle,
                raw_bytes,
                len(raw_bytes),
                1 if is_outbound else 0,
                int(pid or 0),
            )
        )

    def pop_batch(self):
        n = int(self.lib.ng_ring_pop_batch(self.handle, self._batch, RUST_BATCH_SIZE))
        return n, self._batch

    def dropped(self):
        return int(self.lib.ng_ring_dropped(self.handle)) if self.handle else 0

    def is_capturing(self):
        return bool(self.lib.ng_ring_is_capturing(self.handle)) if self.handle else False

    def flow_active(self):
        return bool(self.lib.ng_ring_flow_active(self.handle)) if self.handle else False

    def last_error(self):
        if not self.handle:
            return ""
        buf = ctypes.create_string_buffer(512)
        n = self.lib.ng_ring_last_error(self.handle, buf, 512)
        return buf.raw[:n].decode("utf-8", errors="replace") if n else ""

    def close(self):
        if self.handle:
            h = self.handle
            self.handle = None
            self.lib.ng_ring_destroy(h)


# ── Dual-Stack IPv4+IPv6 Capture Thread (Rust Ring Buffer + WinDivert fallback) ─
class NetworkThread(threading.Thread):
    _CAPTURE_FILTER = (
        "(ip and ip.SrcAddr != 127.0.0.1 and ip.DstAddr != 127.0.0.1 "
        "and ip.SrcAddr != 0.0.0.0 and ip.DstAddr != 0.0.0.0) or "
        "(ipv6 and ipv6.SrcAddr != ::1 and ipv6.DstAddr != ::1 "
        "and ipv6.SrcAddr != :: and ipv6.DstAddr != ::)"
    )

    def __init__(self, engine):
        super().__init__(daemon=True)
        self.engine = engine
        self.running = True
        self.flow_active = False
        self.capture_error = None
        self.capture_engine = "python"
        self.ring_dropped = 0

        self._net_handle = None
        self._flow_handle = None
        self._handle_lock = threading.Lock()
        self._flow_map = {}
        self._flow_port_map = {}
        self._flow_lock = threading.Lock()
        self._conn_tuple_map = {}
        self._conn_port_map = {}
        self._conn_lock = threading.Lock()
        self._ip_str_cache = {}

        self._rust = None
        dll_path = _find_rust_dll()
        if dll_path:
            try:
                self._rust = _RustCaptureBridge(dll_path)
                print(f"[NetGuard] Loaded Rust capture ring buffer: {dll_path}")
            except Exception as exc:
                print(f"[NetGuard] Rust DLL load failed, falling back to Python: {exc}")
                self._rust = None

        self._has_flow_layer = (
            hasattr(pydivert, "Layer")
            and hasattr(pydivert.Layer, "FLOW")
            and hasattr(pydivert, "Flag")
            and hasattr(pydivert.Flag, "RECV_ONLY")
        )
        threading.Thread(target=self._refresh_conns, daemon=True).start()
        threading.Thread(target=self._housekeeping, daemon=True).start()

    def _ip_bytes_to_str(self, raw_arr, is_ipv6):
        key = bytes(raw_arr) if is_ipv6 else bytes(raw_arr[:4])
        cached = self._ip_str_cache.get(key)
        if cached is not None:
            return cached
        try:
            fam = socket.AF_INET6 if is_ipv6 else socket.AF_INET
            s = socket.inet_ntop(fam, key)
        except OSError:
            s = str(ipaddress.ip_address(key))
        if len(self._ip_str_cache) >= 8192:
            self._ip_str_cache.clear()
        self._ip_str_cache[key] = s
        return s

    def _drain_rust_batch(self):
        n, batch = self._rust.pop_batch()
        if n <= 0:
            return 0
        self.ring_dropped = self._rust.dropped()
        for i in range(n):
            rec = batch[i]
            remote_ip = self._ip_bytes_to_str(rec.remote_ip, bool(rec.is_ipv6))
            pid = int(rec.pid)
            if pid == 0:
                lport = int(rec.sport if rec.direction == 1 else rec.dport)
                if lport:
                    with self._conn_lock:
                        pid = self._conn_port_map.get(("*", lport), 0) or 0
                        if not pid:
                            for (lip, lp), p in self._conn_port_map.items():
                                if lp == lport:
                                    pid = p
                                    break
            self.engine.record_packet(
                pid or None,
                int(rec.size),
                "sent" if rec.direction == 1 else "recv",
                bool(rec.is_lan),
                remote_ip,
                classify_traffic(int(rec.proto), int(rec.sport), int(rec.dport)),
            )
        return n

    def stop(self):
        self.running = False
        if self._rust is not None:
            self._rust.stop_native_windivert()
        with self._handle_lock:
            for h in (self._net_handle, self._flow_handle):
                if h is not None:
                    try:
                        h.close()
                    except Exception:
                        pass
            self._net_handle = None
            self._flow_handle = None
        if self._rust is not None:
            self._rust.close()
            self._rust = None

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
                    is_deleted = "DELETE" in str(getattr(pkt, "event", "") or "").upper()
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
            t_map, p_map = {}, {}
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
                        t_map[(lip, lport, _normalize_ip(c.raddr.ip), c.raddr.port)] = c.pid
            except (psutil.AccessDenied, psutil.Error, OSError):
                pass
            with self._conn_lock:
                self._conn_tuple_map, self._conn_port_map = t_map, p_map
            time.sleep(0.25 if self.capture_engine != "rust_windivert" else 0.75)

    def _housekeeping(self):
        while self.running:
            time.sleep(10)
            now = time.monotonic()
            with self._flow_lock:
                for k in [
                    k for k, (_, ts, deleted) in self._flow_map.items()
                    if (deleted and now - ts > 15.0) or (not deleted and now - ts > 120.0)
                ]:
                    del self._flow_map[k]
                for k in [k for k, (_, ts) in self._flow_port_map.items() if now - ts > 120.0]:
                    del self._flow_port_map[k]
            self.engine.prune_pid_cache()

    def _extract(self, packet):
        proto = 0
        if packet.ipv4 is not None:
            src_ip, dst_ip = packet.ipv4.src_addr, packet.ipv4.dst_addr
            proto = int(getattr(packet.ipv4, "protocol", 0) or 0)
        elif packet.ipv6 is not None:
            src_ip, dst_ip = _normalize_ip(packet.ipv6.src_addr), _normalize_ip(packet.ipv6.dst_addr)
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
                    p_entry = self._flow_port_map.get((lip, lport, proto)) or self._flow_port_map.get(("*", lport, proto))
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
        # Tier 1: Full native Rust WinDivert NETWORK + FLOW threads + SPSC ring buffer
        if self._rust is not None:
            wd_dll = _find_windivert_dll()
            if wd_dll and self._rust.start_native_windivert(wd_dll, self._CAPTURE_FILTER, self._has_flow_layer):
                self.capture_engine = "rust_windivert"
                self.flow_active = self._rust.flow_active()
                print(f"[NetGuard] Native Rust WinDivert capture active (flow={self.flow_active})")
                while self.running:
                    self.flow_active = self._rust.flow_active()
                    drained = self._drain_rust_batch()
                    if drained == 0:
                        time.sleep(0.008)
                return
            elif wd_dll:
                err = self._rust.last_error()
                print(f"[NetGuard] Rust native WinDivert fallback: {err}")

        # Tier 2 / 3: pydivert capture (with Rust parser + ring buffer if DLL is loaded)
        if self._has_flow_layer:
            threading.Thread(target=self._flow_loop, daemon=True).start()

        use_rust_parser = self._rust is not None
        self.capture_engine = "rust_parser" if use_rust_parser else "python"
        try:
            with pydivert.WinDivert(self._CAPTURE_FILTER, layer=pydivert.Layer.NETWORK, flags=pydivert.Flag.SNIFF) as w:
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
                    pid = self._get_pid(packet, src_ip, dst_ip, sport, dport, proto) or 0
                    if use_rust_parser:
                        if self._rust.parse_push(bytes(packet.raw), packet.is_outbound, pid):
                            self._drain_rust_batch()
                        continue
                    if _is_loopback_ip(src_ip) or _is_loopback_ip(dst_ip):
                        continue
                    size = len(packet.raw)
                    if size <= 0 or size > 65535:
                        continue
                    direction = "sent" if packet.is_outbound else "recv"
                    remote_ip = dst_ip if packet.is_outbound else src_ip
                    self.engine.record_packet(
                        pid or None, size, direction, is_private_ip(remote_ip),
                        remote_ip, classify_traffic(proto, sport, dport),
                    )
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
            capture_output=True, text=True,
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
        self.engine = TrafficEngine(self.db, self.enricher, lambda: self.settings, self._on_new_app)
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

        # Seed known exe paths from DB for instant icon lookups on restart
        saved_exes = self.db.load_app_exes()
        with self.engine.lock:
            for k, v in saved_exes.items():
                if v and not self.engine.app_exe.get(k):
                    self.engine.app_exe[k] = v
        self._saved_exe_names = set(saved_exes.keys())
        self._icon_lock = threading.Lock()
        self._icon_miss = {}  # name -> monotonic ts of last failed lookup
        os.makedirs(ICONS_DIR, exist_ok=True)

        self._last_res_ts = time.monotonic()
        self._last_disk = self._safe_disk_io()
        self._last_nics = self._safe_nic_io()
        threading.Thread(target=self._tick_loop, daemon=True).start()

    def _extract_exe_icon_png(self, exe_path, out_png):
        """Extract native Windows .exe icon to a transparent PNG using built-in .NET."""
        if os.name != "nt" or not exe_path or not os.path.exists(exe_path):
            return False
        ps_script = (
            "Add-Type -AssemblyName System.Drawing; "
            "$ico = [System.Drawing.Icon]::ExtractAssociatedIcon($env:NSH_EXE); "
            "if ($ico -ne $null) { "
            "$bmp = $ico.ToBitmap(); "
            "$bmp.Save($env:NSH_OUT, [System.Drawing.Imaging.ImageFormat]::Png); "
            "$bmp.Dispose(); $ico.Dispose(); }"
        )
        env = os.environ.copy()
        env["NSH_EXE"] = exe_path
        env["NSH_OUT"] = out_png
        try:
            subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=8,
                creationflags=0x08000000,
            )
            return os.path.exists(out_png) and os.path.getsize(out_png) > 0
        except (OSError, subprocess.SubprocessError):
            return False

    def _resolve_exe_for_name(self, name):
        exe = self.engine.get_exe_map().get(name, "")
        if exe and os.path.exists(exe):
            return exe
        exe = self.blocked_exe.get(name, "")
        if exe and os.path.exists(exe):
            return exe
        exe = self.db.get_app_exe(name)
        if exe and os.path.exists(exe):
            return exe
        target_low = name.lower()
        try:
            for p in psutil.process_iter(["name", "exe"]):
                try:
                    pn = p.info.get("name") or ""
                    pe = p.info.get("exe") or ""
                    if pn.lower() == target_low and pe and os.path.exists(pe):
                        with self.engine.lock:
                            self.engine.app_exe[name] = pe
                        self.db.add_seen_app(name, pe)
                        self._saved_exe_names.add(name)
                        return pe
                except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
                    continue
        except (psutil.Error, OSError):
            pass
        return ""

    def get_app_icon_path(self, name):
        if not name or name == SYSTEM_PROC_NAME:
            return None
        key = hashlib.sha1(name.lower().encode("utf-8", errors="ignore")).hexdigest()[:16]
        png_path = os.path.join(ICONS_DIR, f"{key}.png")
        if os.path.exists(png_path) and os.path.getsize(png_path) > 0:
            return png_path

        now = time.monotonic()
        with self._icon_lock:
            if os.path.exists(png_path) and os.path.getsize(png_path) > 0:
                return png_path
            last_miss = self._icon_miss.get(name, 0.0)
            if last_miss and (now - last_miss) < 60.0:
                return None
            exe = self._resolve_exe_for_name(name)
            if not exe:
                self._icon_miss[name] = now
                return None
            if self._extract_exe_icon_png(exe, png_path):
                self._icon_miss.pop(name, None)
                return png_path
            self._icon_miss[name] = now
            return None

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
        if name in self.blocked_exe and not self.blocked_exe[name] and exe:
            self.blocked_exe[name] = exe
            save_blocked_json(self.blocked_exe)
            threading.Thread(target=fw_block_exe, args=(exe,), daemon=True).start()
            self.db.add_event("firewall", "warning", name, f"Applied deferred block rule on {exe}")
        if self.settings.get("alert_new_app", True):
            self.db.add_event("new_app", "info", name, f"First internet connection ({proto_label} → {remote_ip})")

    def _tick_loop(self):
        while self.running:
            time.sleep(1.0)
            if not self.running:
                break
            speeds = self.engine.tick()
            exe_map = self.engine.get_exe_map()
            for name, exe in exe_map.items():
                if exe and name not in self._saved_exe_names:
                    self._saved_exe_names.add(name)
                    self.db.add_seen_app(name, exe)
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

            if self._shm:
                try:
                    shm_snap = [
                        {"n": n, "d": round(sp["d"] / 1048576.0, 4), "u": round(sp["u"] / 1048576.0, 4)}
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
        exe = self.blocked_exe.pop(name, "")
        save_blocked_json(self.blocked_exe)
        ok, msg = fw_unblock(name, exe)
        self.db.add_event("firewall", "info", name, "Unblocked in Windows Firewall")
        return ok, msg or "Unblocked"

    def get_connections(self):
        proc_names, conns = {}, []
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
            is_lan = is_private_ip(rip) if rip else True
            geo = self.enricher.lookup_geo(rip) if rip else {"country": "Listening", "code": "LAN"}
            conns.append({
                "app": pname, "pid": pid,
                "proto": "TCP" if proto_num == 6 else "UDP",
                "service": classify_traffic(proto_num, lport, rport),
                "local": f"{lip}:{lport}",
                "remote": f"{rip}:{rport}" if rip else "*:*",
                "host": self.enricher.lookup_host(rip) if rip else "*",
                "state": c.status or "NONE",
                "scope": "LAN" if is_lan else "WAN",
                "country": geo["country"], "code": geo["code"],
            })
        conns.sort(key=lambda x: (0 if x["state"] == "ESTABLISHED" else 1, 0 if x["scope"] == "WAN" else 1, x["app"].lower()))
        return {"items": conns[:300], "total": len(conns)}

    def get_resources(self):
        now = time.monotonic()
        dt = max(now - self._last_res_ts, 0.1)
        self._last_res_ts = now
        mem = psutil.virtual_memory()
        disk = self._safe_disk_io()
        disk_read_s = max(0.0, (disk.read_bytes - self._last_disk.read_bytes) / dt) if (disk and self._last_disk) else 0.0
        disk_write_s = max(0.0, (disk.write_bytes - self._last_disk.write_bytes) / dt) if (disk and self._last_disk) else 0.0
        self._last_disk = disk

        nics = self._safe_nic_io()
        try:
            stats, addrs = psutil.net_if_stats(), psutil.net_if_addrs()
        except OSError:
            stats, addrs = {}, {}

        nic_list = []
        for name, c in nics.items():
            prev = self._last_nics.get(name)
            dl_s = max(0.0, (c.bytes_recv - prev.bytes_recv) / dt) if prev else 0.0
            ul_s = max(0.0, (c.bytes_sent - prev.bytes_sent) / dt) if prev else 0.0
            st = stats.get(name)
            ips = [
                a.address for a in addrs.get(name, [])
                if a.family in (socket.AF_INET, socket.AF_INET6) and not a.address.startswith("fe80::")
            ]
            nic_list.append({
                "name": name, "is_up": bool(st.isup) if st else True,
                "speed_mbps": st.speed if st else 0,
                "dl_speed": round(dl_s, 1), "ul_speed": round(ul_s, 1),
                "bytes_recv": c.bytes_recv, "bytes_sent": c.bytes_sent,
                "ips": ips[:3],
            })
        self._last_nics = nics
        nic_list.sort(key=lambda x: (0 if x["is_up"] else 1, -(x["dl_speed"] + x["ul_speed"]), -(x["bytes_recv"] + x["bytes_sent"])))

        return {
            "cpu_percent": psutil.cpu_percent(interval=None),
            "cpu_cores": psutil.cpu_count(logical=True) or 1,
            "ram_percent": mem.percent, "ram_used": mem.used, "ram_total": mem.total,
            "disk_read_speed": round(disk_read_s, 1), "disk_write_speed": round(disk_write_s, 1),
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


# ── Flask Server Factory ─────────────────────────────────────────────────────
def create_flask_app(ctrl, on_restart, on_shutdown):
    app = Flask(
        __name__,
        template_folder=os.path.join(BASE_DIR, "templates"),
        static_folder=os.path.join(BASE_DIR, "static"),
    )
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0
    asset_version = int(time.time())

    @app.after_request
    def _no_cache(resp):
        if request.path != "/api/icon":
            resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        return resp

    @app.route("/")
    def index():
        return render_template("index.html", asset_v=asset_version)

    @app.route("/api/icon")
    def api_icon():
        name = request.args.get("name", "").strip()
        path = ctrl.get_app_icon_path(name)
        if not path:
            return Response(status=404)
        resp = send_file(path, mimetype="image/png")
        resp.headers["Cache-Control"] = "public, max-age=86400"
        return resp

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
            start_date=request.args.get("start_date", "").strip(),
            end_date=request.args.get("end_date", "").strip(),
        )
        data["status"] = {
            "flow_active": ctrl.monitor.flow_active,
            "error": ctrl.monitor.capture_error,
            "capture_engine": ctrl.monitor.capture_engine,
            "ring_dropped": ctrl.monitor.ring_dropped,
            "uptime_sec": int(time.time()) - ctrl.engine.start_ts,
        }
        data["settings"] = ctrl.settings
        data["blocked"] = ctrl.blocked_exe
        data["unread_alerts"] = ctrl.db.get_unread_count()
        return jsonify(data)

    @app.route("/api/selection")
    def api_selection():
        start_ts = request.args.get("start_ts", 0, type=int)
        end_ts = request.args.get("end_ts", 0, type=int)
        scope = request.args.get("scope", "all")
        if start_ts <= 0 or end_ts <= 0:
            return jsonify({"apps": [], "dl_total": 0, "ul_total": 0, "total": 0})
        return jsonify(ctrl.engine.query_ts_range(start_ts, end_ts, scope=scope))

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

    @app.route("/api/fonts")
    def api_fonts():
        return jsonify({"fonts": list_system_fonts(), "defaults": DEFAULT_FONTS})

    @app.route("/api/settings", methods=["GET", "POST"])
    def api_settings():
        if request.method == "POST":
            body = request.get_json(silent=True) or {}
            allowed = ("theme", "unit", "geo_enabled", "dns_enabled", "alert_new_app", "alert_spike_mbs", "default_window", "time_format")
            for k in allowed:
                if k in body:
                    ctrl.settings[k] = body[k]
            if isinstance(body.get("fonts"), dict):
                cur_fonts = ctrl.settings.setdefault("fonts", {k: dict(v) for k, v in DEFAULT_FONTS.items()})
                for fk, fdef in DEFAULT_FONTS.items():
                    sv = body["fonts"].get(fk)
                    if isinstance(sv, dict):
                        cur_fonts[fk] = {
                            "family": str(sv.get("family", "") or "").replace('"', "").replace("'", "")[:80],
                            "size": max(9.0, min(28.0, float(sv.get("size", fdef["size"]) or fdef["size"]))),
                        }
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

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(sig, lambda *_: do_shutdown())
        except (ValueError, OSError):
            pass

    app = create_flask_app(ctrl, do_restart, do_shutdown)
    print(f"[NetGuard] Running at {url}")
    if not args.no_browser:
        threading.Timer(0.7, webbrowser.open, args=(url,)).start()

    try:
        app.run(host=args.host, port=args.port, debug=False, threaded=True, use_reloader=False)
    finally:
        ctrl.shutdown(unlink_shm=True)


if __name__ == "__main__":
    main()
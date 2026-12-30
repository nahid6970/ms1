"""Network speed monitor with direct-launch dependency setup."""
# /// script
# requires-python = ">=3.10"
# dependencies = ["psutil", "PyQt6", "pydivert"]
# ///

import functools
import importlib.util
import ipaddress
import json
import math
import os
import shutil
import sqlite3
import struct
import subprocess
import sys
import threading
import time
from datetime import datetime
from multiprocessing.shared_memory import SharedMemory

DEPENDENCIES = (
    ("psutil", "psutil"),
    ("PyQt6", "PyQt6"),
    ("pydivert", "pydivert"),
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
from PyQt6.QtCore import QDate, QFileInfo, QSize, Qt, QTimer
from PyQt6.QtGui import QAction, QColor, QFont, QIcon, QPen, QTextCharFormat
from PyQt6.QtWidgets import (
    QApplication,
    QCalendarWidget,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QFileIconProvider,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStyledItemDelegate,
    QSystemTrayIcon,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

CP_BG = "#050505"
CP_PANEL = "#111111"
CP_YELLOW = "#FCEE0A"
CP_CYAN = "#00F0FF"
CP_RED = "#FF003C"
CP_GREEN = "#00ff21"
CP_ORANGE = "#ff934b"
CP_DIM = "#3a3a3a"
CP_TEXT = "#E0E0E0"
CP_SUBTEXT = "#808080"

SYSTEM_PROC_NAME = "[SYSTEM/OTHER/VPN]"
DEFAULT_COL_WEIGHTS = [5, 22, 16, 16, 14, 14, 13]
DEFAULT_FILTER_PRESETS = "0,0.001,0.01,0.1,1"
DB_FLUSH_INTERVAL = 5.0

SETTINGS_DIR = r"C:\@delta\output\net_speed_monitor"
SETTINGS_FILE = os.path.join(SETTINGS_DIR, "settings.json")
DB_FILE = os.path.join(SETTINGS_DIR, "traffic.db")
BLOCKED_FILE = os.path.join(SETTINGS_DIR, "blocked.json")
ICON_FILE = os.path.join(SETTINGS_DIR, "icon.svg")

# Shared memory IPC — live per-process speed snapshot for statusbar popup
SHM_NAME = "mypygui_netspeed"
SHM_SIZE = 65536  # 64 KB — plenty for ~100 process entries as JSON

# Private / LAN / link-local / multicast / broadcast IP ranges (IPv4 + IPv6)
_LAN_NETWORKS_V4 = (
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("169.254.0.0/16"),   # IPv4 link-local
    ipaddress.ip_network("100.64.0.0/10"),    # CGNAT / Tailscale
    ipaddress.ip_network("224.0.0.0/4"),      # Multicast (mDNS, SSDP, etc.)
    ipaddress.ip_network("255.255.255.255/32"),  # Limited broadcast
)
_LAN_NETWORKS_V6 = (
    ipaddress.ip_network("fc00::/7"),         # Unique Local Address (ULA)
    ipaddress.ip_network("fe80::/10"),        # Link-local
    ipaddress.ip_network("ff00::/8"),         # Multicast
)


def _normalize_ip(ip_str):
    """Normalize IP strings (including IPv4-mapped IPv6 like ::ffff:1.2.3.4)."""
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


@functools.lru_cache(maxsize=4096)
def is_private_ip(ip_str):
    """Return True if the IP is a private/LAN/link-local/multicast/broadcast address."""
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
    if not ip_str:
        return False
    return ip_str.startswith("127.") or ip_str == "::1"


def _is_unspecified_ip(ip_str):
    return not ip_str or ip_str in ("0.0.0.0", "::")


def _parse_flow_addr(raw_addr):
    """Parse WinDivert Layer.FLOW LocalAddr/RemoteAddr across pydivert versions."""
    if raw_addr is None:
        return None
    if isinstance(raw_addr, str):
        return _normalize_ip(raw_addr)
    if isinstance(raw_addr, (bytes, bytearray)):
        if len(raw_addr) in (4, 16):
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


def create_default_icon():
    if not os.path.exists(ICON_FILE):
        os.makedirs(SETTINGS_DIR, exist_ok=True)
        svg = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32">
          <rect width="32" height="32" fill="#050505" rx="4"/>
          <path d="M16 4L6 14h6v14h8V14h6L16 4z" fill="#00F0FF"/>
        </svg>"""
        with open(ICON_FILE, "w", encoding="utf-8") as f:
            f.write(svg)


def load_blocked_json():
    try:
        if os.path.exists(BLOCKED_FILE):
            with open(BLOCKED_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError) as e:
        print(f"[blocked.json] load error: {e}")
    return {}


def save_blocked_json(name_exe_map):
    os.makedirs(SETTINGS_DIR, exist_ok=True)
    with open(BLOCKED_FILE, "w", encoding="utf-8") as f:
        json.dump(name_exe_map, f, indent=2)


def format_size(b, unit="MB/s", is_speed=False):
    is_bits = "bps" in unit.lower()
    suffix = "/s" if (is_speed and not is_bits) else ""
    if b <= 0:
        return f"0 {'bps' if is_bits else 'B'}{suffix}"
    base = 1000.0 if is_bits else 1024.0
    val = b * 8.0 if is_bits else float(b)
    names = ("bps", "Kbps", "Mbps", "Gbps", "Tbps") if is_bits else ("B", "KB", "MB", "GB", "TB")
    try:
        idx = min(int(math.floor(math.log(val, base))), len(names) - 1) if val > 0 else 0
        scaled = round(val / math.pow(base, idx), 2)
        return f"{scaled} {names[idx]}{suffix}"
    except (ValueError, OverflowError):
        return f"0 {names[0]}{suffix}"


class CustomBorderDelegate(QStyledItemDelegate):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.max_values = {2: 0, 3: 0, 4: 0, 5: 0}
        self.settings = {
            "enabled": True,
            "cols": {2: True, 3: True, 4: True, 5: True},
            "color": CP_CYAN,
            "thickness": 2,
        }

    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        col = index.column()
        if not self.settings["enabled"] or not self.settings["cols"].get(col, False):
            return
        if col in self.max_values:
            val = index.data(Qt.ItemDataRole.UserRole)
            if val and val > 0 and val == self.max_values[col]:
                painter.save()
                pen = QPen(QColor(self.settings["color"]), self.settings["thickness"])
                painter.setPen(pen)
                t = self.settings["thickness"]
                r = option.rect
                painter.drawLine(r.left(), r.bottom() - t // 2, r.right(), r.bottom() - t // 2)
                painter.restore()


class TreeItem(QTreeWidgetItem):
    def __lt__(self, other):
        col = self.treeWidget().sortColumn()
        v1 = self.data(col, Qt.ItemDataRole.UserRole)
        v2 = other.data(col, Qt.ItemDataRole.UserRole)
        if v1 is not None and v2 is not None:
            try:
                return float(v1) < float(v2)
            except (TypeError, ValueError):
                pass
        return super().__lt__(other)


class SettingsDialog(QDialog):
    def __init__(self, parent=None, current_settings=None):
        super().__init__(parent)
        current_settings = current_settings or {}
        self.setWindowTitle("SETTINGS")
        self.resize(500, 700)
        self.setStyleSheet(
            f"QDialog{{background-color:{CP_BG};border:1px solid {CP_CYAN};}} "
            f"QLabel{{color:{CP_YELLOW};font-family:'Consolas';font-weight:bold;}} "
            f"QSpinBox,QComboBox,QLineEdit{{background-color:{CP_PANEL};color:{CP_CYAN};border:1px solid {CP_DIM};padding:4px;}} "
            f"QPushButton{{background-color:{CP_DIM};border:1px solid {CP_DIM};color:white;padding:10px;font-weight:bold;}} "
            f"QPushButton:hover{{background-color:#2a2a2a;border:1px solid {CP_YELLOW};color:{CP_YELLOW};}} "
            f"QScrollArea{{border:none;background-color:transparent;}} "
            f"QCheckBox{{color:{CP_TEXT};}}"
        )
        l = QVBoxLayout(self)
        s = QScrollArea()
        s.setWidgetResizable(True)
        c = QWidget()
        layout = QVBoxLayout(c)

        gs = (
            f"QGroupBox{{color:{CP_CYAN};border:1px solid {CP_DIM};margin-top:10px;}} "
            f"QGroupBox::title{{subcontrol-origin:margin;left:10px;}}"
        )

        # Display
        dg = QGroupBox("DISPLAY SETTINGS")
        dg.setStyleSheet(gs)
        df = QFormLayout()
        self.unit_combo = QComboBox()
        self.unit_combo.addItems(["MB/s (Bytes, base 1024)", "Mbps (Bits, base 1000)"])
        self.unit_combo.setCurrentIndex(0 if current_settings.get("unit", "MB/s") == "MB/s" else 1)
        df.addRow("SPEED UNIT:", self.unit_combo)
        dg.setLayout(df)
        layout.addWidget(dg)

        # Window
        wg = QGroupBox("WINDOW & TABLE")
        wg.setStyleSheet(gs)
        wf = QFormLayout()
        self.win_w = QSpinBox()
        self.win_w.setRange(400, 3840)
        self.win_w.setValue(current_settings.get("win_w", 1000))
        self.win_h = QSpinBox()
        self.win_h.setRange(300, 2160)
        self.win_h.setValue(current_settings.get("win_h", 700))
        self.row_h = QSpinBox()
        self.row_h.setRange(20, 100)
        self.row_h.setValue(current_settings.get("row_height", 40))
        wf.addRow("WIDTH:", self.win_w)
        wf.addRow("HEIGHT:", self.win_h)
        wf.addRow("ROW HEIGHT:", self.row_h)
        wg.setLayout(wf)
        layout.addWidget(wg)

        # Columns
        cg = QGroupBox("COLUMN WIDTHS")
        cg.setStyleSheet(gs)
        cf = QFormLayout()
        ws = list(current_settings.get("col_weights", DEFAULT_COL_WEIGHTS))
        while len(ws) < 7:
            ws.append(13)
        self.spins = []
        for label, w in zip(["ICON", "NAME", "DL SPEED", "UL SPEED", "TOTAL DL", "TOTAL UL", "BLOCK"], ws):
            sb = QSpinBox()
            sb.setRange(1, 100)
            sb.setValue(w)
            self.spins.append(sb)
            cf.addRow(f"{label}:", sb)
        cg.setLayout(cf)
        layout.addWidget(cg)

        # Highlight
        hg = QGroupBox("PEAK HIGHLIGHT BORDERS")
        hg.setStyleSheet(gs.replace(CP_CYAN, CP_YELLOW))
        hf = QFormLayout()
        self.hi_global = QCheckBox("Enable All Highlights")
        self.hi_global.setChecked(current_settings.get("hi_enabled", True))
        self.hi_dl_s = QCheckBox("DL Speed Peak")
        self.hi_dl_s.setChecked(current_settings.get("hi_dl_s", True))
        self.hi_ul_s = QCheckBox("UL Speed Peak")
        self.hi_ul_s.setChecked(current_settings.get("hi_ul_s", True))
        self.hi_dl_t = QCheckBox("Total DL Peak")
        self.hi_dl_t.setChecked(current_settings.get("hi_dl_t", True))
        self.hi_ul_t = QCheckBox("Total UL Peak")
        self.hi_ul_t.setChecked(current_settings.get("hi_ul_t", True))
        hf.addRow(self.hi_global)
        hf.addRow(self.hi_dl_s)
        hf.addRow(self.hi_ul_s)
        hf.addRow(self.hi_dl_t)
        hf.addRow(self.hi_ul_t)
        self.hi_color = current_settings.get("hi_color", CP_CYAN)
        self.color_btn = QPushButton("PICK BORDER COLOR")
        c_obj = QColor(self.hi_color)
        self.color_btn.setStyleSheet(
            f"background-color:{self.hi_color};color:{'white' if c_obj.lightness() < 128 else 'black'};"
        )
        self.color_btn.clicked.connect(self.pick_color)
        self.hi_thick = QSpinBox()
        self.hi_thick.setRange(1, 10)
        self.hi_thick.setValue(current_settings.get("hi_thickness", 2))
        hf.addRow("COLOR:", self.color_btn)
        hf.addRow("THICKNESS:", self.hi_thick)
        hg.setLayout(hf)
        layout.addWidget(hg)

        fg = QGroupBox("SPEED FILTER PRESETS")
        fg.setStyleSheet(gs)
        ff = QFormLayout()
        self.filter_presets = QLineEdit(current_settings.get("filter_presets", DEFAULT_FILTER_PRESETS))
        self.filter_presets.setPlaceholderText("e.g. 0,0.01,0.1,1")
        ff.addRow("PRESETS (MB/s):", self.filter_presets)
        fg.setLayout(ff)
        layout.addWidget(fg)

        tg = QGroupBox("SYSTEM TRAY")
        tg.setStyleSheet(gs)
        tf = QVBoxLayout()
        self.tray_toggle = QCheckBox("Minimize to tray on close")
        self.tray_toggle.setChecked(current_settings.get("minimize_to_tray", True))
        tf.addWidget(self.tray_toggle)
        tg.setLayout(tf)
        layout.addWidget(tg)

        s.setWidget(c)
        l.addWidget(s)
        self.save_btn = QPushButton("SAVE & APPLY")
        self.save_btn.clicked.connect(self.accept)
        l.addWidget(self.save_btn)

    def pick_color(self):
        color = QColorDialog.getColor(QColor(self.hi_color), self)
        if color.isValid():
            self.hi_color = color.name()
            self.color_btn.setStyleSheet(
                f"background-color:{self.hi_color};color:{'white' if color.lightness() < 128 else 'black'};"
            )

    def get_settings(self):
        return {
            "unit": "MB/s" if self.unit_combo.currentIndex() == 0 else "Mbps",
            "win_w": self.win_w.value(),
            "win_h": self.win_h.value(),
            "row_height": self.row_h.value(),
            "col_weights": [sb.value() for sb in self.spins],
            "hi_enabled": self.hi_global.isChecked(),
            "hi_color": self.hi_color,
            "hi_thickness": self.hi_thick.value(),
            "hi_dl_s": self.hi_dl_s.isChecked(),
            "hi_ul_s": self.hi_ul_s.isChecked(),
            "hi_dl_t": self.hi_dl_t.isChecked(),
            "hi_ul_t": self.hi_ul_t.isChecked(),
            "filter_presets": self.filter_presets.text(),
            "minimize_to_tray": self.tray_toggle.isChecked(),
        }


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
        self.conn.commit()

    def load(self):
        with self.lock:
            rows = self.conn.execute("SELECT name, dl_total, ul_total FROM traffic").fetchall()
        return {r[0]: (r[1], r[2]) for r in rows}

    def flush(self, totals_map, daily_map):
        """Write pending cumulative totals and per-day increments in a single transaction."""
        if not totals_map and not daily_map:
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
            self.conn.commit()

    def get_daily_usage(self, date):
        with self.lock:
            return self.conn.execute(
                "SELECT name, dl, ul FROM daily_traffic WHERE date=?", (date,)
            ).fetchall()

    def get_available_dates(self):
        with self.lock:
            rows = self.conn.execute("SELECT DISTINCT date FROM daily_traffic").fetchall()
        return [r[0] for r in rows]

    def reset(self):
        with self.lock:
            self.conn.execute("DELETE FROM traffic")
            self.conn.commit()

    def close(self):
        with self.lock:
            try:
                self.conn.close()
            except sqlite3.Error:
                pass


class MonitorStats:
    def __init__(self, db):
        self.lock = threading.Lock()
        self.db = db
        # pid -> {name, exe, create_time,
        #         wan_recv_total, wan_sent_total, wan_recv_curr, wan_sent_curr,
        #         lan_recv_total, lan_sent_total, lan_recv_curr, lan_sent_curr}
        self.proc_data = {}
        self.sys_wan_dl_total = 0
        self.sys_wan_ul_total = 0
        self.sys_wan_dl_curr = 0
        self.sys_wan_ul_curr = 0
        self.sys_lan_dl_total = 0
        self.sys_lan_ul_total = 0
        self.sys_lan_dl_curr = 0
        self.sys_lan_ul_curr = 0
        # name -> [wan_dl, wan_ul, lan_dl, lan_ul] for inactive / DB-loaded apps
        self.db_totals = {}
        # Cache pid -> (name, exe, create_time, resolved_ts) outside main lock
        self._pid_meta_cache = {}
        self._pid_meta_lock = threading.Lock()
        self._last_snap_ts = time.monotonic()

        for name, (dl, ul) in db.load().items():
            if name == SYSTEM_PROC_NAME:
                self.sys_wan_dl_total = dl
                self.sys_wan_ul_total = ul
            else:
                self.db_totals[name] = [dl, ul, 0, 0]

    def _resolve_pid_meta(self, pid):
        """Resolve (name, exe, create_time) outside self.lock to avoid stalling UI."""
        now = time.monotonic()
        with self._pid_meta_lock:
            cached = self._pid_meta_cache.get(pid)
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
            # If we previously cached valid metadata for this PID, keep it briefly
            if cached:
                return cached[0], cached[1], cached[2]
            name, exe, ctime = f"PID {pid}", "", 0.0
        with self._pid_meta_lock:
            self._pid_meta_cache[pid] = (name, exe, ctime, now)
        return name, exe, ctime

    def _fold_entry_to_db_totals_locked(self, entry):
        name = entry["name"]
        if name == SYSTEM_PROC_NAME:
            self.sys_wan_dl_total += entry["wan_recv_total"]
            self.sys_wan_ul_total += entry["wan_sent_total"]
            self.sys_lan_dl_total += entry["lan_recv_total"]
            self.sys_lan_ul_total += entry["lan_sent_total"]
            return
        cur = self.db_totals.get(name)
        if cur is None:
            self.db_totals[name] = [
                entry["wan_recv_total"],
                entry["wan_sent_total"],
                entry["lan_recv_total"],
                entry["lan_sent_total"],
            ]
        else:
            cur[0] += entry["wan_recv_total"]
            cur[1] += entry["wan_sent_total"]
            cur[2] += entry["lan_recv_total"]
            cur[3] += entry["lan_sent_total"]

    def _new_proc_entry_locked(self, name, exe, ctime):
        prev = self.db_totals.pop(name, [0, 0, 0, 0])
        return {
            "name": name,
            "exe": exe,
            "create_time": ctime,
            "wan_recv_total": prev[0],
            "wan_sent_total": prev[1],
            "wan_recv_curr": 0,
            "wan_sent_curr": 0,
            "lan_recv_total": prev[2],
            "lan_sent_total": prev[3],
            "lan_recv_curr": 0,
            "lan_sent_curr": 0,
        }

    def update_packet(self, pid, size, direction, is_lan):
        if pid is None or pid <= 0:
            with self.lock:
                if is_lan:
                    if direction == "recv":
                        self.sys_lan_dl_curr += size
                        self.sys_lan_dl_total += size
                    else:
                        self.sys_lan_ul_curr += size
                        self.sys_lan_ul_total += size
                else:
                    if direction == "recv":
                        self.sys_wan_dl_curr += size
                        self.sys_wan_dl_total += size
                    else:
                        self.sys_wan_ul_curr += size
                        self.sys_wan_ul_total += size
            return

        # Fast path when PID is already tracked
        with self.lock:
            d = self.proc_data.get(pid)
            if d is not None:
                # Re-check metadata occasionally only via background cache / prune; fast increment here
                if is_lan:
                    if direction == "sent":
                        d["lan_sent_total"] += size
                        d["lan_sent_curr"] += size
                    else:
                        d["lan_recv_total"] += size
                        d["lan_recv_curr"] += size
                else:
                    if direction == "sent":
                        d["wan_sent_total"] += size
                        d["wan_sent_curr"] += size
                    else:
                        d["wan_recv_total"] += size
                        d["wan_recv_curr"] += size
                return

        # Resolve process metadata outside self.lock
        name, exe, ctime = self._resolve_pid_meta(pid)
        with self.lock:
            d = self.proc_data.get(pid)
            if d is None:
                d = self._new_proc_entry_locked(name, exe, ctime)
                self.proc_data[pid] = d
            elif ctime > 0 and d["create_time"] > 0 and abs(ctime - d["create_time"]) > 1.0:
                # PID was reused by a different process
                self._fold_entry_to_db_totals_locked(d)
                d = self._new_proc_entry_locked(name, exe, ctime)
                self.proc_data[pid] = d
            elif not d["exe"] and exe:
                d["exe"] = exe

            if is_lan:
                if direction == "sent":
                    d["lan_sent_total"] += size
                    d["lan_sent_curr"] += size
                else:
                    d["lan_recv_total"] += size
                    d["lan_recv_curr"] += size
            else:
                if direction == "sent":
                    d["wan_sent_total"] += size
                    d["wan_sent_curr"] += size
                else:
                    d["wan_recv_total"] += size
                    d["wan_recv_curr"] += size

    def prune_exited_pids(self):
        """Fold exited/reused PIDs back into db_totals to prevent leaks & PID reuse mix-ups."""
        with self.lock:
            pids = list(self.proc_data.items())

        dead_or_reused = []
        for pid, entry in pids:
            try:
                p = psutil.Process(pid)
                cur_ctime = p.create_time()
                if entry["create_time"] > 0 and cur_ctime > 0 and abs(cur_ctime - entry["create_time"]) > 1.0:
                    dead_or_reused.append(pid)
                elif not entry["exe"]:
                    try:
                        exe = p.exe() or ""
                    except (psutil.AccessDenied, psutil.NoSuchProcess, OSError):
                        exe = ""
                    if exe:
                        with self.lock:
                            if pid in self.proc_data and self.proc_data[pid]["create_time"] == entry["create_time"]:
                                self.proc_data[pid]["exe"] = exe
            except psutil.NoSuchProcess:
                dead_or_reused.append(pid)
            except (psutil.AccessDenied, OSError):
                continue

        if dead_or_reused:
            with self.lock:
                for pid in dead_or_reused:
                    entry = self.proc_data.get(pid)
                    if not entry:
                        continue
                    # Keep for one more tick if it has un-drained current bytes
                    if (
                        entry["wan_recv_curr"] == 0
                        and entry["wan_sent_curr"] == 0
                        and entry["lan_recv_curr"] == 0
                        and entry["lan_sent_curr"] == 0
                    ):
                        self.proc_data.pop(pid, None)
                        self._fold_entry_to_db_totals_locked(entry)
            with self._pid_meta_lock:
                for pid in dead_or_reused:
                    self._pid_meta_cache.pop(pid, None)

    def get_snapshot(self, scope="WAN & LAN"):
        """
        Always drains BOTH WAN and LAN *_curr counters and computes accurate B/s
        using actual elapsed monotonic time (dt).

        Returns:
            display_snap: list of per-PID / DB-only / system dicts filtered to `scope`
            dl_speed_total: displayed total DL speed (B/s) for `scope`
            ul_speed_total: displayed total UL speed (B/s) for `scope`
            persist_groups: combined (WAN+LAN) per-name totals, increments, and speeds
        """
        now = time.monotonic()
        with self.lock:
            dt = max(now - self._last_snap_ts, 0.1)
            self._last_snap_ts = now

            display_snap = []
            persist = {}

            def _acc_persist(name, exe, wan_dl_i, wan_ul_i, lan_dl_i, lan_ul_i, dl_t_all, ul_t_all):
                inc_dl = wan_dl_i + lan_dl_i
                inc_ul = wan_ul_i + lan_ul_i
                pg = persist.get(name)
                if pg is None:
                    persist[name] = {
                        "dl_t": dl_t_all,
                        "ul_t": ul_t_all,
                        "dl_inc": inc_dl,
                        "ul_inc": inc_ul,
                        "dl_s": inc_dl / dt,
                        "ul_s": inc_ul / dt,
                        "exe": exe,
                    }
                else:
                    pg["dl_t"] += dl_t_all
                    pg["ul_t"] += ul_t_all
                    pg["dl_inc"] += inc_dl
                    pg["ul_inc"] += inc_ul
                    pg["dl_s"] += inc_dl / dt
                    pg["ul_s"] += inc_ul / dt
                    if not pg["exe"] and exe:
                        pg["exe"] = exe

            for pid, d in self.proc_data.items():
                w_rc = d["wan_recv_curr"]
                w_sc = d["wan_sent_curr"]
                l_rc = d["lan_recv_curr"]
                l_sc = d["lan_sent_curr"]
                d["wan_recv_curr"] = 0
                d["wan_sent_curr"] = 0
                d["lan_recv_curr"] = 0
                d["lan_sent_curr"] = 0

                w_rt = d["wan_recv_total"]
                w_st = d["wan_sent_total"]
                l_rt = d["lan_recv_total"]
                l_st = d["lan_sent_total"]

                _acc_persist(d["name"], d["exe"], w_rc, w_sc, l_rc, l_sc, w_rt + l_rt, w_st + l_st)

                if scope == "WAN":
                    dl_s, ul_s = w_rc / dt, w_sc / dt
                    dl_t, ul_t = w_rt, w_st
                elif scope == "LAN":
                    dl_s, ul_s = l_rc / dt, l_sc / dt
                    dl_t, ul_t = l_rt, l_st
                else:
                    dl_s, ul_s = (w_rc + l_rc) / dt, (w_sc + l_sc) / dt
                    dl_t, ul_t = w_rt + l_rt, w_st + l_st

                display_snap.append({
                    "pid": pid,
                    "name": d["name"],
                    "exe": d["exe"],
                    "dl_speed": dl_s,
                    "ul_speed": ul_s,
                    "dl_total": dl_t,
                    "ul_total": ul_t,
                })

            # Inactive / DB-loaded entries (preserve both WAN and LAN totals)
            for name, (w_rt, w_st, l_rt, l_st) in self.db_totals.items():
                _acc_persist(name, "", 0, 0, 0, 0, w_rt + l_rt, w_st + l_st)
                if scope == "WAN":
                    dl_t, ul_t = w_rt, w_st
                elif scope == "LAN":
                    dl_t, ul_t = l_rt, l_st
                else:
                    dl_t, ul_t = w_rt + l_rt, w_st + l_st
                display_snap.append({
                    "pid": -1,
                    "name": name,
                    "exe": "",
                    "dl_speed": 0.0,
                    "ul_speed": 0.0,
                    "dl_total": dl_t,
                    "ul_total": ul_t,
                })

            # SYSTEM/OTHER/VPN row — always drain both scopes
            sw_rc = self.sys_wan_dl_curr
            sw_sc = self.sys_wan_ul_curr
            sl_rc = self.sys_lan_dl_curr
            sl_sc = self.sys_lan_ul_curr
            self.sys_wan_dl_curr = 0
            self.sys_wan_ul_curr = 0
            self.sys_lan_dl_curr = 0
            self.sys_lan_ul_curr = 0

            sw_rt = self.sys_wan_dl_total
            sw_st = self.sys_wan_ul_total
            sl_rt = self.sys_lan_dl_total
            sl_st = self.sys_lan_ul_total

            _acc_persist(SYSTEM_PROC_NAME, "", sw_rc, sw_sc, sl_rc, sl_sc, sw_rt + sl_rt, sw_st + sl_st)

            if scope == "WAN":
                sys_dl_s, sys_ul_s = sw_rc / dt, sw_sc / dt
                sys_dl_t, sys_ul_t = sw_rt, sw_st
            elif scope == "LAN":
                sys_dl_s, sys_ul_s = sl_rc / dt, sl_sc / dt
                sys_dl_t, sys_ul_t = sl_rt, sl_st
            else:
                sys_dl_s, sys_ul_s = (sw_rc + sl_rc) / dt, (sw_sc + sl_sc) / dt
                sys_dl_t, sys_ul_t = sw_rt + sl_rt, sw_st + sl_st

            display_snap.append({
                "pid": 0,
                "name": SYSTEM_PROC_NAME,
                "exe": "",
                "dl_speed": sys_dl_s,
                "ul_speed": sys_ul_s,
                "dl_total": sys_dl_t,
                "ul_total": sys_ul_t,
            })

            dl_speed_total = sum(e["dl_speed"] for e in display_snap)
            ul_speed_total = sum(e["ul_speed"] for e in display_snap)
            return display_snap, dl_speed_total, ul_speed_total, persist

    def get_exe_map(self):
        with self.lock:
            return {d["name"]: d["exe"] for d in self.proc_data.values() if d["exe"]}

    def reset_totals(self):
        with self.lock:
            self.proc_data.clear()
            self.db_totals.clear()
            self.sys_wan_dl_total = 0
            self.sys_wan_ul_total = 0
            self.sys_wan_dl_curr = 0
            self.sys_wan_ul_curr = 0
            self.sys_lan_dl_total = 0
            self.sys_lan_ul_total = 0
            self.sys_lan_dl_curr = 0
            self.sys_lan_ul_curr = 0
            self._last_snap_ts = time.monotonic()
        with self._pid_meta_lock:
            self._pid_meta_cache.clear()


class NetworkThread(threading.Thread):
    """Dual-stack IPv4+IPv6 WinDivert capture with optional Layer.FLOW PID tracking."""

    def __init__(self, stats):
        super().__init__(daemon=True)
        self.stats = stats
        self.running = True
        self.flow_active = False
        self.capture_error = None
        self._net_handle = None
        self._flow_handle = None
        self._handle_lock = threading.Lock()

        # Flow maps populated by WinDivert Layer.FLOW (if available)
        # (local_ip, local_port, remote_ip, remote_port, proto) -> (pid, ts, deleted)
        self._flow_map = {}
        # (local_ip, local_port, proto) -> (pid, ts)
        self._flow_port_map = {}
        self._flow_lock = threading.Lock()

        # Fallback connection table from psutil.net_connections (pre-existing & legacy pydivert)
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
        """Track real kernel connection->PID mappings using WinDivert Layer.FLOW."""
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
                    event = getattr(pkt, "event", None)
                    event_name = str(event).upper() if event is not None else ""
                    is_deleted = "DELETE" in event_name
                    now = time.monotonic()

                    with self._flow_lock:
                        if lip and lport and rip and rport:
                            self._flow_map[(lip, lport, rip, rport, proto)] = (pid, now, is_deleted)
                        if lport:
                            if not is_deleted:
                                if lip:
                                    self._flow_port_map[(lip, lport, proto)] = (pid, now)
                                if _is_unspecified_ip(lip):
                                    self._flow_port_map[("*", lport, proto)] = (pid, now)
        except Exception as e:
            self.flow_active = False
            if self.running:
                print(f"[pydivert flow layer unavailable, using psutil fallback] {e}")
        finally:
            with self._handle_lock:
                self._flow_handle = None

    def _refresh_conns(self):
        """Refresh local 4-tuple and port->PID map every 250 ms as fallback."""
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
        """Expire stale flow entries and prune exited PIDs."""
        tick = 0
        while self.running:
            time.sleep(5)
            tick += 1
            now = time.monotonic()
            with self._flow_lock:
                # Keep deleted flows for 15s (late/trailing packets) and active idle flows for 120s
                stale = [
                    k for k, (_, ts, deleted) in self._flow_map.items()
                    if (deleted and now - ts > 15.0) or (not deleted and now - ts > 120.0)
                ]
                for k in stale:
                    del self._flow_map[k]
                stale_p = [k for k, (_, ts) in self._flow_port_map.items() if now - ts > 120.0]
                for k in stale_p:
                    del self._flow_port_map[k]
            if tick % 2 == 0:
                self.stats.prune_exited_pids()

    def _extract_ip_and_ports(self, packet):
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
            sport = packet.tcp.src_port
            dport = packet.tcp.dst_port
            proto = 6
        elif packet.udp is not None:
            sport = packet.udp.src_port
            dport = packet.udp.dst_port
            proto = 17
        return src_ip, dst_ip, sport, dport, proto

    def _get_pid(self, packet, src_ip, dst_ip, sport, dport, proto):
        # 1. Direct process_id if provided by this WinDivert build/layer
        direct_pid = getattr(packet, "process_id", None) or 0
        if direct_pid > 0:
            return direct_pid

        if packet.is_outbound:
            lip, lport, rip, rport = src_ip, sport, dst_ip, dport
        else:
            lip, lport, rip, rport = dst_ip, dport, src_ip, sport

        # 2. Layer.FLOW exact 5-tuple and port cache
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

        # 3. Connection table fallback (exact 4-tuple first, then local addr+port, then wildcard port)
        with self._conn_lock:
            if lport:
                pid = self._conn_tuple_map.get((lip, lport, rip, rport))
                if pid:
                    return pid
                pid = self._conn_port_map.get((lip, lport)) or self._conn_port_map.get(("*", lport))
                if pid:
                    return pid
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
                    src_ip, dst_ip, sport, dport, proto = self._extract_ip_and_ports(packet)
                    if _is_loopback_ip(src_ip) or _is_loopback_ip(dst_ip):
                        continue
                    size = len(packet.raw)
                    if size <= 0 or size > 65535:
                        continue
                    pid = self._get_pid(packet, src_ip, dst_ip, sport, dport, proto)
                    direction = "sent" if packet.is_outbound else "recv"
                    remote_ip = dst_ip if packet.is_outbound else src_ip
                    is_lan = is_private_ip(remote_ip)
                    self.stats.update_packet(pid, size, direction, is_lan)
        except Exception as e:
            if self.running:
                self.capture_error = str(e)
                print(f"[pydivert error] {e}")
        finally:
            with self._handle_lock:
                self._net_handle = None


class DailyUsageDialog(QDialog):
    def __init__(self, parent=None, db=None):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle("DAILY TRAFFIC HISTORY")
        self.resize(620, 520)
        self.setStyleSheet(
            f"QDialog{{background-color:{CP_BG};border:1px solid {CP_CYAN};}} "
            f"QLabel{{color:{CP_YELLOW};font-family:'Consolas';font-weight:bold;}} "
            f"QTreeWidget{{background-color:{CP_PANEL};border:1px solid {CP_DIM};color:{CP_TEXT};outline:none;}} "
            f"QHeaderView::section{{background-color:{CP_DIM};color:{CP_YELLOW};padding:5px;border:1px solid {CP_BG};font-weight:bold;}}"
        )
        l = QVBoxLayout(self)
        self.cal = QCalendarWidget()
        self.cal.setStyleSheet(
            f"QCalendarWidget QWidget{{background-color:{CP_PANEL};color:{CP_TEXT};}} "
            f"QCalendarWidget QAbstractItemView:enabled{{background-color:{CP_PANEL};color:{CP_TEXT};"
            f"selection-background-color:{CP_CYAN};selection-color:black;}} "
            f"QCalendarWidget QToolButton{{color:{CP_YELLOW};}}"
        )
        self.cal.selectionChanged.connect(self.update_list)
        l.addWidget(self.cal)

        self.tree = QTreeWidget()
        self.tree.setColumnCount(3)
        self.tree.setHeaderLabels(["APPLICATION", "TOTAL DL", "TOTAL UL"])
        self.tree.header().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tree.header().sectionResized.connect(lambda *_: self._sync_footer())
        self.tree.setSortingEnabled(True)
        self.current_sort_col = 1
        self.current_sort_order = Qt.SortOrder.DescendingOrder
        self.tree.header().sortIndicatorChanged.connect(self.on_sort_changed)
        l.addWidget(self.tree)

        # Structured Footer
        self.footer_widget = QWidget()
        self.footer_widget.setStyleSheet(f"background-color:{CP_PANEL};border-top:1px solid {CP_DIM};")
        self.footer_layout = QHBoxLayout(self.footer_widget)
        self.footer_layout.setContentsMargins(0, 0, 0, 0)
        self.footer_layout.setSpacing(0)
        self.footer_labels = []
        for i in range(3):
            lbl = QLabel()
            lbl.setAlignment(
                Qt.AlignmentFlag.AlignCenter
                if i >= 1
                else Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
            )
            lbl.setStyleSheet(
                f"padding:5px;font-weight:bold;border-right:1px solid {CP_DIM};color:{CP_YELLOW};"
            )
            if i == 0:
                lbl.setText(" TOTAL FOR DAY:")
            self.footer_layout.addWidget(lbl)
            self.footer_labels.append(lbl)
        l.addWidget(self.footer_widget)

        self.highlight_dates()
        self.update_list()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        QTimer.singleShot(0, self._sync_footer)

    def highlight_dates(self):
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(CP_YELLOW))
        fmt.setBackground(QColor("#1a3a3a"))
        fmt.setFontWeight(QFont.Weight.Bold)
        for d_str in self.db.get_available_dates():
            try:
                d = datetime.strptime(d_str, "%Y-%m-%d")
                self.cal.setDateTextFormat(QDate(d.year, d.month, d.day), fmt)
            except ValueError:
                pass

    def on_sort_changed(self, i, o):
        if i != self.current_sort_col and o == Qt.SortOrder.AscendingOrder:
            self.tree.header().blockSignals(True)
            self.tree.header().setSortIndicator(i, Qt.SortOrder.DescendingOrder)
            self.tree.header().blockSignals(False)
            self.current_sort_col = i
            self.current_sort_order = Qt.SortOrder.DescendingOrder
            self.tree.sortByColumn(i, Qt.SortOrder.DescendingOrder)
            return
        self.current_sort_col = i
        self.current_sort_order = o

    def update_list(self):
        date_str = self.cal.selectedDate().toString("yyyy-MM-dd")
        rows = self.db.get_daily_usage(date_str)
        self.tree.setSortingEnabled(False)
        self.tree.clear()
        t_dl = 0
        t_ul = 0
        for name, dl, ul in rows:
            t_dl += dl
            t_ul += ul
            item = TreeItem(self.tree)
            item.setText(0, name)
            item.setText(1, format_size(dl, "MB/s"))
            item.setData(1, Qt.ItemDataRole.UserRole, dl)
            item.setText(2, format_size(ul, "MB/s"))
            item.setData(2, Qt.ItemDataRole.UserRole, ul)

        self.footer_labels[1].setText(format_size(t_dl, "MB/s"))
        self.footer_labels[1].setStyleSheet(
            f"padding:5px;font-weight:bold;color:{CP_YELLOW};border-right:1px solid {CP_DIM};"
        )
        self.footer_labels[2].setText(format_size(t_ul, "MB/s"))
        self.footer_labels[2].setStyleSheet(
            f"padding:5px;font-weight:bold;color:{CP_GREEN};border-right:1px solid {CP_DIM};"
        )
        self.tree.setSortingEnabled(True)
        self.tree.sortByColumn(self.current_sort_col, self.current_sort_order)
        QTimer.singleShot(10, self._sync_footer)

    def _sync_footer(self):
        for i in range(min(3, len(self.footer_labels))):
            w = self.tree.columnWidth(i)
            if w > 0:
                self.footer_labels[i].setFixedWidth(w)


class App(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("NET-SPEED HOOKER // WinDivert")
        create_default_icon()
        self.load_settings()
        self.resize(self.win_w, self.win_h)
        self.setWindowIcon(QIcon(ICON_FILE))

        self.db = TrafficDB()
        self._pending_db_totals = {}  # name -> (dl_t, ul_t)
        self._pending_daily = {}      # (date_str, name) -> [dl_inc, ul_inc]
        self._last_db_flush = time.monotonic()

        bj = load_blocked_json()  # {name: exe}
        self.blocked_names = set(bj.keys())
        self.blocked_exe = dict(bj)

        self.stats = MonitorStats(self.db)
        self.monitor = NetworkThread(self.stats)
        self.monitor.start()

        self.icon_cache = {}
        self.icon_provider = QFileIconProvider()
        self.init_ui()
        self.init_tray()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_stats)
        self.timer.start(1000)

        # Shared memory for live per-process speed IPC (statusbar reads this)
        self._shm = None
        try:
            try:
                self._shm = SharedMemory(name=SHM_NAME, create=False, size=SHM_SIZE)
            except FileNotFoundError:
                self._shm = SharedMemory(name=SHM_NAME, create=True, size=SHM_SIZE)
        except Exception as e:
            print(f"[shm] init failed: {e}")

    def init_tray(self):
        self.tray_icon = QSystemTrayIcon(self)
        self.tray_icon.setIcon(QIcon(ICON_FILE))
        self.tray_icon.setToolTip("NET-SPEED HOOKER")

        menu = QMenu()
        restore_action = QAction("Restore", self)
        restore_action.triggered.connect(self.show_normal)
        exit_action = QAction("Exit", self)
        exit_action.triggered.connect(self.full_exit)

        menu.addAction(restore_action)
        menu.addSeparator()
        menu.addAction(exit_action)

        self.tray_icon.setContextMenu(menu)
        self.tray_icon.activated.connect(self.on_tray_activated)
        self.tray_icon.show()

    def on_tray_activated(self, reason):
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.show_normal()

    def show_normal(self):
        self.show()
        self.activateWindow()

    def _shutdown_resources(self, unlink_shm=True):
        self.timer.stop()
        self.monitor.stop()
        self.save_settings()
        self._flush_db(force=True)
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
        if hasattr(self, "tray_icon"):
            self.tray_icon.hide()

    def full_exit(self):
        self._shutdown_resources(unlink_shm=True)
        QApplication.quit()

    def load_settings(self):
        self.win_w = 1000
        self.win_h = 700
        self.row_height = 40
        self.col_weights = list(DEFAULT_COL_WEIGHTS)
        self.current_sort_col = 2
        self.current_sort_order = Qt.SortOrder.DescendingOrder
        self.unit = "MB/s"
        self.show_dl = True
        self.show_ul = True
        self.hi_enabled = True
        self.hi_color = CP_CYAN
        self.hi_thickness = 2
        self.hi_dl_s = True
        self.hi_ul_s = True
        self.hi_dl_t = True
        self.hi_ul_t = True
        self.min_speed = 0.0
        self.min_total = 0.0
        self.filter_presets = DEFAULT_FILTER_PRESETS
        self.minimize_to_tray = True
        self.net_scope = "WAN & LAN"
        try:
            if os.path.exists(SETTINGS_FILE):
                with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                    s = json.load(f)
                self.win_w = s.get("win_w", 1000)
                self.win_h = s.get("win_h", 700)
                self.row_height = s.get("row_height", 40)
                self.col_weights = list(s.get("col_weights", DEFAULT_COL_WEIGHTS))
                while len(self.col_weights) < 7:
                    self.col_weights.append(13)
                self.current_sort_col = s.get("sort_col", 2)
                self.current_sort_order = Qt.SortOrder(s.get("sort_order", 1))
                self.unit = s.get("unit", "MB/s")
                self.show_dl = s.get("show_dl", True)
                self.show_ul = s.get("show_ul", True)
                self.hi_enabled = s.get("hi_enabled", True)
                self.hi_color = s.get("hi_color", CP_CYAN)
                self.hi_thickness = s.get("hi_thickness", 2)
                self.hi_dl_s = s.get("hi_dl_s", True)
                self.hi_ul_s = s.get("hi_ul_s", True)
                self.hi_dl_t = s.get("hi_dl_t", True)
                self.hi_ul_t = s.get("hi_ul_t", True)
                self.min_speed = float(s.get("min_speed", 0.0) or 0.0)
                self.min_total = float(s.get("min_total", 0.0) or 0.0)
                self.filter_presets = s.get("filter_presets", DEFAULT_FILTER_PRESETS)
                self.minimize_to_tray = s.get("minimize_to_tray", True)
                self.net_scope = s.get("net_scope", "WAN & LAN")
        except (OSError, json.JSONDecodeError, ValueError, TypeError) as e:
            print(f"[settings] load error: {e}")

    def save_settings(self):
        try:
            os.makedirs(SETTINGS_DIR, exist_ok=True)
            v_s = self.filter_combo.currentData() if hasattr(self, "filter_combo") else self.min_speed
            v_t = (
                self.filter_total_combo.currentData()
                if hasattr(self, "filter_total_combo")
                else self.min_total
            )
            ms = float(v_s) if v_s is not None else self.min_speed
            mt = float(v_t) if v_t is not None else self.min_total
            self.min_speed = ms
            self.min_total = mt
            s = {
                "unit": self.unit,
                "win_w": self.width(),
                "win_h": self.height(),
                "row_height": self.row_height,
                "col_weights": self.col_weights,
                "sort_col": self.current_sort_col,
                "sort_order": self.current_sort_order.value,
                "show_dl": self.show_dl,
                "show_ul": self.show_ul,
                "hi_enabled": self.hi_enabled,
                "hi_color": self.hi_color,
                "hi_thickness": self.hi_thickness,
                "hi_dl_s": self.hi_dl_s,
                "hi_ul_s": self.hi_ul_s,
                "hi_dl_t": self.hi_dl_t,
                "hi_ul_t": self.hi_ul_t,
                "min_speed": ms,
                "min_total": mt,
                "filter_presets": self.filter_presets,
                "minimize_to_tray": self.minimize_to_tray,
                "net_scope": self.net_scope,
            }
            with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(s, f, indent=4)
        except OSError as e:
            print(f"[settings] save error: {e}")

    def init_ui(self):
        self.setStyleSheet(
            f"QMainWindow{{background-color:{CP_BG};}} "
            f"QWidget{{color:{CP_TEXT};font-family:'Consolas';font-size:10pt;}} "
            f"QTreeWidget{{background-color:{CP_PANEL};border:1px solid {CP_DIM};color:{CP_TEXT};outline:none;show-decoration-selected:0;}} "
            f"QTreeWidget::item{{border-bottom:1px solid {CP_DIM};padding:4px;}} "
            f"QTreeWidget::item:hover{{background-color:#1a1a1a;}} "
            f"QTreeWidget::item:selected{{background-color:{CP_DIM};color:{CP_YELLOW};outline:none;}} "
            f"QHeaderView::section{{background-color:{CP_DIM};color:{CP_YELLOW};padding:5px;border:1px solid {CP_BG};font-weight:bold;}} "
            f"QPushButton{{background-color:{CP_DIM};border:1px solid {CP_DIM};color:white;padding:6px 12px;font-weight:bold;}} "
            f"QPushButton:hover{{background-color:#2a2a2a;border:1px solid {CP_YELLOW};color:{CP_YELLOW};}} "
            f"QCheckBox{{color:{CP_CYAN};font-weight:bold;}} "
            f"QTreeWidget::indicator{{width:13px;height:13px;border:1px solid {CP_DIM};background:{CP_PANEL};}} "
            f"QTreeWidget::indicator:checked{{background:{CP_CYAN};border:1px solid {CP_CYAN};}} "
            f"QCheckBox::indicator{{width:13px;height:13px;border:1px solid {CP_DIM};background:{CP_PANEL};}} "
            f"QCheckBox::indicator:checked{{background:{CP_CYAN};border:1px solid {CP_CYAN};}}"
        )
        c = QWidget()
        self.setCentralWidget(c)
        l = QVBoxLayout(c)

        # Top controls row
        ht = QHBoxLayout()
        self.status_lbl = QLabel("● STARTING...")
        self.status_lbl.setStyleSheet(f"color:{CP_SUBTEXT};font-size:8.5pt;font-weight:bold;")
        ht.addWidget(self.status_lbl)
        ht.addStretch()

        self.cb_dl = QCheckBox("DOWNLOAD")
        self.cb_dl.setChecked(self.show_dl)
        self.cb_dl.stateChanged.connect(self.toggle_cols)
        self.cb_ul = QCheckBox("UPLOAD")
        self.cb_ul.setChecked(self.show_ul)
        self.cb_ul.stateChanged.connect(self.toggle_cols)

        fl = QLabel("MIN SPD:")
        fl.setStyleSheet(f"color:{CP_SUBTEXT};font-size:9pt;")
        ht.addWidget(fl)
        self.filter_combo = QComboBox()
        self.filter_combo.setFixedWidth(90)
        self.filter_combo.setStyleSheet(
            f"QComboBox{{background-color:{CP_PANEL};color:{CP_CYAN};border:1px solid {CP_DIM};padding:2px;}}"
        )
        ht.addWidget(self.filter_combo)

        ftl = QLabel("MIN TOT:")
        ftl.setStyleSheet(f"color:{CP_SUBTEXT};font-size:9pt;")
        ht.addWidget(ftl)
        self.filter_total_combo = QComboBox()
        self.filter_total_combo.setFixedWidth(90)
        self.filter_total_combo.setStyleSheet(
            f"QComboBox{{background-color:{CP_PANEL};color:{CP_CYAN};border:1px solid {CP_DIM};padding:2px;}}"
        )
        ht.addWidget(self.filter_total_combo)

        scl = QLabel("SCOPE:")
        scl.setStyleSheet(f"color:{CP_SUBTEXT};font-size:9pt;")
        ht.addWidget(scl)
        self.scope_combo = QComboBox()
        self.scope_combo.setFixedWidth(100)
        self.scope_combo.setStyleSheet(
            f"QComboBox{{background-color:{CP_PANEL};color:{CP_YELLOW};border:1px solid {CP_DIM};padding:2px;font-weight:bold;}}"
        )
        self.scope_combo.addItems(["WAN & LAN", "WAN", "LAN"])
        self.scope_combo.setCurrentText(self.net_scope)
        self.scope_combo.currentTextChanged.connect(self._on_scope_changed)
        ht.addWidget(self.scope_combo)

        self._rebuild_filter_combo()
        self.filter_combo.currentIndexChanged.connect(self.save_settings)
        self.filter_total_combo.currentIndexChanged.connect(self.save_settings)

        ht.addWidget(self.cb_dl)
        ht.addWidget(self.cb_ul)
        l.addLayout(ht)

        # Action buttons row
        hb = QHBoxLayout()
        hb.addStretch()
        cb = QPushButton("CALENDAR")
        cb.clicked.connect(self.show_calendar)
        hb.addWidget(cb)
        dbb = QPushButton("RESET DB")
        dbb.clicked.connect(self.reset_db)
        hb.addWidget(dbb)
        rb = QPushButton("RESTART")
        rb.clicked.connect(self.restart_app)
        hb.addWidget(rb)
        sb = QPushButton("SETTINGS")
        sb.clicked.connect(self.show_settings)
        hb.addWidget(sb)
        l.addLayout(hb)

        # Process tree
        self.tree = QTreeWidget()
        self.tree.setColumnCount(7)
        self.tree.setHeaderLabels(["ICON", "APP", "SPD IN", "SPD OUT", "TOT IN", "TOT OUT", "⛔"])
        self.tree.setIndentation(20)
        self.tree.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.tree.setSelectionBehavior(QTreeWidget.SelectionBehavior.SelectRows)
        self.tree.setAutoScroll(False)
        self.delegate = CustomBorderDelegate(self.tree)
        self.apply_delegate_settings()
        self.tree.setItemDelegate(self.delegate)
        self.tree.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.tree.header().sectionResized.connect(lambda *_: self._sync_footer_widths())
        QTimer.singleShot(0, self._apply_col_widths)
        self.tree.setSortingEnabled(True)
        self.tree.header().sortIndicatorChanged.connect(self.on_sort_changed)
        self.tree.header().setSortIndicator(self.current_sort_col, self.current_sort_order)
        l.addWidget(self.tree)

        # Structured Footer
        self.footer_widget = QWidget()
        self.footer_widget.setStyleSheet(f"background-color:{CP_PANEL};border-top:1px solid {CP_DIM};")
        self.footer_layout = QHBoxLayout(self.footer_widget)
        self.footer_layout.setContentsMargins(0, 0, 0, 0)
        self.footer_layout.setSpacing(0)
        self.footer_labels = []
        for i in range(7):
            lbl = QLabel()
            lbl.setAlignment(
                Qt.AlignmentFlag.AlignCenter
                if i >= 2
                else Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
            )
            lbl.setStyleSheet(f"padding:5px;font-weight:bold;border-right:1px solid {CP_DIM};")
            if i == 1:
                lbl.setText(" TOTALS:")
            self.footer_layout.addWidget(lbl)
            self.footer_labels.append(lbl)
        l.addWidget(self.footer_widget)

        self.toggle_cols()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        QTimer.singleShot(0, self._sync_footer_widths)

    def _find_combo_float_idx(self, cb, target):
        for i in range(cb.count()):
            data = cb.itemData(i)
            if data is not None and abs(float(data) - target) < 1e-9:
                return i
        return -1

    def _rebuild_filter_combo(self):
        curs = (
            self.filter_combo.currentData()
            if hasattr(self, "filter_combo") and self.filter_combo.currentData() is not None
            else self.min_speed
        )
        curt = (
            self.filter_total_combo.currentData()
            if hasattr(self, "filter_total_combo") and self.filter_total_combo.currentData() is not None
            else self.min_total
        )
        for cb, cur in ((self.filter_combo, curs), (self.filter_total_combo, curt)):
            cb.blockSignals(True)
            cb.clear()
            for v in self.filter_presets.split(","):
                v = v.strip()
                if not v:
                    continue
                try:
                    num = float(v)
                    display_text = format_size(num * 1048576.0, "MB/s") if num > 0 else "0 B"
                    cb.addItem(display_text, num)
                except ValueError:
                    pass
            try:
                fval = float(cur) if cur is not None and str(cur).strip() else 0.0
            except ValueError:
                fval = 0.0
            idx = self._find_combo_float_idx(cb, fval)
            cb.setCurrentIndex(idx if idx >= 0 else 0)
            cb.blockSignals(False)

    def _sync_footer_widths(self):
        if not hasattr(self, "footer_labels"):
            return
        for i in range(min(7, len(self.footer_labels))):
            if not self.tree.isColumnHidden(i):
                w = self.tree.columnWidth(i)
                if w > 0:
                    self.footer_labels[i].setFixedWidth(w)

    def _apply_col_widths(self):
        header = self.tree.header()
        header.setStretchLastSection(False)
        total = self.tree.viewport().width() or self.win_w
        s = sum(self.col_weights) or 1
        for i in range(min(len(self.col_weights), 7)):
            w = max(24, int(total * self.col_weights[i] / s))
            self.tree.setColumnWidth(i, w)
        header.setStretchLastSection(True)
        self._sync_footer_widths()

    def apply_delegate_settings(self):
        self.delegate.settings = {
            "enabled": self.hi_enabled,
            "color": self.hi_color,
            "thickness": self.hi_thickness,
            "cols": {2: self.hi_dl_s, 3: self.hi_ul_s, 4: self.hi_dl_t, 5: self.hi_ul_t},
        }

    def toggle_cols(self):
        self.show_dl = self.cb_dl.isChecked()
        self.show_ul = self.cb_ul.isChecked()
        self.tree.setColumnHidden(2, not self.show_dl)
        self.tree.setColumnHidden(4, not self.show_dl)
        self.tree.setColumnHidden(3, not self.show_ul)
        self.tree.setColumnHidden(5, not self.show_ul)
        if hasattr(self, "footer_labels"):
            self.footer_labels[2].setHidden(not self.show_dl)
            self.footer_labels[4].setHidden(not self.show_dl)
            self.footer_labels[3].setHidden(not self.show_ul)
            self.footer_labels[5].setHidden(not self.show_ul)
        self.save_settings()
        QTimer.singleShot(0, self._sync_footer_widths)

    def on_sort_changed(self, i, o):
        if i != self.current_sort_col and o == Qt.SortOrder.AscendingOrder:
            self.tree.header().blockSignals(True)
            self.tree.header().setSortIndicator(i, Qt.SortOrder.DescendingOrder)
            self.tree.header().blockSignals(False)
            self.current_sort_col = i
            self.current_sort_order = Qt.SortOrder.DescendingOrder
            self.tree.sortByColumn(i, Qt.SortOrder.DescendingOrder)
            self.save_settings()
            return
        self.current_sort_col = i
        self.current_sort_order = o
        self.save_settings()

    def _on_scope_changed(self, text):
        self.net_scope = text
        self.save_settings()

    def _update_status_indicator(self):
        if self.monitor.capture_error:
            msg = self.monitor.capture_error
            if "access" in msg.lower() or "privilege" in msg.lower() or "5" in msg:
                self.status_lbl.setText("⚠ RUN AS ADMINISTRATOR (WinDivert denied)")
            else:
                self.status_lbl.setText(f"⚠ CAPTURE ERROR: {msg[:48]}")
            self.status_lbl.setStyleSheet(f"color:{CP_RED};font-size:8.5pt;font-weight:bold;")
        elif self.monitor.flow_active:
            self.status_lbl.setText("● IPv4+IPv6 | FLOW+CONN")
            self.status_lbl.setStyleSheet(f"color:{CP_GREEN};font-size:8.5pt;font-weight:bold;")
        else:
            self.status_lbl.setText("● IPv4+IPv6 | CONN FALLBACK")
            self.status_lbl.setStyleSheet(f"color:{CP_YELLOW};font-size:8.5pt;font-weight:bold;")

    def update_stats(self):
        self._update_status_indicator()
        snap, dl_t, ul_t, persist_groups = self.stats.get_snapshot(self.net_scope)
        total_dl_acc = sum(e["dl_total"] for e in snap)
        total_ul_acc = sum(e["ul_total"] for e in snap)

        if hasattr(self, "footer_labels"):
            self.footer_labels[2].setText(format_size(dl_t, self.unit, is_speed=True))
            self.footer_labels[2].setStyleSheet(
                f"padding:5px;font-weight:bold;color:{CP_CYAN if dl_t > 0 else CP_TEXT};border-right:1px solid {CP_DIM};"
            )
            self.footer_labels[3].setText(format_size(ul_t, self.unit, is_speed=True))
            self.footer_labels[3].setStyleSheet(
                f"padding:5px;font-weight:bold;color:{CP_ORANGE if ul_t > 0 else CP_TEXT};border-right:1px solid {CP_DIM};"
            )
            self.footer_labels[4].setText(format_size(total_dl_acc, "MB/s"))
            self.footer_labels[4].setStyleSheet(
                f"padding:5px;font-weight:bold;color:{CP_YELLOW};border-right:1px solid {CP_DIM};"
            )
            self.footer_labels[5].setText(format_size(total_ul_acc, "MB/s"))
            self.footer_labels[5].setStyleSheet(
                f"padding:5px;font-weight:bold;color:{CP_GREEN};border-right:1px solid {CP_DIM};"
            )

        # Group display snapshot by app name
        groups = {}
        max_v = {2: 0, 3: 0, 4: 0, 5: 0}
        for d in snap:
            n = d["name"]
            if n not in groups:
                groups[n] = {"dl_s": 0.0, "ul_s": 0.0, "dl_t": 0, "ul_t": 0, "exe": d["exe"], "items": []}
            g = groups[n]
            g["dl_s"] += d["dl_speed"]
            g["ul_s"] += d["ul_speed"]
            g["dl_t"] += d["dl_total"]
            g["ul_t"] += d["ul_total"]
            if not g["exe"] and d["exe"]:
                g["exe"] = d["exe"]
            g["items"].append(d)
            max_v[2] = max(max_v[2], g["dl_s"])
            max_v[3] = max(max_v[3], g["ul_s"])
            max_v[4] = max(max_v[4], g["dl_t"])
            max_v[5] = max(max_v[5], g["ul_t"])
        self.delegate.max_values = max_v

        try:
            fs_mb = self.filter_combo.currentData()
            fs = (float(fs_mb) if fs_mb is not None else 0.0) * 1048576.0
        except (TypeError, ValueError):
            fs = 0.0
        try:
            ft_mb = self.filter_total_combo.currentData()
            ft = (float(ft_mb) if ft_mb is not None else 0.0) * 1048576.0
        except (TypeError, ValueError):
            ft = 0.0

        exe_map = self.stats.get_exe_map()
        self.tree.setSortingEnabled(False)
        exs = {
            self.tree.topLevelItem(i).text(1): self.tree.topLevelItem(i)
            for i in range(self.tree.topLevelItemCount())
        }

        for n, gd in groups.items():
            is_new = n not in exs
            r = exs[n] if not is_new else TreeItem(self.tree)
            r.setText(1, n)

            if n == SYSTEM_PROC_NAME:
                r.setFlags(r.flags() & ~Qt.ItemFlag.ItemIsUserCheckable)
            else:
                r.setFlags(r.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                if is_new:
                    r.setCheckState(
                        6, Qt.CheckState.Checked if n in self.blocked_names else Qt.CheckState.Unchecked
                    )

            exe = gd["exe"] or exe_map.get(n, "")
            if exe and os.path.exists(exe) and exe not in self.icon_cache:
                self.icon_cache[exe] = self.icon_provider.icon(QFileInfo(exe)).pixmap(QSize(24, 24))
            if exe in self.icon_cache:
                r.setIcon(0, QIcon(self.icon_cache[exe]))

            r.setText(2, format_size(gd["dl_s"], self.unit, is_speed=True))
            r.setData(2, Qt.ItemDataRole.UserRole, gd["dl_s"])
            r.setText(3, format_size(gd["ul_s"], self.unit, is_speed=True))
            r.setData(3, Qt.ItemDataRole.UserRole, gd["ul_s"])
            r.setText(4, format_size(gd["dl_t"], "MB/s"))
            r.setData(4, Qt.ItemDataRole.UserRole, gd["dl_t"])
            r.setText(5, format_size(gd["ul_t"], "MB/s"))
            r.setData(5, Qt.ItemDataRole.UserRole, gd["ul_t"])
            r.setSizeHint(0, QSize(0, self.row_height))
            r.setForeground(2, QColor(CP_CYAN if gd["dl_s"] > 0 else CP_TEXT))
            r.setForeground(3, QColor(CP_ORANGE if gd["ul_s"] > 0 else CP_TEXT))
            r.setForeground(4, QColor(CP_YELLOW))
            r.setForeground(5, QColor(CP_GREEN))

            hide_spd = (gd["dl_s"] < fs and gd["ul_s"] < fs) if fs > 0 else False
            hide_tot = (gd["dl_t"] < ft and gd["ul_t"] < ft) if ft > 0 else False
            if fs > 0 and ft > 0:
                r.setHidden(hide_spd and hide_tot)
            else:
                r.setHidden(hide_spd or hide_tot)

            if len(gd["items"]) > 1:
                eps = {r.child(j).text(1): r.child(j) for j in range(r.childCount())}
                nps = set()
                for item_d in gd["items"]:
                    pt = f"PID: {item_d['pid']}"
                    nps.add(pt)
                    c = eps[pt] if pt in eps else TreeItem(r)
                    c.setText(1, pt)
                    c.setText(2, format_size(item_d["dl_speed"], self.unit, is_speed=True))
                    c.setData(2, Qt.ItemDataRole.UserRole, item_d["dl_speed"])
                    c.setText(3, format_size(item_d["ul_speed"], self.unit, is_speed=True))
                    c.setData(3, Qt.ItemDataRole.UserRole, item_d["ul_speed"])
                    c.setText(4, format_size(item_d["dl_total"], "MB/s"))
                    c.setData(4, Qt.ItemDataRole.UserRole, item_d["dl_total"])
                    c.setText(5, format_size(item_d["ul_total"], "MB/s"))
                    c.setData(5, Qt.ItemDataRole.UserRole, item_d["ul_total"])
                    c.setSizeHint(0, QSize(0, self.row_height))
                    for col in range(1, 6):
                        c.setForeground(col, QColor(CP_SUBTEXT))
                for pt, child in eps.items():
                    if pt not in nps:
                        r.removeChild(child)
            else:
                for j in reversed(range(r.childCount())):
                    r.removeChild(r.child(j))

        for i in reversed(range(self.tree.topLevelItemCount())):
            if self.tree.topLevelItem(i).text(1) not in groups:
                self.tree.takeTopLevelItem(i)

        self.tree.setSortingEnabled(True)
        self.tree.sortByColumn(self.current_sort_col, self.current_sort_order)
        self.tree.viewport().update()

        # Persist combined (WAN+LAN) totals & daily increments, throttled
        self._queue_db(persist_groups)
        self._flush_db(force=False)
        self._sync_blocked(exe_map)

        # Write combined (WAN+LAN) live snapshot to shared memory (payload before length)
        if self._shm:
            try:
                shm_snap = [
                    {
                        "n": name,
                        "d": round(pg["dl_s"] / 1048576.0, 4),
                        "u": round(pg["ul_s"] / 1048576.0, 4),
                    }
                    for name, pg in persist_groups.items()
                    if pg["dl_s"] > 0 or pg["ul_s"] > 0
                ]
                raw = json.dumps(shm_snap, separators=(",", ":")).encode("utf-8")
                length = len(raw)
                if length + 4 <= SHM_SIZE:
                    self._shm.buf[4 : 4 + length] = raw
                    self._shm.buf[0:4] = length.to_bytes(4, "little")
            except Exception as e:
                print(f"[shm] write failed: {e}")

    def _queue_db(self, persist_groups):
        today = datetime.now().strftime("%Y-%m-%d")
        for n, pg in persist_groups.items():
            self._pending_db_totals[n] = (pg["dl_t"], pg["ul_t"])
            if pg["dl_inc"] > 0 or pg["ul_inc"] > 0:
                key = (today, n)
                cur = self._pending_daily.get(key)
                if cur is None:
                    self._pending_daily[key] = [pg["dl_inc"], pg["ul_inc"]]
                else:
                    cur[0] += pg["dl_inc"]
                    cur[1] += pg["ul_inc"]

    def _flush_db(self, force=False):
        now = time.monotonic()
        if not force and (now - self._last_db_flush) < DB_FLUSH_INTERVAL:
            return
        self._last_db_flush = now
        totals = self._pending_db_totals
        daily = self._pending_daily
        if not totals and not daily:
            return
        self._pending_db_totals = {}
        self._pending_daily = {}
        self.db.flush(totals, daily)

    def show_calendar(self):
        self._flush_db(force=True)
        dlg = DailyUsageDialog(self, self.db)
        dlg.exec()

    def _run_netsh(self, args):
        r = subprocess.run(
            ["netsh", "advfirewall", "firewall", *args],
            capture_output=True,
            text=True,
            creationflags=0x08000000,
        )
        out = (r.stdout or r.stderr or "").strip()
        print(f"[fw] {' '.join(args)}: {out}")

    def _fw_block(self, exe, block):
        rule = f"NSH_BLOCK_{os.path.basename(exe)}"
        if block:
            self._run_netsh(["add", "rule", f"name={rule}", "dir=out", "action=block", f"program={exe}", "enable=yes"])
            self._run_netsh(["add", "rule", f"name={rule}_in", "dir=in", "action=block", f"program={exe}", "enable=yes"])
        else:
            self._run_netsh(["delete", "rule", f"name={rule}"])
            self._run_netsh(["delete", "rule", f"name={rule}_in"])

    def _fw_unblock(self, proc_name, exe=""):
        rule_base = os.path.basename(exe) if exe else proc_name
        rule = f"NSH_BLOCK_{rule_base}"
        for r_name in (rule, f"{rule}_in"):
            self._run_netsh(["delete", "rule", f"name={r_name}"])

    def _sync_blocked(self, exe_map):
        new_blocked = set()
        for i in range(self.tree.topLevelItemCount()):
            r = self.tree.topLevelItem(i)
            name = r.text(1)
            if name == SYSTEM_PROC_NAME:
                continue
            if r.checkState(6) == Qt.CheckState.Checked:
                new_blocked.add(name)

        # Apply deferred firewall rules for previously blocked DB-only apps that just started
        changed = new_blocked != self.blocked_names
        for n in new_blocked:
            if n in exe_map and not self.blocked_exe.get(n):
                exe = exe_map[n]
                self.blocked_exe[n] = exe
                threading.Thread(target=self._fw_block, args=(exe, True), daemon=True).start()
                changed = True

        if not changed:
            return

        for n in new_blocked - self.blocked_names:
            exe = exe_map.get(n, "")
            if exe:
                self.blocked_exe[n] = exe
                threading.Thread(target=self._fw_block, args=(exe, True), daemon=True).start()
            else:
                # Remember blocked intent until the process runs and its exe path is known
                self.blocked_exe[n] = ""

        for n in self.blocked_names - new_blocked:
            exe = self.blocked_exe.pop(n, "")
            threading.Thread(target=self._fw_unblock, args=(n, exe), daemon=True).start()

        self.blocked_names = new_blocked
        save_blocked_json(self.blocked_exe)

    def reset_db(self):
        self._pending_db_totals.clear()
        self.db.reset()
        self.stats.reset_totals()
        for n in list(self.blocked_names):
            exe = self.blocked_exe.get(n, "")
            threading.Thread(target=self._fw_unblock, args=(n, exe), daemon=True).start()
        self.blocked_names.clear()
        self.blocked_exe.clear()
        save_blocked_json({})
        self.tree.clear()

    def show_settings(self):
        curr = {
            "unit": self.unit,
            "win_w": self.width(),
            "win_h": self.height(),
            "row_height": self.row_height,
            "col_weights": self.col_weights,
            "hi_enabled": self.hi_enabled,
            "hi_color": self.hi_color,
            "hi_thickness": self.hi_thickness,
            "hi_dl_s": self.hi_dl_s,
            "hi_ul_s": self.hi_ul_s,
            "hi_dl_t": self.hi_dl_t,
            "hi_ul_t": self.hi_ul_t,
            "filter_presets": self.filter_presets,
            "minimize_to_tray": self.minimize_to_tray,
        }
        dlg = SettingsDialog(self, curr)
        if dlg.exec():
            ns = dlg.get_settings()
            self.unit = ns["unit"]
            self.row_height = ns["row_height"]
            self.resize(ns["win_w"], ns["win_h"])
            self.hi_enabled = ns["hi_enabled"]
            self.hi_color = ns["hi_color"]
            self.hi_thickness = ns["hi_thickness"]
            self.hi_dl_s = ns["hi_dl_s"]
            self.hi_ul_s = ns["hi_ul_s"]
            self.hi_dl_t = ns["hi_dl_t"]
            self.hi_ul_t = ns["hi_ul_t"]
            self.col_weights = ns["col_weights"]
            self.filter_presets = ns["filter_presets"]
            self.minimize_to_tray = ns["minimize_to_tray"]
            self._rebuild_filter_combo()
            self.apply_delegate_settings()
            self._apply_col_widths()
            self.save_settings()
            self.update_stats()

    def restart_app(self):
        self._shutdown_resources(unlink_shm=False)
        os.execl(sys.executable, sys.executable, *sys.argv)

    def closeEvent(self, e):
        if self.minimize_to_tray:
            e.ignore()
            self.hide()
        else:
            self.full_exit()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = App()
    window.show()
    sys.exit(app.exec())
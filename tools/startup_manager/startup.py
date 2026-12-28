"""Cyberpunk PowerShell startup-item manager GUI."""
from __future__ import annotations

# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "PyQt6",
# ]
# ///

import base64
import ctypes
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid


DEPENDENCIES = (
    ("PyQt6", "PyQt6"),
)


def ensure_dependencies() -> None:
    """Install missing packages into the interpreter running this script."""
    missing = sorted({
        package
        for module, package in DEPENDENCIES
        if importlib.util.find_spec(module) is None
    })
    if not missing:
        return

    uv = shutil.which("uv")
    if uv:
        command = [uv, "pip", "install", "--python", sys.executable, *missing]
    else:
        command = [sys.executable, "-m", "pip", "install", *missing]

    try:
        subprocess.check_call(command)
    except (OSError, subprocess.CalledProcessError) as exc:
        packages = ", ".join(missing)
        raise RuntimeError(
            f"Dependency installation failed for {packages} "
            f"using interpreter {sys.executable}."
        ) from exc


ensure_dependencies()

import PyQt6

# Fix for Qt platform plugin issue when PyQt6 plugins live under package dir
qt_plugin_path = os.path.join(os.path.dirname(PyQt6.__file__), "Qt6", "plugins")
if os.path.isdir(qt_plugin_path):
    os.environ["QT_QPA_PLATFORM_PLUGIN_PATH"] = qt_plugin_path

import winreg
from PyQt6.QtCore import QByteArray, QSettings, QSize, Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QFont, QIcon, QPainter, QPixmap
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from gemini_credentials import delete_gemini_api_key, load_gemini_api_key, save_gemini_api_key
from gemini_support import GeminiClient

# Constants
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
JSON_FILE = os.path.join(SCRIPT_DIR, "startup_items.json")
JSON_BACKUP_FILE = f"{JSON_FILE}.bak"
DEFAULT_PS1 = os.path.join(os.path.expanduser("~"), "Desktop", "myStartup.ps1")
DISABLED_BACKUP_DIR = os.path.join(SCRIPT_DIR, "disabled_startup_backups")
LEGACY_VBS_DIR = os.path.join(SCRIPT_DIR, "vbs")
LEGACY_AHK_DIR = os.path.join(SCRIPT_DIR, "ahk_wrappers")
USER_TASK_NAME = "StartupManager_User"
ADMIN_TASK_NAME = "StartupManager_Admin"

REGISTRY_TARGETS = (
    (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", "HKCU"),
    (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\RunOnce", "HKCU"),
    (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Run", "HKLM"),
    (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\RunOnce", "HKLM"),
    (winreg.HKEY_LOCAL_MACHINE, r"Software\Wow6432Node\Microsoft\Windows\CurrentVersion\Run", "HKLM"),
    (winreg.HKEY_LOCAL_MACHINE, r"Software\Wow6432Node\Microsoft\Windows\CurrentVersion\RunOnce", "HKLM"),
)

STARTUP_APPROVED_TARGETS = (
    (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run", "HKCU_RUN"),
    (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run", "HKLM_RUN"),
    (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run32", "HKLM_RUN32"),
    (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\StartupFolder", "HKCU_FOLDER"),
    (winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\StartupFolder", "HKLM_FOLDER"),
)

INTERPRETER_NAMES = {
    "python",
    "python.exe",
    "pythonw",
    "pythonw.exe",
    "autohotkey",
    "autohotkey.exe",
    "autohotkey64.exe",
    "autohotkey32.exe",
    "wscript",
    "wscript.exe",
    "cscript",
    "cscript.exe",
    "cmd",
    "cmd.exe",
    "powershell",
    "powershell.exe",
    "pwsh",
    "pwsh.exe",
}

SCRIPT_EXT_RE = re.compile(
    r'^"?([A-Za-z]:\\[^"]*?\.(?:py|pyw|ahk|ps1|bat|cmd|vbs|exe))"?(?:\s|$)',
    flags=re.IGNORECASE,
)
UNQUOTED_SCRIPT_ARG_RE = re.compile(
    r"^([A-Za-z]:\\.+?\.(?:py|pyw|ahk|ps1|bat|cmd|vbs))(\s+.*)?$",
    flags=re.IGNORECASE,
)
URI_SCHEME_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:$")
INVALID_FILENAME_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')

# Cyberpunk Palette
CP_BG = "#050505"           # Main Background (almost black)
CP_PANEL = "#111111"        # Panel Background
CP_YELLOW = "#FCEE0A"       # Cyber Yellow (Primary Accent)
CP_CYAN = "#00F0FF"         # Neon Cyan (Secondary Accent)
CP_RED = "#FF003C"          # Neon Red (Error/Delete)
CP_ORANGE = "#FFA500"       # Warning / Delayed
CP_DIM = "#3a3a3a"          # Dimmed/Inactive
CP_TEXT = "#E0E0E0"         # Main Text
CP_SUBTEXT = "#808080"      # Sub Text
CP_GREEN = "#00FF88"        # Neon Green (OK)

SVGS = {
    "PLUS": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="5" x2="12" y2="19"></line><line x1="5" y1="12" x2="19" y2="12"></line></svg>',
    "REFRESH": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="23 4 23 10 17 10"></polyline><polyline points="1 20 1 14 7 14"></polyline><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"></path></svg>',
    "FOLDER": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"></path></svg>',
    "TERMINAL": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="4 17 10 11 4 5"></polyline><line x1="12" y1="19" x2="20" y2="19"></line></svg>',
    "MONITOR": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="3" width="20" height="14" rx="2" ry="2"></rect><line x1="8" y1="21" x2="16" y2="21"></line><line x1="12" y1="17" x2="12" y2="21"></line></svg>',
    "KEY": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="7.5" cy="15.5" r="5.5"></circle><path d="M21 2l-9.6 9.6"></path><path d="M15.5 7.5l2 2 3.5-3.5"></path></svg>',
    "CLOCK": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"></circle><polyline points="12 6 12 12 16 14"></polyline></svg>',
    "TRASH": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="3 6 5 6 21 6"></polyline><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path></svg>',
    "LAYERS": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="12 2 2 7 12 12 22 7 12 2"></polygon><polyline points="2 17 12 22 22 17"></polyline><polyline points="2 12 12 17 22 12"></polyline></svg>',
    "COPY": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path></svg>',
}

DIALOG_STYLE = f"""
    QDialog {{ background-color: {CP_BG}; border: 1px solid {CP_DIM}; }}
    QLabel {{ color: {CP_CYAN}; font-family: 'Consolas'; }}
    QPlainTextEdit, QListWidget, QTableWidget {{
        background-color: {CP_PANEL};
        color: {CP_TEXT};
        border: 1px solid {CP_DIM};
        gridline-color: {CP_DIM};
        font-family: 'Consolas';
    }}
    QHeaderView::section {{
        background-color: {CP_BG};
        color: {CP_YELLOW};
        border: 1px solid {CP_DIM};
        font-family: 'Consolas';
        padding: 4px;
    }}
    QMessageBox {{ background-color: {CP_BG}; }}
    QMessageBox QLabel {{ color: {CP_TEXT}; font-family: 'Consolas'; }}
"""

GLOBAL_APP_STYLE = f"""
    QMessageBox {{ background-color: {CP_BG}; }}
    QMessageBox QLabel {{ color: {CP_TEXT}; font-family: 'Consolas'; }}
    QMessageBox QPushButton {{
        background-color: {CP_PANEL};
        color: {CP_CYAN};
        border: 1px solid {CP_CYAN};
        padding: 5px 14px;
        font-family: 'Consolas';
    }}
    QMessageBox QPushButton:hover {{
        background-color: {CP_CYAN};
        color: {CP_BG};
    }}
"""


# ---------------------------------------------------------------------------
# Pure helper functions (item normalization, quoting, PS1 generation, OS)
# ---------------------------------------------------------------------------

def is_process_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def ps_quote(value: str) -> str:
    """Wrap a value in a PowerShell single-quoted literal."""
    return "'" + str(value).replace("'", "''") + "'"


def encode_ps_command(script: str) -> str:
    """Encode a PowerShell script as UTF-16LE base64 for -EncodedCommand."""
    return base64.b64encode(script.encode("utf-16-le")).decode("ascii")


def sanitize_filename(name: str) -> str:
    cleaned = INVALID_FILENAME_RE.sub("_", name).strip(" .")
    return cleaned or "startup_item"


def get_startup_dirs() -> list[str]:
    return [
        os.path.expandvars(r"%ProgramData%\Microsoft\Windows\Start Menu\Programs\Startup"),
        os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"),
    ]


def get_item_path(item: dict) -> str:
    paths = item.get("paths")
    if isinstance(paths, list) and paths:
        return str(paths[0] or "").strip()
    if isinstance(item.get("path"), str):
        return item["path"].strip()
    return ""


def get_item_hide_terminal(item: dict) -> bool:
    if "hide_terminal" in item:
        return bool(item.get("hide_terminal"))
    if "show_terminal" in item:
        return not bool(item.get("show_terminal"))
    return False


def normalize_item(raw: dict) -> dict:
    """Normalize schema while preserving all existing/legacy metadata keys."""
    item = dict(raw)
    if not item.get("id"):
        item["id"] = uuid.uuid4().hex
    item["name"] = str(item.get("name", "") or "").strip()
    if item.get("type") not in ("App", "Command"):
        item["type"] = "Command"
    path = get_item_path(item)
    item["paths"] = [path] if path else [""]
    item["Command"] = str(item.get("Command", "") or "")
    item["working_dir"] = str(item.get("working_dir", "") or "").strip()
    item["hide_terminal"] = get_item_hide_terminal(item)
    item["run_as_admin"] = bool(item.get("run_as_admin", False))
    try:
        item["delay_seconds"] = max(0, int(item.get("delay_seconds", 0) or 0))
    except (TypeError, ValueError):
        item["delay_seconds"] = 0
    item["script_enabled"] = bool(item.get("script_enabled", False))
    item["custom_ps1_enabled"] = bool(item.get("custom_ps1_enabled", False))
    item["ps1_command"] = str(item.get("ps1_command", "") or "")
    if "added_at" not in item:
        item["added_at"] = time.time()
    item.setdefault("ExecutableType", "other")
    return item


def get_admin_ps1_path(user_ps1_path: str) -> str:
    base, ext = os.path.splitext(user_ps1_path)
    return f"{base}_admin{ext or '.ps1'}"


def get_log_path(user_ps1_path: str) -> str:
    return os.path.join(os.path.dirname(os.path.abspath(user_ps1_path)), "startup.log")


def find_ahk_v2_exe() -> str:
    candidates = (
        r"C:\Program Files\AutoHotkey\v2\AutoHotkey64.exe",
        r"C:\Program Files\AutoHotkey\v2\AutoHotkey.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\AutoHotkey\v2\AutoHotkey64.exe"),
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\AutoHotkey\v2\AutoHotkey.exe"),
    )
    for path in candidates:
        if os.path.isfile(path):
            return path
    found = shutil.which("AutoHotkey64.exe") or shutil.which("AutoHotkey.exe")
    return found or ""


def is_interpreter_path(path: str) -> bool:
    return os.path.basename(path).lower() in INTERPRETER_NAMES


def extract_script_path_from_args(args: str) -> str:
    text = str(args or "").strip()
    if not text:
        return ""
    match = SCRIPT_EXT_RE.match(text)
    if match:
        return match.group(1)
    if os.path.isabs(text) and os.path.exists(os.path.expandvars(text)):
        return text
    return ""


def format_arg_string(args: str) -> str:
    """Quote a leading unquoted Windows script path so spaces don't break launching."""
    text = str(args or "").strip()
    if not text:
        return ""
    if text.startswith(('"', "'")):
        return text
    match = UNQUOTED_SCRIPT_ARG_RE.match(text)
    if match:
        script_part = match.group(1)
        rest = match.group(2) or ""
        return f'"{script_part}"{rest}'
    if re.match(r"^[A-Za-z]:\\", text) and " " in text and os.path.exists(os.path.expandvars(text)):
        return f'"{text}"'
    return text


def infer_working_dir(item: dict) -> str:
    explicit = str(item.get("working_dir", "") or "").strip()
    if explicit:
        return explicit
    path = get_item_path(item)
    args = item.get("Command", "")
    if is_interpreter_path(path):
        script_path = extract_script_path_from_args(args)
        if script_path:
            return os.path.dirname(script_path)
    expanded = os.path.expandvars(os.path.expanduser(path)) if path else ""
    if expanded and os.path.isabs(expanded):
        if os.path.isdir(expanded):
            return expanded
        return os.path.dirname(expanded)
    return ""


def resolve_path_exists(path: str) -> bool:
    if not path:
        return False
    if URI_SCHEME_RE.match(path):
        return True
    expanded = os.path.expandvars(os.path.expanduser(path))
    if os.path.exists(expanded):
        return True
    if os.sep not in expanded and "/" not in expanded:
        return shutil.which(expanded) is not None
    return False


def check_item_missing_reason(item: dict) -> str:
    path = get_item_path(item)
    if not path:
        return "Empty executable path"
    if not resolve_path_exists(path):
        return f"Path not found: {path}"
    if is_interpreter_path(path):
        script_path = extract_script_path_from_args(item.get("Command", ""))
        if script_path and not os.path.exists(os.path.expandvars(script_path)):
            return f"Script not found: {script_path}"
    working_dir = str(item.get("working_dir", "") or "").strip()
    if working_dir and not os.path.isdir(os.path.expandvars(working_dir)):
        return f"Working directory not found: {working_dir}"
    return ""


def parse_windows_command_line(raw: str) -> tuple[str, str]:
    """Parse quoted or unquoted Windows command lines including paths with spaces."""
    val = str(raw or "").strip()
    if not val:
        return "", ""
    if val.startswith('"'):
        end = val.find('"', 1)
        if end != -1:
            return val[1:end].strip(), val[end + 1:].strip()
        return val.strip('"').strip(), ""
    match = re.match(
        r"^(.+?\.(?:exe|bat|cmd|com|vbs|ps1|ahk|py|pyw))(?:\s+(.*))?$",
        val,
        flags=re.IGNORECASE,
    )
    if match:
        return match.group(1).strip(), (match.group(2) or "").strip()
    parts = val.split(" ")
    for idx in range(len(parts), 0, -1):
        candidate = " ".join(parts[:idx])
        if os.path.exists(os.path.expandvars(candidate)):
            return candidate, " ".join(parts[idx:]).strip()
    split = val.split(" ", 1)
    return split[0], (split[1] if len(split) > 1 else "").strip()


def resolve_launch_spec(item: dict) -> tuple[str, str, str]:
    """Return (file_path, arguments_string, working_dir) for PowerShell Start-Process."""
    raw_path = get_item_path(item)
    raw_args = format_arg_string(item.get("Command", ""))
    working_dir = infer_working_dir(item)
    ext = os.path.splitext(raw_path)[1].lower()

    if ext == ".ps1":
        arg_tail = f" {raw_args}" if raw_args else ""
        return (
            "powershell.exe",
            f'-NoProfile -ExecutionPolicy Bypass -File "{raw_path}"{arg_tail}',
            working_dir or os.path.dirname(raw_path),
        )
    if ext in (".py", ".pyw"):
        exe = "pythonw.exe" if ext == ".pyw" else "python.exe"
        arg_tail = f" {raw_args}" if raw_args else ""
        return exe, f'"{raw_path}"{arg_tail}', working_dir or os.path.dirname(raw_path)
    if ext == ".ahk":
        ahk_exe = find_ahk_v2_exe()
        if ahk_exe:
            arg_tail = f" {raw_args}" if raw_args else ""
            return ahk_exe, f'"{raw_path}"{arg_tail}', working_dir or os.path.dirname(raw_path)
    return raw_path, raw_args, working_dir


def build_ps1_invocation(item: dict, *, include_delay: bool = True, force_runas: bool = False) -> str:
    """Build the PowerShell command snippet for one startup item."""
    name = item.get("name", "Unnamed")
    delay = int(item.get("delay_seconds", 0) or 0) if include_delay else 0
    hide = get_item_hide_terminal(item)
    custom_enabled = bool(item.get("custom_ps1_enabled"))
    custom_cmd = str(item.get("ps1_command", "") or "").strip()

    if custom_enabled and custom_cmd:
        lines = []
        if delay > 0:
            lines.append(f"Start-Sleep -Seconds {delay}")
        lines.append("try {")
        lines.append(f"    {custom_cmd}")
        lines.append(f"    Write-StartupLog 'OK (custom): ' {ps_quote(name)}")
        lines.append("} catch {")
        lines.append(f"    Write-StartupLog ('FAIL (custom): ' + {ps_quote(name)} + ' - ' + $_.Exception.Message)")
        lines.append("}")
        return "\n".join(lines)

    file_path, arguments, working_dir = resolve_launch_spec(item)
    parts = [
        "Start-Item",
        f"-Name {ps_quote(name)}",
        f"-FilePath {ps_quote(file_path)}",
    ]
    if arguments:
        parts.append(f"-Arguments {ps_quote(arguments)}")
    if working_dir:
        parts.append(f"-WorkingDirectory {ps_quote(working_dir)}")
    if hide:
        parts.append("-Hidden")
    if delay > 0:
        parts.append(f"-DelaySeconds {delay}")
    if force_runas:
        parts.append("-RunAs")
    return " ".join(parts)


PS1_HELPER_TEMPLATE = """# Auto-generated by SYSTEM // STARTUP_CONTROL ({label})
# Do not edit generated lines directly; edit entries in Startup Manager.
$ErrorActionPreference = 'Continue'
$LogFile = {log_path}

function Write-StartupLog {{
    param([string]$Message)
    try {{
        Add-Content -LiteralPath $LogFile -Value "[$(Get-Date -Format 's')] $Message" -Encoding UTF8
    }} catch {{}}
}}

function Start-Item {{
    param(
        [Parameter(Mandatory=$true)][string]$Name,
        [Parameter(Mandatory=$true)][string]$FilePath,
        [string]$Arguments = '',
        [string]$WorkingDirectory = '',
        [switch]$Hidden,
        [int]$DelaySeconds = 0,
        [switch]$RunAs
    )
    if ($DelaySeconds -gt 0) {{
        Start-Sleep -Seconds $DelaySeconds
    }}
    try {{
        $params = @{{
            FilePath = $FilePath
            ErrorAction = 'Stop'
        }}
        if ($Arguments) {{
            $params.ArgumentList = $Arguments
        }}
        if ($WorkingDirectory -and (Test-Path -LiteralPath $WorkingDirectory)) {{
            $params.WorkingDirectory = $WorkingDirectory
        }}
        if ($Hidden) {{
            $params.WindowStyle = 'Hidden'
        }}
        if ($RunAs) {{
            $params.Verb = 'RunAs'
        }}
        Start-Process @params
        Write-StartupLog "OK: $Name"
    }} catch {{
        Write-StartupLog "FAIL: $Name - $($_.Exception.Message)"
    }}
}}

Write-StartupLog "=== STARTUP RUN ({label}) ==="
"""


def write_text_atomic(path: str, content: str, encoding: str = "utf-8") -> None:
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(dir=parent, prefix=".tmp_", suffix=os.path.splitext(path)[1])
    try:
        with os.fdopen(fd, "w", encoding=encoding, newline="\r\n") as handle:
            handle.write(content)
        os.replace(tmp_path, path)
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


def build_ps1_document(items: list[dict], *, label: str, log_path: str) -> str:
    lines = [PS1_HELPER_TEMPLATE.format(label=label, log_path=ps_quote(log_path))]
    for item in items:
        lines.append(f"# {item.get('name', 'Unnamed')}")
        lines.append(build_ps1_invocation(item, include_delay=True))
        lines.append("")
    lines.append(f"Write-StartupLog '=== STARTUP COMPLETE ({label}) ==='")
    return "\n".join(lines) + "\n"


def read_startup_approved_map() -> dict[tuple[str, str], bool]:
    """Return {(scope, lower_name): is_enabled} from Windows StartupApproved keys."""
    status_map: dict[tuple[str, str], bool] = {}
    for hkey, key_path, scope in STARTUP_APPROVED_TARGETS:
        try:
            with winreg.OpenKey(hkey, key_path, 0, winreg.KEY_READ) as key:
                count = winreg.QueryInfoKey(key)[1]
                for idx in range(count):
                    name, data, _ = winreg.EnumValue(key, idx)
                    if isinstance(data, (bytes, bytearray)) and len(data) >= 1:
                        status_map[(scope, name.lower())] = (data[0] % 2 == 0)
        except OSError:
            continue
    return status_map


def scan_registry_sources() -> list[dict]:
    approved = read_startup_approved_map()
    entries: list[dict] = []
    for hkey, key_path, hive_name in REGISTRY_TARGETS:
        scope = "HKCU_RUN" if hive_name == "HKCU" else (
            "HKLM_RUN32" if "Wow6432Node" in key_path else "HKLM_RUN"
        )
        try:
            with winreg.OpenKey(hkey, key_path, 0, winreg.KEY_READ) as key:
                count = winreg.QueryInfoKey(key)[1]
                for idx in range(count):
                    name, val, _ = winreg.EnumValue(key, idx)
                    path, args = parse_windows_command_line(str(val))
                    is_app = path.lower().endswith(".exe") and not is_interpreter_path(path)
                    entries.append({
                        "name": name,
                        "paths": [path],
                        "Command": args,
                        "type": "App" if is_app else "Command",
                        "added_at": time.time(),
                        "registry_hive": hive_name,
                        "registry_key_path": key_path,
                        "_source": "registry",
                        "_approved_enabled": approved.get((scope, name.lower()), True),
                    })
        except OSError:
            continue
    return entries


def scan_startup_folder_sources() -> list[dict]:
    approved = read_startup_approved_map()
    entries: list[dict] = []
    for idx, folder in enumerate(get_startup_dirs()):
        if not os.path.isdir(folder):
            continue
        scope = "HKLM_FOLDER" if idx == 0 else "HKCU_FOLDER"
        for filename in os.listdir(folder):
            if filename.lower() == "desktop.ini":
                continue
            full_path = os.path.join(folder, filename)
            if not os.path.isfile(full_path):
                continue
            stem = os.path.splitext(filename)[0]
            entries.append({
                "name": stem,
                "paths": [full_path],
                "Command": "",
                "type": "App",
                "added_at": time.time(),
                "_source": "folder",
                "_folder_file": full_path,
                "_approved_enabled": approved.get((scope, filename.lower()), True),
            })
    return entries


def query_scheduled_task_state(task_name: str) -> str:
    """Return 'READY', 'DISABLED', 'RUNNING', or 'MISSING' via schtasks.exe."""
    try:
        res = subprocess.run(
            ["schtasks", "/Query", "/TN", task_name, "/FO", "CSV", "/NH"],
            capture_output=True,
            text=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
            timeout=5,
        )
        if res.returncode != 0 or not res.stdout.strip():
            return "MISSING"
        line = res.stdout.strip().splitlines()[0]
        parts = [p.strip().strip('"') for p in line.split('","')]
        if len(parts) >= 3:
            return parts[2].upper()
        return "READY"
    except Exception:
        return "MISSING"


def register_bootstrap_task(task_name: str, ps1_path: str, *, elevated: bool) -> tuple[bool, str]:
    """Create or update an AtLogOn Scheduled Task launching a PS1 script headlessly."""
    if not os.path.isfile(ps1_path):
        return False, f"Script file does not exist yet: {ps1_path}"
    working_dir = os.path.dirname(os.path.abspath(ps1_path))
    ps_args = f'--headless powershell.exe -NoProfile -ExecutionPolicy Bypass -File "{ps1_path}"'
    run_level = "Highest" if elevated else "Limited"
    register_script = f"""
$ErrorActionPreference = 'Stop'
$action = New-ScheduledTaskAction -Execute 'conhost.exe' -Argument {ps_quote(ps_args)} -WorkingDirectory {ps_quote(working_dir)}
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew -Hidden
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\\$env:USERNAME" -LogonType Interactive -RunLevel {run_level}
Register-ScheduledTask -TaskName {ps_quote(task_name)} -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Force | Out-Null
"""
    encoded = encode_ps_command(register_script)
    try:
        if elevated and not is_process_admin():
            outer = (
                f"$p = Start-Process -FilePath 'powershell.exe' -Verb RunAs -Wait -PassThru "
                f"-ArgumentList '-NoProfile -ExecutionPolicy Bypass -EncodedCommand {encoded}'; "
                f"exit $p.ExitCode"
            )
            res = subprocess.run(
                ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", outer],
                capture_output=True,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
                timeout=120,
            )
        else:
            res = subprocess.run(
                ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-EncodedCommand", encoded],
                capture_output=True,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
                timeout=30,
            )
        if res.returncode == 0:
            return True, f"Task '{task_name}' registered ({run_level})."
        return False, (res.stderr or res.stdout or f"Exit code {res.returncode}").strip()
    except Exception as exc:
        return False, str(exc)


def remove_bootstrap_task(task_name: str, *, elevated: bool) -> tuple[bool, str]:
    remove_script = (
        f"$ErrorActionPreference = 'Stop'; "
        f"Unregister-ScheduledTask -TaskName {ps_quote(task_name)} -Confirm:$false"
    )
    encoded = encode_ps_command(remove_script)
    try:
        if elevated and not is_process_admin():
            outer = (
                f"$p = Start-Process -FilePath 'powershell.exe' -Verb RunAs -Wait -PassThru "
                f"-ArgumentList '-NoProfile -ExecutionPolicy Bypass -EncodedCommand {encoded}'; "
                f"exit $p.ExitCode"
            )
            res = subprocess.run(
                ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", outer],
                capture_output=True,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
                timeout=120,
            )
        else:
            res = subprocess.run(
                ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-EncodedCommand", encoded],
                capture_output=True,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
                timeout=30,
            )
        if res.returncode == 0:
            return True, f"Task '{task_name}' removed."
        return False, (res.stderr or res.stdout or f"Exit code {res.returncode}").strip()
    except Exception as exc:
        return False, str(exc)


def delete_registry_entry(hive_name: str, key_path: str, value_name: str) -> tuple[bool, str]:
    hkey = winreg.HKEY_LOCAL_MACHINE if hive_name == "HKLM" else winreg.HKEY_CURRENT_USER
    try:
        with winreg.OpenKey(hkey, key_path, 0, winreg.KEY_WRITE) as key:
            winreg.DeleteValue(key, value_name)
        return True, f"Removed {hive_name}\\{key_path}\\{value_name}"
    except FileNotFoundError:
        return True, "Already absent."
    except PermissionError:
        return False, f"Permission denied removing {hive_name}\\{value_name} (run as Admin)."
    except OSError as exc:
        return False, str(exc)


def backup_and_remove_shortcut(filepath: str) -> tuple[bool, str]:
    try:
        os.makedirs(DISABLED_BACKUP_DIR, exist_ok=True)
        dest = os.path.join(DISABLED_BACKUP_DIR, os.path.basename(filepath))
        if os.path.exists(dest):
            stem, ext = os.path.splitext(os.path.basename(filepath))
            dest = os.path.join(DISABLED_BACKUP_DIR, f"{stem}_{int(time.time())}{ext}")
        shutil.move(filepath, dest)
        return True, f"Moved to {dest}"
    except OSError as exc:
        return False, str(exc)


def disable_scheduled_task_entry(task_name: str, task_path: str = "\\") -> tuple[bool, str]:
    script = (
        f"$ErrorActionPreference = 'Stop'; "
        f"Disable-ScheduledTask -TaskName {ps_quote(task_name)} -TaskPath {ps_quote(task_path)} | Out-Null"
    )
    try:
        res = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-EncodedCommand", encode_ps_command(script)],
            capture_output=True,
            text=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
            timeout=20,
        )
        if res.returncode == 0:
            return True, f"Disabled task '{task_name}'"
        return False, (res.stderr or res.stdout or f"Exit code {res.returncode}").strip()
    except Exception as exc:
        return False, str(exc)


def cleanup_legacy_wrappers(item_name: str) -> None:
    safe_name = sanitize_filename(item_name)
    for folder, candidates in (
        (LEGACY_VBS_DIR, (f"{item_name}_admin.vbs", f"{item_name}_hidden.vbs", f"{safe_name}_admin.vbs", f"{safe_name}_hidden.vbs")),
        (LEGACY_AHK_DIR, (f"{item_name}_wrapper.ahk", f"{safe_name}_wrapper.ahk")),
    ):
        for fname in candidates:
            target = os.path.join(folder, fname)
            if os.path.isfile(target):
                try:
                    os.remove(target)
                except OSError:
                    pass


# ---------------------------------------------------------------------------
# UI Components & Background Workers
# ---------------------------------------------------------------------------

class CyberButton(QPushButton):
    def __init__(self, text="", parent=None, color=CP_YELLOW, is_outlined=False, svg_data=None):
        super().__init__(text, parent)
        self.color = color
        self.is_outlined = is_outlined
        self.svg_data = svg_data
        self.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(34)
        if svg_data:
            self.update_icon(self.color if self.is_outlined else CP_BG)
        self.update_style()

    def update_icon(self, color):
        if not self.svg_data:
            return
        colored_svg = self.svg_data.replace("currentColor", color)
        renderer = QSvgRenderer(QByteArray(colored_svg.encode()))
        pix = QPixmap(18, 18)
        pix.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pix)
        renderer.render(painter)
        painter.end()
        self.setIcon(QIcon(pix))
        self.setIconSize(QSize(18, 18))

    def enterEvent(self, event):
        if self.svg_data and self.isEnabled():
            self.update_icon(CP_BG if self.is_outlined else self.color)
        super().enterEvent(event)

    def leaveEvent(self, event):
        if self.svg_data and self.isEnabled():
            self.update_icon(self.color if self.is_outlined else CP_BG)
        super().leaveEvent(event)

    def update_style(self):
        if self.is_outlined:
            self.setStyleSheet(f"""
                QPushButton {{
                    background-color: transparent;
                    color: {self.color};
                    border: 2px solid {self.color};
                    padding: 5px 14px;
                    font-family: 'Consolas';
                }}
                QPushButton:hover {{
                    background-color: {self.color};
                    color: {CP_BG};
                }}
                QPushButton:disabled {{
                    color: {CP_DIM};
                    border-color: {CP_DIM};
                }}
            """)
        else:
            self.setStyleSheet(f"""
                QPushButton {{
                    background-color: {self.color};
                    color: {CP_BG};
                    border: none;
                    padding: 5px 14px;
                    font-family: 'Consolas';
                }}
                QPushButton:hover {{
                    background-color: {CP_BG};
                    color: {self.color};
                    border: 1px solid {self.color};
                }}
                QPushButton:disabled {{
                    background-color: {CP_DIM};
                    color: {CP_SUBTEXT};
                }}
            """)


class CyberInput(QLineEdit):
    def __init__(self, placeholder="", parent=None):
        super().__init__(parent)
        self.setPlaceholderText(placeholder)
        self.setFont(QFont("Consolas", 10))
        self.setStyleSheet(f"""
            QLineEdit {{
                background-color: {CP_PANEL};
                color: {CP_YELLOW};
                border: 1px solid {CP_DIM};
                padding: 8px;
                font-family: 'Consolas';
            }}
            QLineEdit:focus {{
                border: 1px solid {CP_CYAN};
            }}
            QLineEdit:disabled {{
                color: {CP_SUBTEXT};
                background-color: #0b0b0b;
            }}
        """)


class ModelTestWorker(QThread):
    model_result = pyqtSignal(str, bool, str)
    completed = pyqtSignal(list, str)

    def __init__(self, api_key, parent=None):
        super().__init__(parent)
        self.api_key = api_key

    def run(self):
        try:
            client = GeminiClient(self.api_key)
            models = client.list_generation_models()
            if not models:
                self.completed.emit([], "No models with text generation are available for this key.")
                return
            working = []
            for model in models:
                name = model.get("name", "")
                if not name:
                    continue
                try:
                    client.test_model(name)
                    model_id = name.removeprefix("models/")
                    working.append(model_id)
                    self.model_result.emit(model_id, True, "Responded successfully")
                except Exception as exc:
                    self.model_result.emit(name.removeprefix("models/"), False, str(exc))
            self.completed.emit(working, "Model check finished.")
        except Exception as exc:
            self.completed.emit([], str(exc))


class GeminiAnalysisWorker(QThread):
    completed = pyqtSignal(object, str)

    def __init__(self, api_key, model, item, parent=None):
        super().__init__(parent)
        self.api_key = api_key
        self.model = model
        self.item = item

    def run(self):
        try:
            result = GeminiClient(self.api_key).analyze_startup_item(self.model, self.item)
            self.completed.emit(result, "")
        except Exception as exc:
            self.completed.emit(None, str(exc))


class TaskScanWorker(QThread):
    """Fetch logon/boot scheduled tasks off the UI thread."""
    completed = pyqtSignal(list, str)

    def run(self):
        ps_cmd = (
            "Get-ScheduledTask | "
            "Where-Object { "
            "$_.State -ne 'Disabled' -and "
            "$_.TaskPath -notlike '\\Microsoft\\*' -and "
            "$_.TaskName -notin @('StartupManager_User', 'StartupManager_Admin') -and "
            "($_.Triggers | Where-Object { $_.CimClass.CimClassName -in @('MSFT_TaskLogonTrigger','MSFT_TaskBootTrigger') }) "
            "} | "
            "ForEach-Object { "
            "$act = $_.Actions | Select-Object -First 1; "
            "[PSCustomObject]@{ "
            "Name = $_.TaskName; "
            "TaskPath = $_.TaskPath; "
            "Action = $act.Execute; "
            "Arguments = $act.Arguments; "
            "WorkingDirectory = $act.WorkingDirectory "
            "} } | ConvertTo-Json -Compress"
        )
        try:
            res = subprocess.run(
                ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_cmd],
                capture_output=True,
                text=True,
                creationflags=subprocess.CREATE_NO_WINDOW,
                timeout=30,
            )
            if res.returncode != 0:
                self.completed.emit([], (res.stderr or "Task scan failed.").strip())
                return
            stdout = (res.stdout or "").strip()
            if not stdout:
                self.completed.emit([], "")
                return
            tasks_data = json.loads(stdout)
            if isinstance(tasks_data, dict):
                tasks_data = [tasks_data]
            entries = []
            for t in tasks_data:
                name = str(t.get("Name") or "").strip()
                action = str(t.get("Action") or "").strip()
                if not name or not action:
                    continue
                args = str(t.get("Arguments") or "")
                working_dir = str(t.get("WorkingDirectory") or "").strip()
                is_app = action.lower().endswith(".exe") and not is_interpreter_path(action)
                entries.append({
                    "name": name,
                    "paths": [action],
                    "Command": args,
                    "working_dir": working_dir,
                    "type": "App" if is_app else "Command",
                    "added_at": time.time(),
                    "origin": "TaskScheduler",
                    "task_path": str(t.get("TaskPath") or "\\"),
                    "_source": "task",
                    "_approved_enabled": True,
                })
            self.completed.emit(entries, "")
        except Exception as exc:
            self.completed.emit([], str(exc))


class GeminiSettingsDialog(QDialog):
    def __init__(self, settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.worker = None
        self.setWindowTitle("GEMINI // API AND MODEL SETTINGS")
        self.resize(700, 560)
        self.setStyleSheet(DIALOG_STYLE)
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("GEMINI API KEY // STORED IN WINDOWS CREDENTIAL MANAGER"))
        self.key_input = CyberInput("Paste API key; leave blank to keep the saved key...")
        self.key_input.setEchoMode(QLineEdit.EchoMode.Password)
        layout.addWidget(self.key_input)
        self.key_status = QLabel("A key is saved." if load_gemini_api_key() else "No key saved yet.")
        layout.addWidget(self.key_status)

        model_row = QHBoxLayout()
        model_row.addWidget(QLabel("DEFAULT MODEL"))
        self.model_combo = QComboBox()
        self.model_combo.setStyleSheet(
            f"QComboBox {{ background: {CP_PANEL}; color: {CP_TEXT}; border: 1px solid {CP_DIM}; padding: 5px; font-family: 'Consolas'; }}"
        )
        saved_model = str(self.settings.value("gemini_model", ""))
        if saved_model:
            self.model_combo.addItem(saved_model)
        model_row.addWidget(self.model_combo, stretch=1)
        layout.addLayout(model_row)

        self.test_button = CyberButton("TEST AVAILABLE MODELS", color=CP_CYAN, is_outlined=True)
        self.test_button.clicked.connect(self.test_models)
        layout.addWidget(self.test_button)
        self.results_list = QListWidget()
        layout.addWidget(self.results_list, stretch=1)
        self.status_label = QLabel(
            "Model tests make a short request to each generation-capable model returned for your key."
        )
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        buttons = QHBoxLayout()
        self.delete_key_button = CyberButton("DELETE SAVED KEY", color=CP_RED, is_outlined=True)
        self.delete_key_button.clicked.connect(self.delete_key)
        self.save_button = CyberButton("SAVE SETTINGS", color=CP_YELLOW)
        self.save_button.clicked.connect(self.save_settings)
        self.close_button = CyberButton("CLOSE", color=CP_RED, is_outlined=True)
        self.close_button.clicked.connect(self.reject)
        buttons.addWidget(self.delete_key_button)
        buttons.addStretch()
        buttons.addWidget(self.save_button)
        buttons.addWidget(self.close_button)
        layout.addLayout(buttons)

    def test_models(self):
        api_key = self.key_input.text().strip() or load_gemini_api_key()
        if not api_key:
            QMessageBox.warning(self, "API KEY REQUIRED", "Enter your Gemini API key first.")
            return
        if self.key_input.text().strip():
            try:
                save_gemini_api_key(api_key)
                self.key_input.clear()
                self.key_status.setText("API key saved securely in Windows Credential Manager.")
            except Exception as exc:
                QMessageBox.critical(self, "KEY SAVE FAILED", str(exc))
                return
        self.results_list.clear()
        self.model_combo.clear()
        self.status_label.setText(
            "Loading models and sending a short test prompt to each; Google API usage may be billed."
        )
        self.test_button.setEnabled(False)
        self.save_button.setEnabled(False)
        self.delete_key_button.setEnabled(False)
        self.close_button.setEnabled(False)
        self.worker = ModelTestWorker(api_key, self)
        self.worker.model_result.connect(self.show_model_result)
        self.worker.completed.connect(self.finish_model_test)
        self.worker.start()

    def show_model_result(self, model, success, detail):
        label = "WORKS" if success else "FAILED"
        self.results_list.addItem(f"[{label}] {model} - {detail}")

    def finish_model_test(self, working_models, message):
        previous = str(self.settings.value("gemini_model", ""))
        self.model_combo.clear()
        self.model_combo.addItems(working_models)
        if previous in working_models:
            self.model_combo.setCurrentText(previous)
        elif working_models:
            self.model_combo.setCurrentIndex(0)
        self.status_label.setText(f"{message} {len(working_models)} model(s) responded successfully.")
        self.test_button.setEnabled(True)
        self.save_button.setEnabled(True)
        self.delete_key_button.setEnabled(True)
        self.close_button.setEnabled(True)

    def save_settings(self):
        if self.key_input.text().strip():
            try:
                save_gemini_api_key(self.key_input.text())
                self.key_input.clear()
                self.key_status.setText("API key saved securely in Windows Credential Manager.")
            except Exception as exc:
                QMessageBox.critical(self, "KEY SAVE FAILED", str(exc))
                return
        model = self.model_combo.currentText().strip()
        if model:
            self.settings.setValue("gemini_model", model.removeprefix("models/"))
        self.accept()

    def delete_key(self):
        try:
            delete_gemini_api_key()
            self.key_input.clear()
            self.key_status.setText("Saved API key deleted.")
        except Exception as exc:
            QMessageBox.critical(self, "KEY DELETE FAILED", str(exc))

    def reject(self):
        if self.worker and self.worker.isRunning():
            self.status_label.setText("Wait for the model check to finish before closing.")
            return
        super().reject()

    def closeEvent(self, event):
        if self.worker and self.worker.isRunning():
            event.ignore()
            self.status_label.setText("Wait for the model check to finish before closing.")
            return
        super().closeEvent(event)


class GeminiReviewDialog(QDialog):
    def __init__(self, current, result, parent=None):
        super().__init__(parent)
        self.suggested = result["suggested"]
        self.setWindowTitle("GEMINI // REVIEW COMMAND FIXES")
        self.resize(860, 620)
        self.setStyleSheet(DIALOG_STYLE)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("ISSUES FOUND"))
        issues = QPlainTextEdit("\n".join(result.get("issues", [])) or "No clear issues found.")
        issues.setReadOnly(True)
        issues.setMaximumHeight(100)
        layout.addWidget(issues)
        explanation = QPlainTextEdit(result.get("explanation", ""))
        explanation.setReadOnly(True)
        explanation.setMaximumHeight(80)
        layout.addWidget(explanation)

        keys = ["name", "type", "exec_type", "path", "arguments", "working_dir", "ps1_command"]
        self.table = QTableWidget(len(keys), 3)
        self.table.setHorizontalHeaderLabels(["FIELD", "CURRENT", "SUGGESTED"])
        self.table.verticalHeader().hide()
        self.table.setWordWrap(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        for row, key in enumerate(keys):
            self.table.setItem(row, 0, QTableWidgetItem(key.upper()))
            self.table.setItem(row, 1, QTableWidgetItem(str(current.get(key, ""))))
            self.table.setItem(row, 2, QTableWidgetItem(str(self.suggested.get(key, ""))))
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.resizeRowsToContents()
        layout.addWidget(self.table, stretch=1)
        layout.addWidget(QLabel("Nothing changes until you choose APPLY SUGGESTED FIXES."))
        buttons = QHBoxLayout()
        apply_button = CyberButton("APPLY SUGGESTED FIXES", color=CP_GREEN)
        apply_button.clicked.connect(self.accept)
        cancel_button = CyberButton("KEEP CURRENT COMMAND", color=CP_RED, is_outlined=True)
        cancel_button.clicked.connect(self.reject)
        buttons.addStretch()
        buttons.addWidget(apply_button)
        buttons.addWidget(cancel_button)
        layout.addLayout(buttons)


class LogViewerDialog(QDialog):
    def __init__(self, log_path: str, parent=None):
        super().__init__(parent)
        self.log_path = log_path
        self.setWindowTitle("SYSTEM // STARTUP LOG")
        self.resize(820, 520)
        self.setStyleSheet(DIALOG_STYLE)
        layout = QVBoxLayout(self)
        path_lbl = QLabel(log_path)
        path_lbl.setStyleSheet(f"color: {CP_SUBTEXT}; font-family: 'Consolas'; font-size: 9px;")
        layout.addWidget(path_lbl)
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        layout.addWidget(self.text, stretch=1)
        btns = QHBoxLayout()
        refresh_btn = CyberButton("REFRESH", color=CP_CYAN, is_outlined=True)
        refresh_btn.clicked.connect(self.load_log)
        clear_btn = CyberButton("CLEAR LOG", color=CP_RED, is_outlined=True)
        clear_btn.clicked.connect(self.clear_log)
        close_btn = CyberButton("CLOSE", color=CP_YELLOW, is_outlined=True)
        close_btn.clicked.connect(self.accept)
        btns.addWidget(refresh_btn)
        btns.addWidget(clear_btn)
        btns.addStretch()
        btns.addWidget(close_btn)
        layout.addLayout(btns)
        self.load_log()

    def load_log(self):
        if os.path.isfile(self.log_path):
            try:
                with open(self.log_path, "r", encoding="utf-8", errors="replace") as f:
                    content = f.read()
                self.text.setPlainText(content or "(startup.log is empty)")
                sb = self.text.verticalScrollBar()
                sb.setValue(sb.maximum())
            except OSError as exc:
                self.text.setPlainText(f"Failed to read log: {exc}")
        else:
            self.text.setPlainText(f"No log file yet at:\n{self.log_path}")

    def clear_log(self):
        if os.path.isfile(self.log_path):
            try:
                with open(self.log_path, "w", encoding="utf-8"):
                    pass
                self.load_log()
            except OSError as exc:
                QMessageBox.warning(self, "CLEAR FAILED", str(exc))


class BootstrapTasksDialog(QDialog):
    def __init__(self, main_window: MainWindow):
        super().__init__(main_window)
        self.main_window = main_window
        self.setWindowTitle("SYSTEM // BOOTSTRAP LOGON TASKS")
        self.resize(760, 440)
        self.setStyleSheet(DIALOG_STYLE)
        self.setup_ui()
        self.refresh_status()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        intro = QLabel(
            "Startup Manager generates two PowerShell scripts:\n"
            "• Standard script (non-admin) for normal apps & servers\n"
            "• Admin script (RunLevel Highest, no UAC prompt) ONLY for items marked RUN AS ADMIN\n"
            "Register the logon task(s) below to run them headlessly at Windows sign-in."
        )
        intro.setWordWrap(True)
        intro.setStyleSheet(f"color: {CP_TEXT}; font-family: 'Consolas'; font-size: 10px;")
        layout.addWidget(intro)

        self.user_box = self._make_task_card(
            f"USER TASK // {USER_TASK_NAME} (Standard)",
            self.main_window.ps1_file_path,
            elevated=False,
        )
        self.admin_box = self._make_task_card(
            f"ADMIN TASK // {ADMIN_TASK_NAME} (Elevated)",
            get_admin_ps1_path(self.main_window.ps1_file_path),
            elevated=True,
        )
        layout.addWidget(self.user_box["frame"])
        layout.addWidget(self.admin_box["frame"])

        layout.addStretch()
        bottom = QHBoxLayout()
        regen_btn = CyberButton("REGENERATE PS1 FILES", color=CP_GREEN, is_outlined=True)
        regen_btn.clicked.connect(self.regenerate_scripts)
        log_btn = CyberButton("VIEW STARTUP.LOG", color=CP_CYAN, is_outlined=True)
        log_btn.clicked.connect(self.main_window.open_log_viewer)
        open_dir_btn = CyberButton("OPEN SCRIPT FOLDER", color=CP_YELLOW, is_outlined=True)
        open_dir_btn.clicked.connect(self.open_script_folder)
        close_btn = CyberButton("CLOSE", color=CP_RED, is_outlined=True)
        close_btn.clicked.connect(self.accept)
        bottom.addWidget(regen_btn)
        bottom.addWidget(log_btn)
        bottom.addWidget(open_dir_btn)
        bottom.addStretch()
        bottom.addWidget(close_btn)
        layout.addLayout(bottom)

    def _make_task_card(self, title: str, script_path: str, *, elevated: bool) -> dict:
        frame = QFrame()
        frame.setStyleSheet(
            f"QFrame {{ background: {CP_PANEL}; border: 1px solid {CP_RED if elevated else CP_CYAN}; padding: 10px; }}"
        )
        vbox = QVBoxLayout(frame)
        header = QHBoxLayout()
        title_lbl = QLabel(title)
        title_lbl.setFont(QFont("Consolas", 10, QFont.Weight.Bold))
        title_lbl.setStyleSheet(f"color: {CP_RED if elevated else CP_CYAN}; border: none;")
        status_lbl = QLabel("CHECKING...")
        status_lbl.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
        status_lbl.setStyleSheet(f"color: {CP_SUBTEXT}; border: none;")
        header.addWidget(title_lbl)
        header.addStretch()
        header.addWidget(status_lbl)
        vbox.addLayout(header)

        path_lbl = QLabel(script_path)
        path_lbl.setStyleSheet(f"color: {CP_SUBTEXT}; font-size: 9px; border: none;")
        vbox.addWidget(path_lbl)

        btns = QHBoxLayout()
        reg_text = "REGISTER / UPDATE (UAC)" if elevated else "REGISTER / UPDATE"
        reg_btn = CyberButton(reg_text, color=CP_RED if elevated else CP_CYAN)
        reg_btn.clicked.connect(lambda: self.do_register(elevated))
        run_btn = CyberButton("RUN NOW", color=CP_YELLOW, is_outlined=True)
        run_btn.clicked.connect(lambda: self.do_run_now(script_path, elevated))
        rem_btn = CyberButton("REMOVE TASK", color=CP_RED, is_outlined=True)
        rem_btn.clicked.connect(lambda: self.do_remove(elevated))
        btns.addWidget(reg_btn)
        btns.addWidget(run_btn)
        btns.addWidget(rem_btn)
        btns.addStretch()
        vbox.addLayout(btns)
        return {"frame": frame, "status": status_lbl, "path": path_lbl}

    def refresh_status(self):
        for box, task_name in (
            (self.user_box, USER_TASK_NAME),
            (self.admin_box, ADMIN_TASK_NAME),
        ):
            state = query_scheduled_task_state(task_name)
            color = CP_GREEN if state in ("READY", "RUNNING") else (CP_ORANGE if state == "DISABLED" else CP_RED)
            box["status"].setText(f"[{state}]")
            box["status"].setStyleSheet(f"color: {color}; border: none;")
        self.main_window.update_bootstrap_button_status()

    def regenerate_scripts(self):
        ok = self.main_window.generate_ps1()
        if ok:
            QMessageBox.information(self, "SCRIPTS GENERATED", "Updated myStartup.ps1 and myStartup_admin.ps1.")

    def do_register(self, elevated: bool):
        if not self.main_window.generate_ps1():
            return
        task_name = ADMIN_TASK_NAME if elevated else USER_TASK_NAME
        script_path = get_admin_ps1_path(self.main_window.ps1_file_path) if elevated else self.main_window.ps1_file_path
        ok, msg = register_bootstrap_task(task_name, script_path, elevated=elevated)
        if ok:
            QMessageBox.information(self, "TASK REGISTERED", msg)
        else:
            QMessageBox.warning(self, "TASK REGISTRATION FAILED", msg)
        self.refresh_status()

    def do_remove(self, elevated: bool):
        task_name = ADMIN_TASK_NAME if elevated else USER_TASK_NAME
        if QMessageBox.question(self, "CONFIRM", f"Remove scheduled task '{task_name}'?") != QMessageBox.StandardButton.Yes:
            return
        ok, msg = remove_bootstrap_task(task_name, elevated=elevated)
        if ok:
            QMessageBox.information(self, "TASK REMOVED", msg)
        else:
            QMessageBox.warning(self, "REMOVE FAILED", msg)
        self.refresh_status()

    def do_run_now(self, script_path: str, elevated: bool):
        if not os.path.isfile(script_path):
            self.main_window.generate_ps1()
        try:
            args = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", script_path]
            if elevated and not is_process_admin():
                ps_args = f'-NoProfile -ExecutionPolicy Bypass -File "{script_path}"'
                launch = f"Start-Process -FilePath 'powershell.exe' -Verb RunAs -ArgumentList {ps_quote(ps_args)}"
                subprocess.Popen(
                    ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-EncodedCommand", encode_ps_command(launch)],
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
            else:
                subprocess.Popen(args, creationflags=subprocess.CREATE_NO_WINDOW)
            self.main_window.update_status(f"RUNNING {os.path.basename(script_path)}")
        except Exception as exc:
            QMessageBox.warning(self, "RUN FAILED", str(exc))

    def open_script_folder(self):
        folder = os.path.dirname(os.path.abspath(self.main_window.ps1_file_path))
        if os.path.isdir(folder):
            os.startfile(folder)


class StartupItemWidget(QFrame):
    toggled = pyqtSignal(dict, bool)
    launched = pyqtSignal(dict)
    edited = pyqtSignal(dict)
    deleted = pyqtSignal(dict)
    disable_external_requested = pyqtSignal(dict)
    open_location_requested = pyqtSignal(dict)

    def __init__(self, item: dict, is_active: bool = False, external_sources=None, missing_reason: str = "", parent=None):
        super().__init__(parent)
        self.item = item
        self.is_active = is_active
        self.external_sources = external_sources or []
        self.missing_reason = missing_reason
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self.show_context_menu)
        self.setup_ui()
        self.update_style()

    def _badge(self, text: str, color: str, tooltip: str = "") -> QLabel:
        lbl = QLabel(text)
        lbl.setFont(QFont("Consolas", 7, QFont.Weight.Bold))
        lbl.setStyleSheet(
            f"color: {color}; border: 1px solid {color}; padding: 1px 4px; background: transparent;"
        )
        if tooltip:
            lbl.setToolTip(tooltip)
        return lbl

    def setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(12)

        self.status_btn = QPushButton("ON" if self.is_active else "OFF")
        self.status_btn.setFixedSize(45, 25)
        self.status_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.status_btn.setFont(QFont("Consolas", 8, QFont.Weight.Bold))
        self.status_btn.clicked.connect(self.on_toggle)
        layout.addWidget(self.status_btn)

        info_layout = QVBoxLayout()
        info_layout.setSpacing(4)

        title_row = QHBoxLayout()
        title_row.setSpacing(6)
        name_label = QLabel(self.item["name"])
        name_label.setFont(QFont("Consolas", 10, QFont.Weight.Bold))
        name_label.setStyleSheet(f"color: {CP_TEXT}; text-transform: uppercase;")
        title_row.addWidget(name_label)

        if self.item.get("run_as_admin"):
            title_row.addWidget(self._badge("ADMIN", CP_RED, "Runs via myStartup_admin.ps1 (elevated task)"))
        if self.item.get("custom_ps1_enabled"):
            title_row.addWidget(self._badge("CUSTOM", CP_CYAN, "Uses custom raw ps1_command override"))
        delay = int(self.item.get("delay_seconds", 0) or 0)
        if delay > 0:
            title_row.addWidget(self._badge(f"+{delay}s", CP_ORANGE, f"Delays startup by {delay}s"))
        if self.missing_reason:
            title_row.addWidget(self._badge("MISSING", CP_RED, self.missing_reason))

        for src in self.external_sources:
            label = src["label"]
            color = CP_ORANGE if (self.is_active and "BLOCKED" not in label) else CP_SUBTEXT
            title_row.addWidget(self._badge(label, color, src.get("tooltip", "")))

        title_row.addStretch()
        info_layout.addLayout(title_row)

        raw_path = get_item_path(self.item)
        cmd = self.item.get("Command", "")
        full_detail = f"{raw_path} {cmd}".strip()
        path_label = QLabel(full_detail)
        path_label.setFont(QFont("Consolas", 8))
        path_label.setStyleSheet(f"color: {CP_SUBTEXT};")
        path_label.setToolTip(full_detail)
        info_layout.addWidget(path_label)
        layout.addLayout(info_layout, stretch=1)

        ts = self.item.get("added_at", time.time())
        date_str = time.strftime("%Y-%m-%d", time.localtime(ts))
        time_label = QLabel(f"LOGGED: {date_str}")
        time_label.setFont(QFont("Consolas", 7))
        time_label.setStyleSheet(f"color: {CP_DIM};")
        time_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom)
        layout.addWidget(time_label)

    def show_context_menu(self, pos):
        menu = QMenu(self)
        menu.setFont(QFont("Consolas", 9))
        menu.setStyleSheet(f"""
            QMenu {{ background-color: {CP_BG}; color: {CP_TEXT}; border: 1px solid {CP_CYAN}; }}
            QMenu::item {{ padding: 6px 22px; background-color: transparent; }}
            QMenu::item:selected {{ background-color: {CP_CYAN}; color: {CP_BG}; }}
        """)

        launch_action = QAction("EXECUTE PROTOCOL", self)
        launch_action.triggered.connect(lambda: self.launched.emit(self.item))
        menu.addAction(launch_action)

        launch_admin_action = QAction("EXECUTE AS ADMIN", self)
        launch_admin_action.triggered.connect(lambda: self.launched.emit({**self.item, "_run_as_admin": True}))
        menu.addAction(launch_admin_action)

        edit_action = QAction("EDIT CONFIG", self)
        edit_action.triggered.connect(lambda: self.edited.emit(self.item))
        menu.addAction(edit_action)

        open_loc_action = QAction("OPEN LOCATION", self)
        open_loc_action.triggered.connect(lambda: self.open_location_requested.emit(self.item))
        menu.addAction(open_loc_action)

        if any(src.get("removable") for src in self.external_sources):
            disable_ext_action = QAction("DISABLE EXTERNAL SOURCE(S)", self)
            disable_ext_action.triggered.connect(lambda: self.disable_external_requested.emit(self.item))
            menu.addAction(disable_ext_action)

        menu.addSeparator()

        delete_action = QAction("PURGE ENTRY", self)
        delete_action.triggered.connect(lambda: self.deleted.emit(self.item))
        menu.addAction(delete_action)

        menu.exec(self.mapToGlobal(pos))

    def update_style(self):
        color = CP_RED if (self.is_active and self.item.get("run_as_admin")) else (CP_YELLOW if self.is_active else CP_DIM)
        self.setStyleSheet(f"""
            StartupItemWidget {{
                background-color: #0f0f15;
                border-left: 3px solid {color};
                border-bottom: 1px solid {CP_PANEL};
            }}
            StartupItemWidget:hover {{ background-color: #1a1a25; }}
        """)

        self.status_btn.setText("ON" if self.is_active else "OFF")
        btn_bg = color if self.is_active else "transparent"
        btn_fg = CP_BG if self.is_active else CP_SUBTEXT
        border = color if self.is_active else CP_DIM
        self.status_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {btn_bg};
                color: {btn_fg};
                border: 1px solid {border};
                border-radius: 0px;
            }}
            QPushButton:hover {{
                border: 1px solid {CP_CYAN};
                color: {CP_CYAN if not self.is_active else CP_BG};
            }}
        """)

    def set_active(self, active: bool):
        self.is_active = active
        self.update_style()

    def on_toggle(self):
        self.toggled.emit(self.item, self.is_active)


class ItemDialog(QDialog):
    def __init__(self, parent=None, item=None, existing_names=None):
        super().__init__(parent)
        self.item = item
        self.existing_names = {n.lower() for n in (existing_names or ())}
        if item:
            self.existing_names.discard(item["name"].lower())
        self.result_data = None
        self.analysis_worker = None
        self.setWindowTitle("SYSTEM // EDIT" if item else "SYSTEM // NEW")
        self.resize(650, 740)
        self.setMinimumSize(560, 620)
        self.setStyleSheet(f"""
            QDialog {{ background-color: {CP_BG}; border: 1px solid {CP_DIM}; }}
            QLabel {{ color: {CP_CYAN}; font-family: 'Consolas'; font-weight: bold; font-size: 11px; }}
            QComboBox, QSpinBox {{
                background-color: {CP_PANEL};
                color: {CP_YELLOW};
                border: 1px solid {CP_DIM};
                padding: 5px;
                font-family: 'Consolas';
            }}
            QComboBox::drop-down {{ border: none; }}
        """)
        self.setup_ui()
        if item:
            self.load_data()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(8)

        layout.addWidget(QLabel("IDENTITY // NAME"))
        self.name_input = CyberInput("Enter identifier...")
        layout.addWidget(self.name_input)

        top_row = QHBoxLayout()
        type_col = QVBoxLayout()
        type_col.addWidget(QLabel("CLASS // TYPE"))
        self.type_combo = QComboBox()
        self.type_combo.addItems(["App", "Command"])
        type_col.addWidget(self.type_combo)
        top_row.addLayout(type_col, stretch=1)

        delay_col = QVBoxLayout()
        delay_col.addWidget(QLabel("STARTUP DELAY (SEC)"))
        self.delay_spin = QSpinBox()
        self.delay_spin.setRange(0, 600)
        self.delay_spin.setSuffix(" s")
        delay_col.addWidget(self.delay_spin)
        top_row.addLayout(delay_col)
        layout.addLayout(top_row)

        layout.addWidget(QLabel("EXECUTION TAG (LEGACY / METADATA)"))
        protocol_layout = QHBoxLayout()
        self.protocol_group = QButtonGroup(self)
        radio_style = f"""
            QRadioButton {{ color: {CP_TEXT}; font-family: 'Consolas'; font-size: 11px; }}
            QRadioButton::indicator {{ width: 12px; height: 12px; border: 1px solid {CP_DIM}; border-radius: 6px; }}
            QRadioButton::indicator:checked {{ background-color: {CP_CYAN}; border: 1px solid {CP_CYAN}; }}
        """
        self.radio_other = QRadioButton("other")
        self.radio_ahk = QRadioButton("ahk_v2")
        self.radio_pythonw = QRadioButton("pythonw")
        self.radio_cmd = QRadioButton("cmd")
        for rb in (self.radio_other, self.radio_ahk, self.radio_pythonw, self.radio_cmd):
            rb.setStyleSheet(radio_style)
            self.protocol_group.addButton(rb)
            protocol_layout.addWidget(rb)
        self.radio_other.setChecked(True)
        protocol_layout.addStretch()
        layout.addLayout(protocol_layout)

        layout.addWidget(QLabel("SOURCE // PATH"))
        path_layout = QHBoxLayout()
        self.path_input = CyberInput("Enter executable or script path...")
        browse_btn = CyberButton("SCAN", color=CP_CYAN, is_outlined=True)
        browse_btn.clicked.connect(self.browse_file)
        path_layout.addWidget(self.path_input)
        path_layout.addWidget(browse_btn)
        layout.addLayout(path_layout)

        layout.addWidget(QLabel("PARAMETERS // ARGS"))
        self.args_input = CyberInput("Optional arguments or script path...")
        layout.addWidget(self.args_input)

        layout.addWidget(QLabel("WORKING DIRECTORY (OPTIONAL - AUTO-INFERRED IF BLANK)"))
        cwd_layout = QHBoxLayout()
        self.workdir_input = CyberInput("Leave blank to infer from script/executable path...")
        cwd_btn = CyberButton("DIR", color=CP_CYAN, is_outlined=True)
        cwd_btn.clicked.connect(self.browse_workdir)
        cwd_layout.addWidget(self.workdir_input)
        cwd_layout.addWidget(cwd_btn)
        layout.addLayout(cwd_layout)

        command_heading = QHBoxLayout()
        self.custom_ps1_check = QCheckBox("USE CUSTOM PS1 OVERRIDE")
        self.custom_ps1_check.setStyleSheet(f"""
            QCheckBox {{ color: {CP_YELLOW}; font-family: 'Consolas'; font-weight: bold; font-size: 10px; }}
            QCheckBox::indicator {{ width: 14px; height: 14px; border: 1px solid {CP_DIM}; background: {CP_BG}; }}
            QCheckBox::indicator:checked {{ background: {CP_YELLOW}; border: 1px solid {CP_YELLOW}; }}
        """)
        self.custom_ps1_check.toggled.connect(self.toggle_custom_ps1_input)
        command_heading.addWidget(self.custom_ps1_check)
        command_heading.addStretch()
        self.gemini_analyze_button = CyberButton("GEMINI // ANALYZE", color=CP_CYAN, is_outlined=True)
        self.gemini_analyze_button.clicked.connect(self.analyze_with_gemini)
        command_heading.addWidget(self.gemini_analyze_button)
        layout.addLayout(command_heading)

        self.ps1_input = CyberInput("Custom PowerShell command (used only when override is checked)...")
        self.ps1_input.setEnabled(False)
        layout.addWidget(self.ps1_input)

        self.gemini_status = QLabel("By default, PowerShell commands are generated safely from PATH / ARGS / WORKING DIR.")
        self.gemini_status.setStyleSheet(f"color: {CP_SUBTEXT}; font-family: 'Consolas'; font-size: 9px;")
        self.gemini_status.setWordWrap(True)
        layout.addWidget(self.gemini_status)

        checks_layout = QHBoxLayout()
        self.admin_check = QCheckBox("RUN AS ADMIN (myStartup_admin.ps1)")
        self.admin_check.setStyleSheet(f"""
            QCheckBox {{ color: {CP_RED}; font-family: 'Consolas'; font-weight: bold; font-size: 10px; }}
            QCheckBox::indicator {{ width: 14px; height: 14px; border: 1px solid {CP_DIM}; background: {CP_BG}; }}
            QCheckBox::indicator:checked {{ background: {CP_RED}; border: 1px solid {CP_RED}; }}
        """)
        self.hide_check = QCheckBox("HIDE TERMINAL")
        self.hide_check.setStyleSheet(f"""
            QCheckBox {{ color: {CP_CYAN}; font-family: 'Consolas'; font-weight: bold; font-size: 10px; }}
            QCheckBox::indicator {{ width: 14px; height: 14px; border: 1px solid {CP_DIM}; background: {CP_BG}; }}
            QCheckBox::indicator:checked {{ background: {CP_CYAN}; border: 1px solid {CP_CYAN}; }}
        """)
        checks_layout.addWidget(self.admin_check)
        checks_layout.addWidget(self.hide_check)
        checks_layout.addStretch()
        layout.addLayout(checks_layout)

        layout.addStretch()

        btn_layout = QHBoxLayout()
        self.save_button = CyberButton("SAVE", color=CP_YELLOW)
        self.save_button.clicked.connect(self.save_item)
        self.cancel_button = CyberButton("ABORT", color=CP_RED, is_outlined=True)
        self.cancel_button.clicked.connect(self.reject)
        btn_layout.addWidget(self.save_button)
        btn_layout.addWidget(self.cancel_button)
        layout.addLayout(btn_layout)

    def toggle_custom_ps1_input(self, checked: bool):
        self.ps1_input.setEnabled(checked)

    def browse_file(self):
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Select Executable or Script",
            "",
            "Executables & Scripts (*.exe *.py *.pyw *.ahk *.ps1 *.bat *.cmd);;All Files (*.*)",
        )
        if filename:
            self.path_input.setText(os.path.normpath(filename))

    def browse_workdir(self):
        folder = QFileDialog.getExistingDirectory(self, "Select Working Directory", self.workdir_input.text())
        if folder:
            self.workdir_input.setText(os.path.normpath(folder))

    def _selected_exec_type(self) -> str:
        if self.radio_ahk.isChecked():
            return "ahk_v2"
        if self.radio_pythonw.isChecked():
            return "pythonw"
        if self.radio_cmd.isChecked():
            return "cmd"
        return "other"

    def _apply_exec_type(self, exec_type: str):
        mapping = {
            "ahk_v2": self.radio_ahk,
            "pythonw": self.radio_pythonw,
            "cmd": self.radio_cmd,
        }
        mapping.get(exec_type, self.radio_other).setChecked(True)

    def analyze_with_gemini(self):
        api_key = load_gemini_api_key()
        settings = self.parent().settings if hasattr(self.parent(), "settings") else QSettings("nahid6970", "StartupManager")
        model = str(settings.value("gemini_model", "")).strip()
        if not api_key or not model:
            QMessageBox.information(
                self,
                "GEMINI SETUP REQUIRED",
                "Add your Gemini API key and test/select a working model in GEMINI settings first.",
            )
            GeminiSettingsDialog(settings, self).exec()
            return

        item = {
            "name": self.name_input.text().strip(),
            "type": self.type_combo.currentText(),
            "ExecutableType": self._selected_exec_type(),
            "paths": [self.path_input.text().strip()],
            "Command": self.args_input.text(),
            "working_dir": self.workdir_input.text().strip(),
            "hide_terminal": self.hide_check.isChecked(),
            "run_as_admin": self.admin_check.isChecked(),
            "ps1_command": self.ps1_input.text(),
        }
        self.gemini_analyze_button.setEnabled(False)
        self.save_button.setEnabled(False)
        self.cancel_button.setEnabled(False)
        self.gemini_status.setText(f"Analyzing with {model}...")
        self.analysis_worker = GeminiAnalysisWorker(api_key, model, item, self)
        self.analysis_worker.completed.connect(lambda result, error: self.finish_gemini_analysis(item, result, error))
        self.analysis_worker.start()

    def finish_gemini_analysis(self, current, result, error):
        self.gemini_analyze_button.setEnabled(True)
        self.save_button.setEnabled(True)
        self.cancel_button.setEnabled(True)
        if error:
            self.gemini_status.setText("Gemini analysis failed.")
            QMessageBox.warning(self, "GEMINI ANALYSIS FAILED", error)
            return
        review = GeminiReviewDialog(current, result, self)
        if review.exec() == QDialog.DialogCode.Accepted:
            suggested = review.suggested
            self.name_input.setText(suggested["name"])
            self.type_combo.setCurrentText(suggested["type"])
            self.path_input.setText(suggested["path"])
            self.args_input.setText(suggested["arguments"])
            if "working_dir" in suggested:
                self.workdir_input.setText(suggested["working_dir"])
            self.ps1_input.setText(suggested["ps1_command"])
            self._apply_exec_type(suggested["exec_type"])
            self.gemini_status.setText("Suggested fields applied. Review before saving.")
        else:
            self.gemini_status.setText("Current command kept unchanged.")

    def reject(self):
        if self.analysis_worker and self.analysis_worker.isRunning():
            return
        super().reject()

    def closeEvent(self, event):
        if self.analysis_worker and self.analysis_worker.isRunning():
            event.ignore()
            return
        super().closeEvent(event)

    def load_data(self):
        self.name_input.setText(self.item.get("name", ""))
        self.type_combo.setCurrentText(self.item.get("type", "Command"))
        self.path_input.setText(get_item_path(self.item))
        self.args_input.setText(self.item.get("Command", ""))
        self.workdir_input.setText(self.item.get("working_dir", ""))
        self.delay_spin.setValue(int(self.item.get("delay_seconds", 0) or 0))
        self.ps1_input.setText(self.item.get("ps1_command", ""))
        custom_enabled = bool(self.item.get("custom_ps1_enabled", False))
        self.custom_ps1_check.setChecked(custom_enabled)
        self.ps1_input.setEnabled(custom_enabled)
        self._apply_exec_type(self.item.get("ExecutableType", "other"))
        self.admin_check.setChecked(bool(self.item.get("run_as_admin", False)))
        self.hide_check.setChecked(get_item_hide_terminal(self.item))

    def save_item(self):
        name = self.name_input.text().strip()
        if not name:
            QMessageBox.warning(self, "VALIDATION ERROR", "Name cannot be empty.")
            self.name_input.setFocus()
            return
        if name.lower() in self.existing_names:
            QMessageBox.warning(self, "DUPLICATE NAME", f"An entry named '{name}' already exists.")
            self.name_input.setFocus()
            return
        path = self.path_input.text().strip()
        if not path and not (self.custom_ps1_check.isChecked() and self.ps1_input.text().strip()):
            QMessageBox.warning(self, "VALIDATION ERROR", "Enter a path or enable a custom PS1 override command.")
            self.path_input.setFocus()
            return

        # Preserve all existing metadata (id, added_at, registry_hive, origin, etc.)
        merged = dict(self.item) if self.item else {}
        merged.update({
            "id": merged.get("id") or uuid.uuid4().hex,
            "name": name,
            "type": self.type_combo.currentText(),
            "paths": [path],
            "Command": self.args_input.text(),
            "working_dir": self.workdir_input.text().strip(),
            "delay_seconds": int(self.delay_spin.value()),
            "custom_ps1_enabled": self.custom_ps1_check.isChecked(),
            "ps1_command": self.ps1_input.text().strip(),
            "ExecutableType": self._selected_exec_type(),
            "run_as_admin": self.admin_check.isChecked(),
            "hide_terminal": self.hide_check.isChecked(),
            "script_enabled": bool(merged.get("script_enabled", False)),
            "added_at": merged.get("added_at", time.time()),
        })
        # Remove obsolete show_terminal key after migrating to hide_terminal
        merged.pop("show_terminal", None)
        self.result_data = merged
        self.accept()


class ScanResultsDialog(QDialog):
    def __init__(
        self,
        items,
        parent=None,
        title="SYSTEM // SCAN_RESULTS",
        confirm_text="IMPORT SELECTED",
        source_kind: str = "",
    ):
        super().__init__(parent)
        self.found_items = items
        self.selected_items = []
        self.disable_originals = False
        self.source_kind = source_kind
        self.setWindowTitle(title)
        self.resize(700, 540)
        self.setStyleSheet(f"""
            QDialog {{ background-color: {CP_BG}; border: 1px solid {CP_DIM}; }}
            QLabel {{ color: {CP_TEXT}; font-family: 'Consolas'; }}
            QCheckBox {{ color: {CP_TEXT}; font-family: 'Consolas'; font-size: 10px; spacing: 10px; padding: 8px; border: 1px solid {CP_PANEL}; background: {CP_PANEL}; }}
            QCheckBox::indicator {{ width: 14px; height: 14px; border: 1px solid {CP_DIM}; background: {CP_BG}; }}
            QCheckBox::indicator:checked {{ background: {CP_YELLOW}; border: 1px solid {CP_YELLOW}; }}
        """)
        self.setup_ui(confirm_text)

    def setup_ui(self, confirm_text: str):
        layout = QVBoxLayout(self)
        header = QLabel(f"DETECTED {len(self.found_items)} NEW ENTRIES")
        header.setFont(QFont("Consolas", 12, QFont.Weight.Bold))
        header.setStyleSheet(f"color: {CP_YELLOW};")
        layout.addWidget(header)

        select_row = QHBoxLayout()
        all_btn = CyberButton("SELECT ALL", color=CP_CYAN, is_outlined=True)
        all_btn.clicked.connect(lambda: self._set_all(True))
        none_btn = CyberButton("SELECT NONE", color=CP_SUBTEXT, is_outlined=True)
        none_btn.clicked.connect(lambda: self._set_all(False))
        select_row.addWidget(all_btn)
        select_row.addWidget(none_btn)
        select_row.addStretch()
        layout.addLayout(select_row)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet(
            f"QScrollArea {{ border: none; background: transparent; }} "
            f"QScrollBar:vertical {{ background: {CP_BG}; width: 8px; }} "
            f"QScrollBar::handle:vertical {{ background: {CP_DIM}; }}"
        )
        container = QWidget()
        vbox = QVBoxLayout(container)
        self.checkboxes = []
        for item in self.found_items:
            path_val = get_item_path(item)
            args = item.get("Command", "")
            approved = item.get("_approved_enabled", True)
            approved_note = "" if approved else " [DISABLED IN WINDOWS]"
            detail = f"{path_val} {args}".strip()
            cb = QCheckBox(f"{item['name']}{approved_note}\n[{detail}]")
            cb.setChecked(bool(approved))
            vbox.addWidget(cb)
            self.checkboxes.append((cb, item))
        vbox.addStretch()
        scroll.setWidget(container)
        layout.addWidget(scroll, stretch=1)

        if self.source_kind in ("registry", "folder", "task"):
            hint_map = {
                "registry": "Remove imported entries from Registry Run/RunOnce (prevents double-launch)",
                "folder": "Move imported startup folder shortcuts to backup folder (prevents double-launch)",
                "task": "Disable imported Scheduled Tasks (prevents double-launch)",
            }
            self.disable_orig_check = QCheckBox(hint_map[self.source_kind])
            self.disable_orig_check.setStyleSheet(
                f"QCheckBox {{ color: {CP_ORANGE}; font-family: 'Consolas'; font-size: 10px; background: transparent; border: none; padding: 4px; }}"
            )
            self.disable_orig_check.setChecked(False)
            layout.addWidget(self.disable_orig_check)
        else:
            self.disable_orig_check = None

        btn_layout = QHBoxLayout()
        add_btn = CyberButton(confirm_text, color=CP_CYAN)
        add_btn.clicked.connect(self.accept_selection)
        cancel_btn = CyberButton("DISCARD", color=CP_RED, is_outlined=True)
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(add_btn)
        btn_layout.addWidget(cancel_btn)
        layout.addLayout(btn_layout)

    def _set_all(self, checked: bool):
        for cb, _ in self.checkboxes:
            cb.setChecked(checked)

    def accept_selection(self):
        self.selected_items = [item for cb, item in self.checkboxes if cb.isChecked()]
        self.disable_originals = bool(self.disable_orig_check and self.disable_orig_check.isChecked())
        self.accept()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("STARTUP // MANAGER_V3.0 [POWERSHELL]")
        self.resize(1180, 820)
        self.setStyleSheet(f"QMainWindow {{ background-color: {CP_BG}; }}")
        self.items: list[dict] = []
        self.widgets_map: dict[str, StartupItemWidget] = {}
        self.external_sources_map: dict[str, list[dict]] = {}
        self._cached_tasks: list[dict] = []
        self._load_failed = False
        self._status_timer = QTimer(self)
        self._status_timer.setSingleShot(True)
        self._status_timer.timeout.connect(lambda: self.status_label.setText("SYSTEM READY"))
        self._task_worker = None

        self.settings = QSettings("nahid6970", "StartupManager")
        self.ps1_file_path = str(self.settings.value("ps1_file_path", DEFAULT_PS1))
        self.sort_by = str(self.settings.value("sort_by", "Name"))
        self.sort_order = str(self.settings.value("sort_order", "ASC"))

        self.load_items()
        self.setup_ui()
        self.refresh_external_sources_sync()
        self.populate_lists()
        self.update_bootstrap_button_status()
        self._kick_task_cache_refresh()

    def setup_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(18, 18, 18, 18)
        main_layout.setSpacing(14)

        header_layout = QHBoxLayout()
        self.title_lbl = QLabel("SYSTEM // STARTUP_CONTROL // POWERSHELL")
        self.title_lbl.setFont(QFont("Consolas", 15, QFont.Weight.Bold))
        self.title_lbl.setStyleSheet(f"color: {CP_YELLOW};")
        header_layout.addWidget(self.title_lbl)
        header_layout.addStretch()
        self.status_label = QLabel("SYSTEM READY")
        self.status_label.setFont(QFont("Consolas", 10))
        self.status_label.setStyleSheet(f"color: {CP_CYAN};")
        header_layout.addWidget(self.status_label)
        main_layout.addLayout(header_layout)

        toolbar_container = QWidget()
        toolbar_container.setStyleSheet(f"background-color: {CP_PANEL}; border: 1px solid {CP_DIM};")
        toolbar_main_layout = QVBoxLayout(toolbar_container)
        toolbar_main_layout.setContentsMargins(6, 6, 6, 6)
        toolbar_main_layout.setSpacing(6)

        row1_layout = QHBoxLayout()
        self.tasks_setup_btn = CyberButton(" BOOT TASKS", color=CP_GREEN, svg_data=SVGS["LAYERS"])
        self.tasks_setup_btn.clicked.connect(self.open_bootstrap_tasks)
        row1_layout.addWidget(self.tasks_setup_btn)

        self.add_btn = CyberButton(" NEW", color=CP_YELLOW, is_outlined=True, svg_data=SVGS["PLUS"])
        self.add_btn.clicked.connect(self.add_item)
        row1_layout.addWidget(self.add_btn)

        self.refresh_btn = CyberButton(" REFRESH", color=CP_CYAN, is_outlined=True, svg_data=SVGS["REFRESH"])
        self.refresh_btn.clicked.connect(self.refresh_items)
        row1_layout.addWidget(self.refresh_btn)

        self.gen_ps1_btn = CyberButton(" GEN PS1", color=CP_GREEN, is_outlined=True, svg_data=SVGS["TERMINAL"])
        self.gen_ps1_btn.clicked.connect(lambda: self.generate_ps1(notify=True))
        row1_layout.addWidget(self.gen_ps1_btn)

        self.ps1_btn = CyberButton(" PS1 PATH", color=CP_TEXT, is_outlined=True, svg_data=SVGS["FOLDER"])
        self.ps1_btn.clicked.connect(self.select_ps1_path)
        row1_layout.addWidget(self.ps1_btn)

        self.log_btn = CyberButton(" LOG", color=CP_ORANGE, is_outlined=True)
        self.log_btn.clicked.connect(self.open_log_viewer)
        row1_layout.addWidget(self.log_btn)

        self.gemini_btn = CyberButton(" GEMINI", color=CP_CYAN, is_outlined=True)
        self.gemini_btn.clicked.connect(self.open_gemini_settings)
        row1_layout.addWidget(self.gemini_btn)

        row1_layout.addStretch()
        self.sort_combo = QComboBox()
        self.sort_combo.addItems(["Name", "Date"])
        self.sort_combo.setCurrentText(self.sort_by)
        self.sort_combo.setFixedWidth(80)
        self.sort_combo.setStyleSheet(self.get_combo_style())
        self.sort_combo.currentTextChanged.connect(self.change_sort)
        row1_layout.addWidget(self.sort_combo)

        self.order_btn = CyberButton(self.sort_order, color=CP_CYAN, is_outlined=True)
        self.order_btn.setFixedWidth(70)
        self.order_btn.clicked.connect(self.toggle_sort_order)
        row1_layout.addWidget(self.order_btn)

        row2_layout = QHBoxLayout()
        import_lbl = QLabel("IMPORTERS:")
        import_lbl.setFont(QFont("Consolas", 8, QFont.Weight.Bold))
        import_lbl.setStyleSheet(f"color: {CP_SUBTEXT}; border: none; padding-right: 4px;")
        row2_layout.addWidget(import_lbl)

        self.scan_sys_btn = CyberButton(" IMPORT_DIR", color=CP_TEXT, is_outlined=True, svg_data=SVGS["MONITOR"])
        self.scan_sys_btn.clicked.connect(self.scan_folders)
        row2_layout.addWidget(self.scan_sys_btn)

        self.scan_reg_btn = CyberButton(" IMPORT_REG", color="#FF00FF", is_outlined=True, svg_data=SVGS["KEY"])
        self.scan_reg_btn.clicked.connect(self.scan_registry)
        row2_layout.addWidget(self.scan_reg_btn)

        self.scan_tasks_btn = CyberButton(" IMPORT_TASKS", color=CP_ORANGE, is_outlined=True, svg_data=SVGS["CLOCK"])
        self.scan_tasks_btn.clicked.connect(self.scan_tasks)
        row2_layout.addWidget(self.scan_tasks_btn)

        self.dirs_btn = CyberButton(" DIRS", color=CP_YELLOW, is_outlined=True, svg_data=SVGS["FOLDER"])
        self.dirs_btn.clicked.connect(self.open_startup_dirs)
        row2_layout.addWidget(self.dirs_btn)

        self.copy_reg_btn = CyberButton(" REG_PATH", color=CP_CYAN, is_outlined=True, svg_data=SVGS["COPY"])
        self.copy_reg_btn.clicked.connect(self.copy_registry_path)
        row2_layout.addWidget(self.copy_reg_btn)

        self.prune_btn = CyberButton(" PRUNE_LNK", color=CP_RED, is_outlined=True, svg_data=SVGS["TRASH"])
        self.prune_btn.clicked.connect(self.delete_matching_shortcuts)
        row2_layout.addWidget(self.prune_btn)

        row2_layout.addStretch()
        self.search_input = CyberInput("SEARCH_DB://...", self)
        self.search_input.setFixedWidth(220)
        self.search_input.textChanged.connect(self.filter_items)
        row2_layout.addWidget(self.search_input)

        toolbar_main_layout.addLayout(row1_layout)
        toolbar_main_layout.addLayout(row2_layout)
        main_layout.addWidget(toolbar_container)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(2)
        splitter.setStyleSheet(
            f"QSplitter::handle {{ background-color: {CP_DIM}; }} "
            f"QSplitter::handle:hover {{ background-color: {CP_CYAN}; }}"
        )
        self.cmd_container = self.create_column_box("CMD_LINE_INTERFACE", splitter)
        self.app_container = self.create_column_box("APPLICATION_LAYER", splitter)
        main_layout.addWidget(splitter, stretch=1)

    def get_combo_style(self):
        return (
            f"QComboBox {{ background-color: transparent; color: {CP_CYAN}; border: 1px solid {CP_CYAN}; padding: 5px; font-family: 'Consolas'; }} "
            f"QComboBox QAbstractItemView {{ background-color: {CP_PANEL}; color: {CP_TEXT}; selection-background-color: {CP_CYAN}; }}"
        )

    def create_column_box(self, title, splitter):
        wrapper = QWidget()
        layout = QVBoxLayout(wrapper)
        layout.setContentsMargins(0, 0, 0, 0)
        header = QLabel(f"// {title}")
        header.setFont(QFont("Consolas", 11, QFont.Weight.Bold))
        header.setStyleSheet(f"color: {CP_SUBTEXT}; padding-bottom: 5px; border-bottom: 2px solid {CP_DIM};")
        layout.addWidget(header)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet(
            f"QScrollArea {{ background-color: transparent; }} "
            f"QScrollBar:vertical {{ background: {CP_BG}; width: 8px; }} "
            f"QScrollBar::handle:vertical {{ background: {CP_DIM}; }}"
        )
        container = QWidget()
        vbox = QVBoxLayout(container)
        vbox.setAlignment(Qt.AlignmentFlag.AlignTop)
        vbox.setSpacing(8)
        scroll.setWidget(container)
        layout.addWidget(scroll)
        splitter.addWidget(wrapper)
        return vbox

    # ------------------------------------------------------------------
    # Data persistence (atomic write + backup + safe error handling)
    # ------------------------------------------------------------------

    def load_items(self):
        self._load_failed = False
        if not os.path.exists(JSON_FILE):
            self.items = []
            return
        try:
            with open(JSON_FILE, "r", encoding="utf-8") as f:
                raw_items = json.load(f)
            if not isinstance(raw_items, list):
                raise ValueError("startup_items.json root must be a JSON array.")
            self.items = [normalize_item(entry) for entry in raw_items if isinstance(entry, dict)]
        except Exception as exc:
            self._load_failed = True
            self.items = []
            QMessageBox.critical(
                None,
                "LOAD FAILED",
                f"Could not read {JSON_FILE}:\n{exc}\n\nSaving is blocked to prevent overwriting your file.",
            )

    def save_items(self) -> bool:
        if self._load_failed:
            self.update_status("SAVE BLOCKED: FIX startup_items.json FIRST", is_error=True)
            return False
        try:
            if os.path.exists(JSON_FILE):
                shutil.copy2(JSON_FILE, JSON_BACKUP_FILE)
            payload = json.dumps(self.items, indent=2, ensure_ascii=False)
            write_text_atomic(JSON_FILE, payload, encoding="utf-8")
            return True
        except Exception as exc:
            self.update_status(f"SAVE FAILED: {exc}", is_error=True)
            QMessageBox.critical(self, "SAVE FAILED", f"Could not save startup_items.json:\n{exc}")
            return False

    # ------------------------------------------------------------------
    # External source detection (Registry + StartupApproved + Folders + Tasks)
    # ------------------------------------------------------------------

    def refresh_external_sources_sync(self):
        by_name: dict[str, list[dict]] = {}
        for entry in scan_registry_sources():
            key = entry["name"].lower()
            approved = entry.get("_approved_enabled", True)
            hive = entry.get("registry_hive", "HKCU")
            kpath = entry.get("registry_key_path", "")
            label = f"REG:{hive}" if approved else f"REG:BLOCKED"
            tooltip = f"Also present in {hive}\\{kpath}" + (
                " (disabled in Task Manager)" if not approved else " (may double-launch!)"
            )
            by_name.setdefault(key, []).append({
                "kind": "registry",
                "label": label,
                "tooltip": tooltip,
                "removable": True,
                "hive": hive,
                "key_path": kpath,
                "name": entry["name"],
            })

        for entry in scan_startup_folder_sources():
            key = entry["name"].lower()
            approved = entry.get("_approved_enabled", True)
            label = "LNK" if approved else "LNK:BLOCKED"
            fpath = entry.get("_folder_file", "")
            tooltip = f"Also in Startup folder: {fpath}" + (
                " (disabled in Task Manager)" if not approved else " (may double-launch!)"
            )
            by_name.setdefault(key, []).append({
                "kind": "folder",
                "label": label,
                "tooltip": tooltip,
                "removable": True,
                "filepath": fpath,
            })

        for task in self._cached_tasks:
            key = task["name"].lower()
            tpath = task.get("task_path", "\\")
            by_name.setdefault(key, []).append({
                "kind": "task",
                "label": "TASK",
                "tooltip": f"Also an active Scheduled Task: {tpath}{task['name']} (may double-launch!)",
                "removable": True,
                "task_name": task["name"],
                "task_path": tpath,
            })

        self.external_sources_map = by_name

    def _kick_task_cache_refresh(self):
        if self._task_worker and self._task_worker.isRunning():
            return
        self._task_worker = TaskScanWorker(self)
        self._task_worker.completed.connect(self._on_task_cache_ready)
        self._task_worker.start()

    def _on_task_cache_ready(self, entries: list, error: str):
        if not error:
            self._cached_tasks = entries
            self.refresh_external_sources_sync()
            self.populate_lists()

    def update_bootstrap_button_status(self):
        user_state = query_scheduled_task_state(USER_TASK_NAME)
        admin_state = query_scheduled_task_state(ADMIN_TASK_NAME)
        has_user = user_state in ("READY", "RUNNING")
        has_admin = admin_state in ("READY", "RUNNING")
        needs_admin = any(i.get("script_enabled") and i.get("run_as_admin") for i in self.items)
        if has_user and (has_admin or not needs_admin):
            self.tasks_setup_btn.setText(" BOOT TASKS [OK]")
            self.tasks_setup_btn.color = CP_GREEN
        elif has_user and needs_admin and not has_admin:
            self.tasks_setup_btn.setText(" BOOT TASKS [NEED ADMIN]")
            self.tasks_setup_btn.color = CP_ORANGE
        else:
            self.tasks_setup_btn.setText(" BOOT TASKS [UNSET]")
            self.tasks_setup_btn.color = CP_RED
        self.tasks_setup_btn.update_style()

    # ------------------------------------------------------------------
    # List rendering & sorting/filtering
    # ------------------------------------------------------------------

    def change_sort(self, text: str):
        self.sort_by = text
        self.settings.setValue("sort_by", text)
        self.populate_lists()

    def toggle_sort_order(self):
        self.sort_order = "DESC" if self.sort_order == "ASC" else "ASC"
        self.settings.setValue("sort_order", self.sort_order)
        self.order_btn.setText(self.sort_order)
        self.populate_lists()

    def populate_lists(self):
        for layout in (self.cmd_container, self.app_container):
            while layout.count():
                child = layout.takeAt(0)
                if child.widget():
                    child.widget().deleteLater()
        self.widgets_map.clear()

        active_list, inactive_list = [], []
        for item in self.items:
            is_active = bool(item.get("script_enabled", False))
            (active_list if is_active else inactive_list).append((item, is_active))

        key_fn = (
            (lambda x: x[0]["name"].lower())
            if self.sort_by == "Name"
            else (lambda x: x[0].get("added_at", 0))
        )
        is_rev = self.sort_order == "DESC"
        active_list.sort(key=key_fn, reverse=is_rev)
        inactive_list.sort(key=key_fn, reverse=is_rev)

        for item, is_active in active_list + inactive_list:
            ext_sources = self.external_sources_map.get(item["name"].lower(), [])
            missing_reason = check_item_missing_reason(item)
            widget = StartupItemWidget(
                item,
                is_active=is_active,
                external_sources=ext_sources,
                missing_reason=missing_reason,
            )
            widget.toggled.connect(self.handle_toggle)
            widget.launched.connect(self.handle_launch)
            widget.edited.connect(self.handle_edit)
            widget.deleted.connect(self.handle_delete)
            widget.disable_external_requested.connect(self.handle_disable_external)
            widget.open_location_requested.connect(self.handle_open_location)
            self.widgets_map[item["id"]] = widget
            target_col = self.cmd_container if item.get("type") == "Command" else self.app_container
            target_col.addWidget(widget)

        self.filter_items(self.search_input.text())

    def filter_items(self, text: str):
        needle = text.strip().lower()
        for widget in self.widgets_map.values():
            if not needle:
                widget.setVisible(True)
                continue
            item = widget.item
            haystack = " ".join([
                item.get("name", ""),
                get_item_path(item),
                item.get("Command", ""),
                item.get("working_dir", ""),
            ]).lower()
            widget.setVisible(needle in haystack)

    # ------------------------------------------------------------------
    # PowerShell generation (myStartup.ps1 + myStartup_admin.ps1)
    # ------------------------------------------------------------------

    def generate_ps1(self, notify: bool = False) -> bool:
        user_items = [i for i in self.items if i.get("script_enabled") and not i.get("run_as_admin")]
        admin_items = [i for i in self.items if i.get("script_enabled") and i.get("run_as_admin")]
        log_path = get_log_path(self.ps1_file_path)
        admin_path = get_admin_ps1_path(self.ps1_file_path)

        try:
            user_content = build_ps1_document(user_items, label="USER / NON-ADMIN", log_path=log_path)
            admin_content = build_ps1_document(admin_items, label="ADMIN / ELEVATED", log_path=log_path)
            # UTF-8 with BOM (utf-8-sig) is required for Windows PowerShell 5.1 Unicode support
            write_text_atomic(self.ps1_file_path, user_content, encoding="utf-8-sig")
            write_text_atomic(admin_path, admin_content, encoding="utf-8-sig")
            self.update_bootstrap_button_status()
            if notify:
                self.update_status(
                    f"GENERATED PS1 ({len(user_items)} user, {len(admin_items)} admin)"
                )
            return True
        except Exception as exc:
            self.update_status(f"PS1 FAILED: {exc}", is_error=True)
            QMessageBox.warning(self, "PS1 GENERATION FAILED", str(exc))
            return False

    # ------------------------------------------------------------------
    # Item actions
    # ------------------------------------------------------------------

    def handle_toggle(self, item: dict, current_state: bool):
        item["script_enabled"] = not current_state
        if not self.save_items():
            item["script_enabled"] = current_state
            return
        self.generate_ps1()
        widget = self.widgets_map.get(item["id"])
        if widget:
            widget.set_active(item["script_enabled"])
        mode_tag = "ADMIN PS1" if item.get("run_as_admin") else "USER PS1"
        state_tag = "ENABLED" if item["script_enabled"] else "DISABLED"
        self.update_status(f"{state_tag} IN {mode_tag}: {item['name']}")

    def handle_launch(self, item: dict):
        try:
            force_admin = bool(item.get("_run_as_admin") or item.get("run_as_admin", False))
            need_runas = force_admin and not is_process_admin()
            log_path = get_log_path(self.ps1_file_path)
            helper = PS1_HELPER_TEMPLATE.format(label="MANUAL TEST", log_path=ps_quote(log_path))
            invocation = build_ps1_invocation(item, include_delay=False, force_runas=need_runas)
            script = f"{helper}\n{invocation}\n"
            subprocess.Popen(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-ExecutionPolicy",
                    "Bypass",
                    "-EncodedCommand",
                    encode_ps_command(script),
                ],
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            self.update_status(f"LAUNCHED: {item['name']}" + (" (ADMIN)" if force_admin else ""))
        except Exception as exc:
            self.update_status(f"EXEC FAILED: {exc}", is_error=True)

    def handle_edit(self, item: dict):
        existing_names = [i["name"] for i in self.items]
        dlg = ItemDialog(self, item=item, existing_names=existing_names)
        if dlg.exec() and dlg.result_data:
            old_name = item["name"]
            for idx, existing in enumerate(self.items):
                if existing["id"] == item["id"]:
                    self.items[idx] = dlg.result_data
                    break
            if old_name != dlg.result_data["name"]:
                cleanup_legacy_wrappers(old_name)
            self.save_items()
            self.generate_ps1()
            self.refresh_external_sources_sync()
            self.populate_lists()

    def handle_delete(self, item: dict):
        ext_sources = self.external_sources_map.get(item["name"].lower(), [])
        prompt = f"PURGE '{item['name']}' from Startup Manager and regenerate PS1 scripts?"
        if ext_sources:
            labels = ", ".join(s["label"] for s in ext_sources)
            prompt += f"\n\nNote: external source(s) also exist ({labels}) and will NOT be touched unless disabled separately."
        if QMessageBox.question(self, "CONFIRM PURGE", prompt) != QMessageBox.StandardButton.Yes:
            return
        self.items = [i for i in self.items if i["id"] != item["id"]]
        cleanup_legacy_wrappers(item["name"])
        self.save_items()
        self.generate_ps1()
        self.populate_lists()
        self.update_status(f"PURGED: {item['name']}")

    def handle_disable_external(self, item: dict):
        sources = [s for s in self.external_sources_map.get(item["name"].lower(), []) if s.get("removable")]
        if not sources:
            return
        desc = "\n".join(f"• {s['label']}: {s.get('tooltip', '')}" for s in sources)
        if QMessageBox.question(
            self,
            "DISABLE EXTERNAL SOURCES",
            f"Remove/disable these external startup entries for '{item['name']}'?\n\n{desc}",
        ) != QMessageBox.StandardButton.Yes:
            return
        errors = self._disable_source_records(sources)
        self.refresh_external_sources_sync()
        self._kick_task_cache_refresh()
        self.populate_lists()
        if errors:
            QMessageBox.warning(self, "PARTIAL FAILURE", "\n".join(errors))
        else:
            self.update_status(f"DISABLED EXTERNAL SOURCES FOR {item['name']}")

    def _disable_source_records(self, sources: list[dict]) -> list[str]:
        errors = []
        for src in sources:
            kind = src.get("kind")
            if kind == "registry":
                ok, msg = delete_registry_entry(src["hive"], src["key_path"], src["name"])
            elif kind == "folder":
                ok, msg = backup_and_remove_shortcut(src["filepath"])
            elif kind == "task":
                ok, msg = disable_scheduled_task_entry(src["task_name"], src.get("task_path", "\\"))
            else:
                continue
            if not ok:
                errors.append(msg)
        return errors

    def handle_open_location(self, item: dict):
        candidates = []
        script_path = extract_script_path_from_args(item.get("Command", ""))
        if script_path:
            candidates.append(script_path)
        item_path = get_item_path(item)
        if item_path:
            candidates.append(item_path)
        wd = infer_working_dir(item)
        if wd:
            candidates.append(wd)
        for cand in candidates:
            expanded = os.path.expandvars(os.path.expanduser(cand))
            if os.path.isfile(expanded):
                subprocess.Popen(["explorer.exe", f"/select,{expanded}"])
                return
            if os.path.isdir(expanded):
                os.startfile(expanded)
                return
        self.update_status("NO EXISTING PATH TO OPEN", is_error=True)

    def add_item(self):
        existing_names = [i["name"] for i in self.items]
        dlg = ItemDialog(self, existing_names=existing_names)
        if dlg.exec() and dlg.result_data:
            dlg.result_data["added_at"] = time.time()
            self.items.append(dlg.result_data)
            self.save_items()
            self.generate_ps1()
            self.refresh_external_sources_sync()
            self.populate_lists()

    def refresh_items(self):
        self.load_items()
        self.refresh_external_sources_sync()
        self.populate_lists()
        self.update_bootstrap_button_status()
        self._kick_task_cache_refresh()
        self.update_status("REFRESHED")

    # ------------------------------------------------------------------
    # Importers (keep Registry / Folders / Tasks strictly for importing)
    # ------------------------------------------------------------------

    def _import_selected_items(self, selected: list[dict], disable_originals: bool):
        if not selected:
            return
        errors = []
        to_add = []
        for raw in selected:
            src_info = None
            if disable_originals:
                kind = raw.get("_source")
                if kind == "registry":
                    src_info = {
                        "kind": "registry",
                        "hive": raw.get("registry_hive", "HKCU"),
                        "key_path": raw.get("registry_key_path", ""),
                        "name": raw["name"],
                    }
                elif kind == "folder" and raw.get("_folder_file"):
                    src_info = {"kind": "folder", "filepath": raw["_folder_file"]}
                elif kind == "task":
                    src_info = {
                        "kind": "task",
                        "task_name": raw["name"],
                        "task_path": raw.get("task_path", "\\"),
                    }
            cleaned = {k: v for k, v in raw.items() if not k.startswith("_")}
            cleaned["script_enabled"] = bool(raw.get("_approved_enabled", True))
            to_add.append(normalize_item(cleaned))
            if src_info:
                errors.extend(self._disable_source_records([src_info]))

        self.items.extend(to_add)
        self.save_items()
        self.generate_ps1()
        self.refresh_external_sources_sync()
        self._kick_task_cache_refresh()
        self.populate_lists()

        if errors:
            QMessageBox.warning(
                self,
                "IMPORTED WITH WARNINGS",
                "Imported items, but some original sources could not be disabled:\n\n" + "\n".join(errors),
            )
        else:
            self.update_status(f"IMPORTED {len(to_add)} ITEM(S)")

    def scan_folders(self):
        self.update_status("SCANNING STARTUP FOLDERS...")
        existing = {i["name"].lower() for i in self.items}
        found = [e for e in scan_startup_folder_sources() if e["name"].lower() not in existing]
        if not found:
            self.update_status("NO NEW STARTUP FOLDER ENTRIES")
            return
        dlg = ScanResultsDialog(
            found,
            self,
            title="SYSTEM // IMPORT_STARTUP_FOLDERS",
            confirm_text="IMPORT SELECTED",
            source_kind="folder",
        )
        if dlg.exec():
            self._import_selected_items(dlg.selected_items, dlg.disable_originals)

    def scan_registry(self):
        self.update_status("SCANNING REGISTRY...")
        existing = {i["name"].lower() for i in self.items}
        found = [e for e in scan_registry_sources() if e["name"].lower() not in existing]
        if not found:
            self.update_status("NO NEW REGISTRY ENTRIES")
            return
        dlg = ScanResultsDialog(
            found,
            self,
            title="SYSTEM // IMPORT_REGISTRY_RUN",
            confirm_text="IMPORT SELECTED",
            source_kind="registry",
        )
        if dlg.exec():
            self._import_selected_items(dlg.selected_items, dlg.disable_originals)

    def scan_tasks(self):
        self.update_status("SCANNING LOGON/BOOT TASKS...")
        worker = TaskScanWorker(self)
        self._scan_tasks_worker = worker
        worker.completed.connect(self._finish_scan_tasks)
        worker.start()

    def _finish_scan_tasks(self, entries: list, error: str):
        if error:
            self.update_status(f"TASK SCAN FAILED: {error}", is_error=True)
            return
        self._cached_tasks = entries
        existing = {i["name"].lower() for i in self.items}
        found = [e for e in entries if e["name"].lower() not in existing]
        if not found:
            self.update_status("NO NEW LOGON/BOOT TASK ENTRIES")
            self.refresh_external_sources_sync()
            self.populate_lists()
            return
        dlg = ScanResultsDialog(
            found,
            self,
            title="SYSTEM // IMPORT_LOGON_TASKS",
            confirm_text="IMPORT SELECTED",
            source_kind="task",
        )
        if dlg.exec():
            self._import_selected_items(dlg.selected_items, dlg.disable_originals)

    def delete_matching_shortcuts(self):
        names = {i["name"].lower() for i in self.items}
        matches = []
        for d in get_startup_dirs():
            if not os.path.isdir(d):
                continue
            for f in os.listdir(d):
                if f.lower() == "desktop.ini":
                    continue
                if os.path.splitext(f)[0].lower() in names:
                    matches.append(os.path.join(d, f))
        if not matches:
            self.update_status("NO MATCHING SHORTCUTS TO PRUNE")
            return
        preview = "\n".join(matches[:15])
        if len(matches) > 15:
            preview += f"\n... and {len(matches) - 15} more"
        if QMessageBox.question(
            self,
            "PRUNE STARTUP SHORTCUTS",
            f"Move {len(matches)} matching shortcut(s) to {DISABLED_BACKUP_DIR}?\n\n{preview}",
        ) != QMessageBox.StandardButton.Yes:
            return
        moved, errors = 0, []
        for path in matches:
            ok, msg = backup_and_remove_shortcut(path)
            if ok:
                moved += 1
            else:
                errors.append(msg)
        self.refresh_external_sources_sync()
        self.populate_lists()
        if errors:
            QMessageBox.warning(self, "PRUNE WARNINGS", "\n".join(errors))
        self.update_status(f"BACKED UP & PRUNED {moved} SHORTCUT(S)")

    # ------------------------------------------------------------------
    # Miscellaneous dialogs & toolbar helpers
    # ------------------------------------------------------------------

    def open_startup_dirs(self):
        for d in get_startup_dirs():
            if os.path.isdir(d):
                os.startfile(d)

    def copy_registry_path(self):
        QApplication.clipboard().setText(r"Computer\HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Run")
        self.update_status("REGISTRY PATH COPIED")

    def open_bootstrap_tasks(self):
        BootstrapTasksDialog(self).exec()

    def open_log_viewer(self):
        LogViewerDialog(get_log_path(self.ps1_file_path), self).exec()

    def select_ps1_path(self):
        chosen, _ = QFileDialog.getSaveFileName(self, "SELECT USER PS1 PATH", self.ps1_file_path, "PS1 (*.ps1)")
        if chosen:
            self.ps1_file_path = os.path.normpath(chosen)
            self.settings.setValue("ps1_file_path", self.ps1_file_path)
            self.generate_ps1(notify=True)

    def open_gemini_settings(self):
        GeminiSettingsDialog(self.settings, self).exec()

    def update_status(self, text: str, is_error: bool = False):
        self.status_label.setText(text)
        self.status_label.setStyleSheet(f"color: {CP_RED if is_error else CP_CYAN};")
        self._status_timer.stop()
        if not is_error:
            self._status_timer.start(4000)


def make_app_icon():
    svg = (
        b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
        b'<rect width="64" height="64" rx="10" fill="#050505"/>'
        b'<path d="M32 6 C22 6 14 18 14 30 L14 38 L20 44 L20 52 L26 52 L26 46 L38 46 L38 52 L44 52 L44 44 L50 38 L50 30 C50 18 42 6 32 6Z" fill="#FCEE0A"/>'
        b'<circle cx="32" cy="26" r="6" fill="#050505"/>'
        b'<path d="M20 44 L16 54 L26 50Z" fill="#FF003C"/>'
        b'<path d="M44 44 L48 54 L38 50Z" fill="#FF003C"/>'
        b'<circle cx="32" cy="26" r="3" fill="#00F0FF"/></svg>'
    )
    renderer = QSvgRenderer(QByteArray(svg))
    pix = QPixmap(64, 64)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    renderer.render(painter)
    painter.end()
    return QIcon(pix)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(GLOBAL_APP_STYLE)
    app.setWindowIcon(make_app_icon())
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
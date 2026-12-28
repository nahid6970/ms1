# STARTUP // CONTROL (PS1 v3)

A dark cyberdeck-themed PyQt6 GUI for managing Windows startup entries through **generated PowerShell scripts**, with live process monitoring, Python/Flask reliability helpers, Gemini command review, and importers for legacy Windows startup sources.

---

## How Startup Works

Startup Manager generates **two** PowerShell scripts (UTF-8 with BOM for Windows PowerShell 5.1, atomic writes):

| Script | Purpose | Logon Task Trigger |
|---|---|---|
| `myStartup.ps1` | Standard (non-admin) apps & servers | `StartupManager_User` (`AtLogOn`, limited) |
| `myStartup_admin.ps1` | Items marked **Run as Admin** | `StartupManager_Admin` (`AtLogOn`, highest — no UAC prompt) |

Both tasks launch headlessly via:
```text
conhost.exe --headless powershell.exe -NoProfile -ExecutionPolicy Bypass -File "<script>"
```

Open **Boot Tasks** in the header bar to register, update, run, or remove either task. The header button automatically detects **`READY`**, **`DISABLED`**, **`MISSING`**, and **`STALE`** (when a task's `-File` path no longer matches your current `PS1 PATH`).

---

## UI Overview

### Top Header Bar
- **Unified Filter & KPI Pills:** `ALL`, `ACTIVE`, `RUNNING`, `INACTIVE`, `ADMIN`, `ALERTS` — show live counts and highlight the active filter.
- **Boot Tasks Button:** Live status of `StartupManager_User` / `StartupManager_Admin` (checked asynchronously off the UI thread).

### Action Bar & Shortcuts
- **Search (`Ctrl+F`):** Debounced filtering across `name`, `path`, `Command` (args), `working_dir`, and `group`.
- **`Import ▾`:**
  - Import from Startup Folders (`%ProgramData%` / `%APPDATA%`)
  - Import from Registry `Run` / `RunOnce` (`HKCU`, `HKLM`, `Wow6432Node`)
  - Import from Scheduled Tasks (`Logon` / `Boot` triggers)
  - Open Startup Folders, Copy `HKCU\...\Run` path, Prune Matching Shortcuts (backed up to `disabled_startup_backups/`)
- **`Tools ▾`:**
  - View `startup.log`
  - **Apply Safe Defaults to All Python/Flask Items...**
  - Change PS1 Output Path (prompts to update Boot Tasks if registered)
  - Refresh All (`F5`)
  - Gemini AI Settings
- **`Generate PS1`** — Rebuilds both `.ps1` scripts immediately.
- **`New Entry` (`Ctrl+N`)** — Opens the item editor.
- **Sort Strip:** Visible entry count + sort by **`Order`**, **`Name`**, or **`Date`** (`↑ ASC` / `↓ DESC`).

### Item Cards
- **Toggle Switch:** Enables/disables the entry in `myStartup.ps1` or `myStartup_admin.ps1` (rolls back automatically if script generation fails).
- **Live Badges:**
  - `● LIVE` / `● LIVE ×N` (currently running, with PID tooltip)
  - Group tag & `#order` (when non-default `!= 100`)
  - `ADMIN`, `GUARD` (`skip_if_running`), `LOG` (`log_output`), `CUSTOM` (`custom_ps1_enabled`), `+Ns` (cumulative delay)
  - `DUP` (another JSON item targets the same executable/script path)
  - `MISSING` (path, script, working dir, or custom PS1 target not found)
  - External source warnings: `REG:HKCU`, `REG:HKLM`, `REG:BLOCKED`, `LNK`, `LNK:BLOCKED`, `TASK`
- **Inline Buttons:** `▶` Run Now / `■` Stop (swaps when running), `✎` Edit, `⋯` More actions menu.
- **Context Menu:** `Stop Process (PID ...)` & `Restart` (when running), `Run Now`, `Run as Admin`, `Edit Config`, `Relocate Missing File...` (when missing), `Open File Location`, `View Output Logs (stdout + stderr)` (when `LOG` is enabled), `Apply Safe Python/Flask Defaults` (for Python entries), `Disable External Source(s)`, `Delete Entry`.

---

## Python / Flask Reliability Features

- **Auto-swap `pythonw` → `python.exe` (+ `-Hidden`)** when `log_output` is enabled, because `pythonw.exe` is a GUI-subsystem binary that causes `sys.stdout is None` crashes and unreliable log redirection.
- **Environment defaults** set in generated scripts: `PYTHONUNBUFFERED=1` (instant log flushing) and `PYTHONIOENCODING=utf-8` (avoids `UnicodeEncodeError` in redirected logs).
- **Per-item logs:** Stored in `logs\<name>_<id6>.out.log` and `.err.log`; viewer displays combined **`STDERR`** + **`STDOUT`** tails.
- **Smarter `GUARD` (`skip_if_running`):** Checks `Win32_Process` restricted to interpreter processes so having `app.py` open in an editor never tricks Startup Manager into skipping Flask.
- **1-Click Defaults:** Available per item or in bulk via **Tools → Apply Safe Defaults to All Python/Flask Items...** (switches `pythonw → python.exe`, enables `Hide Terminal`, `LOG`, and `GUARD`).

---

## Importers & External Source Detection

- Scans Startup Folders, Registry `Run`/`RunOnce`, and `Logon`/`Boot` Scheduled Tasks, respecting Windows **`StartupApproved`** disabled states.
- Import dialogs use elided card rows (no right-edge clipping) and let you optionally remove/backup/disable the original Windows entry to prevent double-launching.
- Disabling `HKLM` or elevated tasks batches permission-denied items into a **single UAC prompt**.
- *Note:* Internal `DUP` badges match by normalized target path/script; external source badges (`REG:*`, `LNK`, `TASK`) currently match by exact case-insensitive name.

---

## Gemini Integration

- **Tools → Gemini AI Settings** manages your API key in **Windows Credential Manager** (`gemini_credentials.py`) and tests text-generation models (`gemini_support.py`, skipping non-text models and using `max_output_tokens=256` for thinking models).
- **Analyze with Gemini** in the item editor inspects path, arguments, working directory, `hide_terminal`, `run_as_admin`, and PowerShell syntax. Suggested changes are shown side-by-side before applying; if `ps1_command` changes, **Use custom PowerShell command override** is enabled automatically.

---

## Data Files

| File / Folder | Purpose |
|---|---|
| `startup_items.json` | Startup item definitions (stable `id`, atomic writes, `.bak` backup) |
| `startup_items.json.bak` | Automatic backup written before each save |
| `~/Desktop/myStartup.ps1` | Generated non-admin startup script (configurable via `PS1 PATH`) |
| `~/Desktop/myStartup_admin.ps1` | Generated elevated startup script |
| `~/Desktop/startup.log` | Runner execution log (auto-trimmed to last 500 lines when > 1 MB) |
| `~/Desktop/logs/` | Per-item stdout/stderr logs (`*.out.log`, `*.err.log`) |
| `disabled_startup_backups/` | Backups of pruned/disabled Startup folder shortcuts |
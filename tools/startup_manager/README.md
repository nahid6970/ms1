# STARTUP // MANAGER v3.0 (PowerShell Startup)

A cyberpunk-themed PyQt6 GUI for managing Windows startup items through **generated PowerShell scripts**, while keeping Windows Registry, Startup Folders, and Task Scheduler available as **importers**.

## How Startup Works

Startup Manager generates **two** PowerShell scripts (UTF-8 with BOM for Windows PowerShell 5.1):

| Script | Purpose | Trigger |
|---|---|---|
| `myStartup.ps1` | Standard (non-admin) apps & servers | `StartupManager_User` Scheduled Task (`AtLogOn`, limited) |
| `myStartup_admin.ps1` | Items marked **RUN AS ADMIN** | `StartupManager_Admin` Scheduled Task (`AtLogOn`, highest — no UAC prompt) |

Both scripts are triggered headlessly via `conhost.exe --headless powershell.exe -NoProfile -ExecutionPolicy Bypass -File ...` and log every launch attempt to `startup.log` next to `myStartup.ps1`.

Open **BOOT TASKS** in the toolbar to register, update, run, or remove either logon task and view `startup.log`.

## Key Features

### Single Source of Truth
- Each entry is stored with a stable `id` in `startup_items.json` (atomic writes with `.bak` backup).
- PowerShell invocations are generated safely from `path`, `Command` (args), `working_dir`, `hide_terminal`, `delay_seconds`, and `run_as_admin`.
- A **USE CUSTOM PS1 OVERRIDE** checkbox is available when you explicitly want to use a raw `ps1_command`.
- Editing or deleting an entry preserves metadata, cleans up legacy wrapper files, and immediately regenerates both scripts.

### Live Badges & Context Menu
- Badges show: `ADMIN`, `CUSTOM`, `+Xs` (startup delay), `MISSING` (broken path/script/working dir), and external source warnings (`REG:*`, `REG:BLOCKED`, `LNK`, `LNK:BLOCKED`, `TASK`).
- Right-click any entry to: **EXECUTE PROTOCOL**, **EXECUTE AS ADMIN**, **EDIT CONFIG**, **OPEN LOCATION**, **DISABLE EXTERNAL SOURCE(S)**, or **PURGE ENTRY**.

### Importers (Read-Only by Default)
| Button | What it scans |
|---|---|
| `IMPORT_DIR` | `%ProgramData%` and `%APPDATA%` Startup folders + `StartupApproved` state |
| `IMPORT_REG` | `HKCU`/`HKLM`/`Wow6432Node` `Run` & `RunOnce` + `StartupApproved` state |
| `IMPORT_TASKS` | Non-Microsoft Scheduled Tasks with `Logon` or `Boot` triggers |

Each import dialog lets you optionally remove/backup/disable the original Windows entry to prevent double-launching.

### Gemini Integration
- **GEMINI** opens API and model settings (API key stored in Windows Credential Manager).
- **GEMINI // ANALYZE** in the item dialog reviews path, arguments, working directory, and PowerShell syntax and shows suggestions for review before applying.

## Data Files
| File | Purpose |
|---|---|
| `startup_items.json` | Startup item definitions (with `.bak` backup on save) |
| `~/Desktop/myStartup.ps1` | Generated non-admin startup script (configurable via `PS1 PATH`) |
| `~/Desktop/myStartup_admin.ps1` | Generated elevated startup script |
| `~/Desktop/startup.log` | Execution log from logon and manual runs |
| `disabled_startup_backups/` | Backups of pruned/disabled Startup folder shortcuts |
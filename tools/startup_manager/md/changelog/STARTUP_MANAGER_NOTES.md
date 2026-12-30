# Startup Manager Architecture & Technical Notes

This document summarizes how Startup Manager v3 generates startup scripts, monitors running processes, manages logon tasks, and handles manual execution previews.

---

## 1. PowerShell-Only Dual-Script Architecture

Startup Manager no longer writes directly to `HKCU\...\Run` or generates per-item `.vbs` / `.ahk` wrappers. Instead, it maintains a single JSON source of truth (`startup_items.json`) and deterministically generates two PowerShell scripts (written atomically with `utf-8-sig` BOM for PowerShell 5.1 compatibility):

1. **`myStartup.ps1`** — Contains all enabled entries where `run_as_admin` is `false`.
2. **`myStartup_admin.ps1`** — Contains all enabled entries where `run_as_admin` is `true`.

### Why Split Into Two Scripts?
- Launching a single script **unelevated** forces `-Verb RunAs` UAC prompts on every boot for admin items.
- Launching a single script **elevated** gives *every* app (browsers, Flask servers, launchers) admin rights and breaks drag-and-drop from non-elevated Explorer (UIPI).
- Splitting lets standard items run unprivileged while a single elevated Scheduled Task runs admin items silently with `RunLevel = Highest`.

---

## 2. Bootstrap Logon Tasks

Two Windows Scheduled Tasks trigger the generated scripts at sign-in (`AtLogOn`):

- **`StartupManager_User`** (`RunLevel = Limited`)
- **`StartupManager_Admin`** (`RunLevel = Highest`)

Both invoke:
```text
conhost.exe --headless powershell.exe -NoProfile -ExecutionPolicy Bypass -File "<script_path>"
```
Using `conhost.exe --headless` avoids the brief Windows Terminal flash seen on Windows 11 with plain `-WindowStyle Hidden`.

Task state is checked asynchronously off the UI thread via `schtasks /Query /TN "<name>" /XML` (`BootstrapStatusWorker`):
- `READY` — Enabled and `-File` matches the current configured PS1 path.
- `STALE` — Exists and enabled, but `-File` points to a different PS1 path.
- `DISABLED` — `<Settings>/<Enabled>` is `false`.
- `MISSING` — Task is not registered.
- The dialog keeps one active status worker at a time and clears its reference when that worker finishes. Closing or detaching the dialog disconnects its callbacks and reparents a running worker to the main window so it can finish safely; Qt object-lifetime errors during cleanup are ignored. A completed or already-deleted worker cannot block a later refresh.

---

## 3. Generated Script Helpers (`PS1_HELPER_TEMPLATE`)

Each generated script includes:
- **`$env:PYTHONUNBUFFERED = '1'`** and **`$env:PYTHONIOENCODING = 'utf-8'`** so child Python/Flask logs flush immediately and avoid Windows `charmap` encoding crashes.
- **Log rotation:** Trims `startup.log` to the last 500 lines if it exceeds 1 MB.
- **`Write-StartupLog`:** Appends timestamped UTF-8 entries (`OK`, `SKIP`, `FAIL`) to `startup.log`.
- **`Test-ItemRunning`:** Used by `-SkipIfRunning` (`GUARD`).
  - For interpreters (`python`, `pythonw`, `autohotkey*`, `powershell`, `pwsh`, `cmd`, `wscript`, `cscript`), matches `Win32_Process` entries where **both** the process executable is an interpreter **and** the normalized `CommandLine` contains the target script path (prevents false matches from editors like VS Code).
  - For standalone executables, checks `Get-Process -Name <stem>`.
- **`Start-Item`:**
  - Respects `-SkipIfRunning` before sleeping for `-DelaySeconds` (sequential/cumulative delay).
  - Applies `-WorkingDirectory` (auto-inferred from script or executable path if blank), `-Hidden`, `-RunAs` (only for manual elevated tests), and `-RedirectStandardOutput` / `-RedirectStandardError` (skipped when `-RunAs` is used, since `Start-Process` disallows combining them).

Items are sorted inside each generated `.ps1` by `(order, name.lower())` (default `order = 100`).

---

## 4. Python / Flask Handling

- When `log_output` is enabled on a `pythonw` / `pythonw.exe` / `.pyw` entry, `resolve_launch_spec()` auto-swaps to `python` / `python.exe` and forces `-Hidden`, because `pythonw.exe` is a GUI-subsystem binary that does not reliably redirect stdout/stderr and causes `sys.stdout is None` crashes in Flask/Werkzeug/Click.
- `format_arg_string()` auto-quotes leading unquoted script paths containing spaces (supports both `\` and `/` as well as `%ENVVAR%` prefixes).
- `LogViewerDialog` reads at most the last 256 KB per file and displays `STDERR` and `STDOUT` together for per-item logs.

---

## 5. Manual Execution Preview, Live Monitoring & Stop/Restart

- **Preview (`Run Now` / `Run as Admin`):** Uses the exact same `PS1_HELPER_TEMPLATE` + `build_ps1_invocation()` path via PowerShell `-EncodedCommand` (UTF-16LE base64) so manual tests match boot behavior without command-line escaping bugs.
  - For `custom_ps1_enabled` entries, **Run as Admin** elevates the custom snippet via `Start-Process powershell.exe -Verb RunAs -EncodedCommand ...`.
  - **Restart** passes `ignore_skip_guard=True` so `-SkipIfRunning` is bypassed cleanly.
- **Live Running Status (`RunningProcessWorker`):** Queries `Win32_Process` once off the UI thread (on startup, after launch/stop/refresh, and every 10 seconds while visible and not minimized) and updates cards in place via `set_running_pids()` without rebuilding layouts. Skips generic host processes (`explorer`, `rundll32`, `conhost`, `svchost`, `dllhost`, `taskhostw`) and Startup Manager's own PID.
- **Stop (`stop_pids`):** Terminates process trees using `taskkill /PID <pid> /T /F` (cleanly stopping Flask reloader child processes) and offers UAC elevation on Access Denied.

---

## 6. Performance, Thread Safety & Persistence

- **Atomic persistence:** `save_items()` copies `startup_items.json` to `.bak` and replaces via temp file + `os.replace()`. Corrupt JSON sets `_load_failed = True` to block accidental overwrite.
- **Schema preservation:** Editing merges over the existing dict (`{**item, ...}`) so metadata like `id`, `added_at`, `registry_hive`, `registry_key_path`, and `origin` are never dropped. Legacy `show_terminal: false` migrates to `hide_terminal: true`.
- **UI responsiveness:** SVG icons are cached (`_ICON_CACHE`), `ElidedLabel` caches elided strings and uses explicit colors for reliable Qt6 repainting, missing-path / `shutil.which` checks are cached (`_missing_reason_cache`), search is debounced (`60ms`) over precomputed `_search_haystack`, and `populate_lists()`/`filter_items()` batch updates with `setUpdatesEnabled(False/True)`.
- **Filtered visibility:** Entry rows are reconciled against their explicit hidden state (`isHidden()`) when filters change, preserving filter results even when a parent container is hidden.
- **Shutdown safety:** `MainWindow.closeEvent()` sets `_closing = True`, stops timers, blocks worker signals, and waits cleanly for any active `QThread` children.
- **Legacy cleanup:** Editing/renaming or deleting an item cleans up matching leftover files in `vbs/` or `ahk_wrappers/`.

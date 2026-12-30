# Architecture

## Configuration and generated scripts

`startup_items.json` is the source of truth. `normalize_item()` fills and normalizes item fields while preserving metadata. `save_items()` writes through a temporary file and `os.replace()`, maintaining a `.bak` copy and preventing overwrite after a corrupt load.

`generate_ps1()` partitions enabled entries by `run_as_admin` and writes the user and admin PowerShell scripts atomically with UTF-8 BOM encoding. The helper template supplies launch, logging, delay, working-directory, hidden-window, and skip-if-running behavior. Boot tasks invoke these scripts at logon: `StartupManager_User` at limited privilege and `StartupManager_Admin` at highest privilege.

Manual Run Now and Run as Admin use the same helper and invocation builder as generated scripts, encoded for PowerShell. Admin custom snippets use an elevated PowerShell process.

## Runtime components

- Qt dialogs cover item editing, logon task management, source scans, Gemini configuration/review, and output logs.
- `RunningProcessWorker`, `BootstrapStatusWorker`, and task scan workers perform slow system queries away from the UI thread.
- The main window coordinates persistence, script generation, filtering, process status updates, external source import/disable, and refresh.
- Gemini API and Credential Manager support are implemented directly in `startup.py`. Its client lists supported generation models, tests models, generates text/JSON, and analyzes startup entries into validated, reviewable suggestions. API calls use Python's standard-library HTTP modules; API keys use Windows Credential Manager.

## Process and task behavior

Running process status is computed from Windows process data and mapped to entries; stop uses `taskkill` with process-tree termination. Bootstrap task status distinguishes READY, STALE, DISABLED, and MISSING. Worker references are cleared when finished, and dialog close/detach cleanup tolerates Qt lifetime errors while allowing running workers to complete under the main window.

## External source handling

The app scans Startup folders, Registry Run/RunOnce locations, and scheduled tasks. StartupApproved state is read when scanning. Import/disable flows can back up shortcuts, delete registry values, or disable tasks, batching some elevated operations.

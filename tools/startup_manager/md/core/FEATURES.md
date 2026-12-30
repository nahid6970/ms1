# Features

## Startup entries

- Add, edit, enable, disable, delete, sort, and search entries.
- Configure executable/script path, arguments, working directory, order, delay, group, admin elevation, hidden launch, skip-if-running guard, output logging, and optional custom PowerShell.
- Generate separate user and admin startup scripts and manage their logon Scheduled Tasks.
- Run, stop, restart, and elevate entries manually; inspect stdout/stderr logs.
- Detect duplicate targets and missing paths, and relocate missing files.

## Filtering and monitoring

- Filter by all, active, running, inactive, admin, or alerts; search across entry fields.
- Display process status and PIDs, with periodic refresh while the window is visible.

## Import and maintenance

- Scan/import Startup folder shortcuts, Registry Run/RunOnce entries, and logon/boot scheduled tasks.
- Open startup folders, copy the current-user Run key path, and prune matching shortcuts with backup support.
- Apply safe Python/Flask defaults individually or in bulk.
- View the runner log and change the generated script output path.

## Gemini

Configure and test a Gemini model, then request analysis of an entry. Suggested changes are reviewable before applying. Credentials are managed through Windows Credential Manager.

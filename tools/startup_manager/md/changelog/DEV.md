# Development Changelog

## 2026-12-31 — Gemini support consolidation

Commit `cfd4f8316` (`refactor(startup-manager): consolidate Gemini support into startup module`) moved the Gemini REST client and Windows Credential Manager functions into `startup.py` and removed the two standalone Gemini modules. The client still handles model listing, generation and entry analysis; credentials remain stored in Windows Credential Manager.

## 2026-12-31 — Bootstrap status worker and filter fix

Commit `5ad5a5bd3` (`fix(startup-manager): guard worker cleanup and preserve filtered visibility`) hardened `BootstrapTasksDialog` worker lifecycle: it clears the reference when the active worker finishes, handles deleted Qt wrappers during refresh/detach, disconnects dialog callbacks before reparenting a running worker, and connects the worker completion signal to cleanup. Filtering now compares `isHidden()` with the desired visibility before updating each item widget.

## 2026-12-31 — Locker entry

Commit `2198afb87` added Locker to startup items. The repository's current JSON includes item data; behavior details should be confirmed against the current item schema and source before treating this as a distinct application feature.

## Earlier documented behavior

The previous `startup_manager_notes.md` described the dual PowerShell script design, logon tasks, launch helpers, Python/Flask handling, execution previews, process monitoring, persistence, and legacy wrapper cleanup. That document is preserved in the repository as historical source material; current summaries are organized under `md/core/` and should be checked against source when maintained.

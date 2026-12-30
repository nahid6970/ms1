# AI Context

## Project

Startup Manager is a Windows desktop application implemented in `startup.py`. Treat `startup_items.json` as user data and the Python source as the authority for current behavior. This application manages Windows startup entries; it does not directly use the Registry Run keys as its primary startup mechanism.

## Working constraints

- The application is Windows-specific and built with PyQt6.
- Entry definitions are persisted as JSON. The app generates separate standard and elevated PowerShell scripts.
- External startup sources can be inspected and imported; changes to external entries may require elevation.
- Gemini integration is optional. Gemini API, analysis, and Windows Credential Manager credential functions are integrated in `startup.py`; there are no separate Gemini support modules.
- `ahk_wrappers/` and `vbs/` are legacy-related folders; source contains cleanup support for matching old wrappers.

## Documentation map

`ARCHITECTURE.md` describes data flow and runtime components; `FEATURES.md` catalogs user capabilities; `UI_UX.md` describes screens and interactions. Changelogs and incident notes are historical and should not override current source behavior.

# Recent Development Log

## 2026-12-02 - Add linked Markdown action to selection menus

- Added a per-text-shortcut **Show "Modify md File" in context menu** toggle. When enabled for a shortcut linked to a `.md` or `.markdown` file, AHK generation appends a separator and **Modify md File** to the bottom of its selection menu; selecting it launches Notepad++ with the source path.
- Corrected the action's placement after clarifying that it belongs in the generated Ctrl+D selection menu, not the editor's shortcut-list context menu. Updated the local generated AHK output for the existing Ctrl+D shortcut.
- Fixed an indentation error in the editor context-menu setup and verified `ahk_gui_pyqt.py` with `python -m py_compile`.
- Updated `FEATURES.md` and `SELECTION_MENU.md` with the setting and behavior.

## 2026-11-21 - Keep GUI Launcher Windows Visible

- Fixed launcher generation so `Hide Terminal Window` no longer passes AutoHotkey's `Hide` option to direct executables. That option hid GUI applications such as Game Speed Control along with any console window.
- Inspected `tempo-speed-control.exe`: it is a 64-bit console-subsystem executable that also creates its Tauri GUI. Launchers with hiding enabled now use `CreateProcessW` with `CREATE_NO_WINDOW` for `.exe` targets, suppressing the console without hiding the app window.
- Python and PowerShell script handling remains specialized, and `.bat`/`.cmd` launch through `cmd.exe` with the toggle controlling the console window.
- Updated the launcher checkbox guidance and `FEATURES.md` to describe the behavior.

All sessions are recorded here. Do not archive old entries.

# Recent Development Log

All sessions are recorded here. Do not archive old entries.

## 2026-10-30 - Run as Admin: Separate Elevated AHK Instance (revised approach)

### Problem with the original per-shortcut approach

The first implementation launched an elevated companion `.ahk` file per hotkey press (`*RunAs` on each trigger). This caused:
- Focus loss — the UAC prompt steals focus so `WinExist("A")` in the elevated process returns the wrong window.
- Timing issues — the elevated process starts too late for window-manipulation shortcuts like `#d` (minimize) or `!q` (kill foreground).

### New architecture

Admin-flagged shortcuts are collected into a **separate `generated_shortcuts_admin.ahk`** file. This file:
1. Self-elevates once on startup (`if !A_IsAdmin { Run '*RunAs ...' ; ExitApp }`)
2. Runs as a persistent elevated AHK instance alongside `generated_shortcuts.ahk`
3. Has the UAC prompt only once — not per keypress

### How `ahk_v2.ahk` starts it

Added to `C:\@delta\ms1\ahk_v2.ahk` right after the `#Include` for `generated_shortcuts.ahk`:
```ahk
if FileExist("C:\@delta\ms1\autohotkey\shortcut_manager\generated_shortcuts_admin.ahk") {
    if !A_IsAdmin
        Run '*RunAs ' . A_AhkPath . ' "C:\@delta\ms1\autohotkey\shortcut_manager\generated_shortcuts_admin.ahk"'
}
```

Reloading the main script auto-launches the admin instance.

### Generation changes

- Script shortcuts with `run_as_admin` → go into `admin_lines`, emitted inline (no companion files)
- Launcher shortcuts with `run_as_admin` → go into `admin_lines` with normal `Run()` (no `*RunAs` prefix — already elevated)
- If no admin shortcuts exist: `generated_shortcuts_admin.ahk` is deleted to avoid stale hotkeys
- Old `ahk_elv_*.ahk` companion files are cleaned up on every generate

### UI

- 🛡 icon shown before the shortcut name in the list (no pill/badge, just the icon)
- Status bar shows both filenames and count when admin shortcuts exist

### Files changed

- `ahk_gui_pyqt.py` — generation logic, UI
- `C:\@delta\ms1\ahk_v2.ahk` — added auto-launch of admin instance


## 2026-09-29 - Apply exclusion rules across shortcut types

- Exclusion guards cover matching hotkeys in script, launcher, context, text, background-script, and key-remap shortcuts.
- Blank exclusion rules also guard typed text and file triggers; specific hotkey rules match only actual hotkeys.
- Updated `FEATURES.md`, `KEYBOARD_SHORTCUTS.md`, `dev.md`, and this handoff document to describe the current behavior.

## 2026-08-10 - External Source File Support for Text Shortcuts

**What We Accomplished:**

- Text shortcuts can now reference an external file (`.txt`, `.md`, `.markdown`, `.log`, `.csv`, `.json`, `.ini`) as the source of their replacement text.
- Added a **Source File (optional)** field to the Edit Text Shortcut dialog with **Browse…** and **⟳ Reload** buttons.
- When a source file is configured, the GUI auto-loads the file content into the Replacement Text box (read-only, with an orange hint) so the user can preview exactly what will be used.
- On **Generate AHK**, the app re-reads the source file fresh and embeds the current content — flow is: edit the file in Notepad++ → click Generate AHK → done. No copy-pasting into the GUI text box.
- If a source file is missing, the dialog blocks saving with a warning; generation falls back to the last-saved text and shows a status-bar warning.
- File-backed text shortcuts show a 📄 icon next to their name in the main list.
- Added module-level `read_text_file_content()` helper; also added missing `QFileDialog` to module-level imports (previously only imported locally).

**Files Modified:**

- `ahk_gui_pyqt.py`
- `md/RECENT.md`
- `md/FEATURES.md`

## 2026-07-19 15:30 - Native Menu Toggle & Stability Fixes

**What We Accomplished:**

- **Native Menu Toggle**: Added a configuration setting (`use_native_menu`) to toggle between the custom side-by-side cascading GUI menu and the standard AHK native context menus.
- **Settings Dialog**: Added a checkbox "Use standard Windows native context menu" to allow user configuration.
- **Stability Fixes**:
  - Bound `menuObj` to individual item callbacks in `CustomMenuGUI` to fix an out-of-bounds `Invalid Index` runtime crash when clicking menu items during transition cycles.
  - Added transition guards (`isTransitioning`) to `OnItemClick` and `EnterSubmenu` to prevent redundant reload/hover bugs when clicking menu parent items.
- **Documentation**: Updated `FEATURES.md`, `SELECTION_MENU.md`, `PROBLEMS_AND_FIXES.md`, and `lastsession.md` to reflect the latest changes.

**Files Modified:**

- `ahk_gui_pyqt.py`
- `lastsession.md`
- `md/FEATURES.md`
- `md/SELECTION_MENU.md`
- `md/PROBLEMS_AND_FIXES.md`
- `md/RECENT.md`

## 2026-07-19 13:22 - Favourite Bookmark Feature

**What We Accomplished:**

- Added a ⭐ Favourite checkbox (yellow-styled) in the shortcut edit dialog, below "Enable Shortcut".
- Favourited shortcuts display a ⭐ icon before their name in the main view.
- Added a collapsible "⭐ Favourites" section at the very top of the first column that aggregates all favourited shortcuts from every type (script, launcher, text, file, context, exclusion, startup, remap).
- The `favourite` field is persisted in `ahk_shortcuts.json`.

**Files Modified:**

- `ahk_gui_pyqt.py`
- `md/RECENT.md`


## 2026-07-19 12:17 - Shell Command Execution Tag (`cmd:`) for Selection Menus

**What We Accomplished:**

- Added `[cmd:...]` tag support to selection menus. Items with this tag execute shell commands when clicked.
- Added 4 AHK helper functions: `RunCmd` (hidden CMD), `RunCmdVisible` (visible CMD), `RunPwsh` (hidden pwsh), `RunPwshVisible` (visible pwsh).
- Added `[shell:pwsh]` modifier tag to select PowerShell instead of CMD.
- Added `[show:visible]` modifier tag to keep the terminal window open instead of running hidden.
- Updated `SELECTION_MENU.md` with tag table, examples, and generated AHK code.

**Files Modified:**

- `ahk_gui_pyqt.py`
- `md/RECENT.md`
- `md/SELECTION_MENU.md`

## 2026-07-19 08:05 - Menu Closing Reliability & Activation Back-tracking

**What We Accomplished:**

- Resolved menu-closing bugs where parent menus remained stuck open on the screen after backtracking.
- Added explicit activation to the parent menu GUI during mouse hover backtracking (`OnMouseMove`), ensuring it regains focus and receives deactivate events.
- Enhanced the global `OnActivate` message hook to perform validation across all menu windows (verifying if both the deactivated window and the newly activated window belong to the menu stack). If focus moves to any window outside the menu stack, all menus are closed instantly.

**Files Modified:**

- `ahk_gui_pyqt.py`
- `md/RECENT.md`

## 2026-07-19 07:58 - Monitor Boundary-Aware Coordinates & Submenu Flipping

**What We Accomplished:**

- Switched menu positioning to use screen coordinates (`CoordMode "Mouse", "Screen"`) to prevent offsets relative to non-maximized active window contexts.
- Implemented multi-monitor work area detection: queries bounds for the monitor where the cursor resides to keep menus aligned with desktop boundaries.
- Added boundary flipping/clamping: main menu bounds stay completely on-screen. If a cascading submenu exceeds the right edge of the monitor, it flips to open on the left side of the parent menu. Submenus are vertically aligned to fit within screen limits.

**Files Modified:**

- `ahk_gui_pyqt.py`
- `md/RECENT.md`

## 2026-07-19 07:55 - Submenu Hover Auto-Expansion & Bounds Safety Checks

- `ahk_gui_pyqt.py`
- `md/RECENT.md`

## 2026-07-19 07:37 - Window Safety Try-Catches & Parent Trigger Bypass

- `ahk_gui_pyqt.py`
- `md/RECENT.md`

## 2026-07-19 07:24 - Side-by-Side Hierarchical Submenus & Debounced Mouse Position Verification

- `ahk_gui_pyqt.py`
- `md/RECENT.md`

## 2026-07-19 07:19 - Global Callback Proxy for Hover Timer

- `ahk_gui_pyqt.py`
- `md/RECENT.md`

## 2026-07-19 07:16 - Hover Submenu Auto-Expansion, Dynamic Width Auto-Sizing & Transition Protection

- `ahk_gui_pyqt.py`
- `md/RECENT.md`

## 2026-07-19 07:14 - Classic High-Fidelity Menu Styling & Atomic Stack Pop Fix

- `ahk_gui_pyqt.py`
- `md/RECENT.md`

## 2026-07-19 07:13 - Native Menu Compaction & GUI Window Try-Catch Safety Fixes

- `ahk_gui_pyqt.py`
- `md/RECENT.md`

## 2026-07-19 07:11 - Light UI Styling & Asynchronous GUI Stack Memory Crash Fix

- `ahk_gui_pyqt.py`
- `md/RECENT.md`

## 2026-07-19 07:08 - Custom Selection Menu GUI with Font Family & Size Settings

**What We Accomplished:**

- Replaced native AHK `Menu()` objects with a customizable custom GUI menu class (`CustomMenu` & `CustomMenuGUI`).
- Resolved AHK v2 invalid callback function error by implementing global proxy callback functions (`CustomMenuGUI_KeyDown`, `CustomMenuGUI_MouseMove`, and `CustomMenuGUI_Activate`) to wrap and call static method handlers with correct context/parameters.
- Implemented robust, highly responsive mouse-hover highlighting, arrow-key navigation (Esc to close, Left Arrow to go Back, Right/Enter to select), and auto-closing when the menu window loses focus.
- Added **Selection Menu Font** and **Selection Menu Font Size** fields to the Settings dialog in the Python PyQt application.
- Integrated selection menu settings loading/saving via `ahk_shortcuts.json` under `selection_menu_font_family` and `selection_menu_font_size` keys.
- Updated compiler logic in `ahk_gui_pyqt.py` to write these settings into the script preamble and compile selection menus to instantiate `CustomMenu` objects instead of standard AHK `Menu` objects.
- Updated documentation files `md/SELECTION_MENU.md` and `md/FEATURES.md`.

**Files Modified:**

- `ahk_gui_pyqt.py`
- `md/FEATURES.md`
- `md/SELECTION_MENU.md`
- `md/RECENT.md`

## 2026-07-19 06:35 - Existing File Explorer New Tab Navigation for Folder Tag

**What We Accomplished:**

- Modified folder-opening logic in selection menus (`[folder:...]` tag). Instead of opening a new File Explorer window using a direct `Run` call, it now delegates to a new helper function `OpenFolderInTab(path)`.
- Implemented `OpenFolderInTab(path)` in the generated AHK script. If an active Windows Explorer window exists, it brings it to the foreground, opens a new tab (`Ctrl+T`), focuses the address bar (`Ctrl+L`), and pastes the folder path, navigating to it smoothly. If no Explorer window is open, it falls back to launching a new Explorer window.
- Updated documentation files `md/SELECTION_MENU.md` and `md/FEATURES.md` to reflect the new tab-oriented navigation behavior.

**Files Modified:**

- `ahk_gui_pyqt.py`
- `md/FEATURES.md`
- `md/SELECTION_MENU.md`
- `md/RECENT.md`

## 2026-07-19 06:12 - Advanced Selection Menu and Hotkey Triggers for Text Shortcuts

**What We Accomplished:**

- Added support for hotkey triggers (e.g. `^d` or `Ctrl & d`) in the text shortcuts category. The generator now correctly distinguishes hotkeys from hotstrings and compiles them appropriately using `{trigger}::` instead of `:X:{trigger}::`.
- Implemented an advanced hierarchical submenu compiler for selection menus. When "Show multi-line text as a selection menu" is checked, the generator parses the replacement text using a leading-dash syntax to build nested submenus (up to 5 levels).
- Integrated modular bracket-based option parsing. Menu items can specify `[name:Display Name]`, `[text:Text to paste]`, and `[folder:Folder path to open in Explorer]`. Defaulting logic and modular extensibility are fully supported.
- Provided a clear usage example in `example.txt` and added a preconfigured advanced Ctrl+D menu entry in `ahk_shortcuts.json`.
- Created a new documentation file `md/SELECTION_MENU.md` detailing the new menu compilation features, and updated the behavior notes in `dev.md`.

**Files Modified:**

- `ahk_gui_pyqt.py`
- `ahk_shortcuts.json`
- `dev.md`
- `example.txt`
- `md/FEATURES.md`
- `md/RECENT.md`
- `md/SELECTION_MENU.md`

## 2026-06-26 19:30 - Launcher Shortcut Type & Terminal Hide Toggle

**What We Accomplished:**

- Introduced a new "Launcher Shortcut" type which allows users to directly map hotkeys to python scripts, shell scripts, applications, and files without writing raw AutoHotkey code.
- Added support for specifying target paths (with browse buttons) and arguments.
- Added a "Hide Terminal Window" checkbox/toggle for the Launcher Shortcut dialog.
- Configured dynamic AHK code generation for Launcher Shortcuts:
  - If the path is a Python file (`.py`, `.pyw`), it prepends `pythonw.exe` (hidden) or `python.exe` (visible) and correctly handles command-line arguments.
  - If the path is a PowerShell file (`.ps1`), it prepends `powershell.exe -WindowStyle Hidden` (hidden) or `powershell.exe -NoExit` (visible).
  - For other files/applications, it runs them directly, applying the `"Hide"` window option if requested.
- Integrated the new type into the GUI main list, add menu, database JSON serialization/deserialization, search, category color/grouping support, and duplication/removal operations.
- Fixed an UnboundLocalError during dialog confirmation validation in `accept_dialog` by separating the dictionary creation logic for the File and Launcher shortcut types.

**Files Modified:**

- `ahk_gui_pyqt.py`
- `md/RECENT.md`
- `md/FEATURES.md`

## 2026-06-13 20:19 - match_foreground toggle for context shortcuts

**What We Accomplished:**

- Added "Match any foreground window (not just focused)" checkbox to the context shortcut edit dialog, shown below the Enabled toggle.
- New field `match_foreground` (bool, default `false`) stored in `context_shortcuts` JSON entries.
- When disabled (default): behaviour unchanged — `#HotIf` guard checks active window `"A"`.
- When enabled: no `#HotIf` guard is emitted. Instead a finder function `Is<Name>Context()` loops `WinGetList()` and returns the first matching `hwnd` (or `0`). The hotkey body calls the finder, runs `WinActivate(hwnd)` + `Sleep(100)`, then executes the action. Outer `{…}` braces are stripped from the action before inlining so no double-block is generated.

**Files Modified:**

- `ahk_gui_pyqt.py`

## 2026-06-10 12:00 - Documentation bootstrap

**What We Accomplished:**

- Created project-specific documentation structure for easier AI handoff.
- Added `dev.md` with project architecture, run instructions, and generation flow.
- Added `md/RECENT.md`, `md/FEATURES.md`, `md/PROBLEMS_AND_FIXES.md`, `md/UI_UX.md`, and `md/KEYBOARD_SHORTCUTS.md`.

**Files Modified:**

- `dev.md`
- `md/RECENT.md`
- `md/FEATURES.md`
- `md/PROBLEMS_AND_FIXES.md`
- `md/UI_UX.md`
- `md/KEYBOARD_SHORTCUTS.md`

**Known Issues:**

- Shortcut builder special-key sizing has had layout quirks during selection state changes.
- Documentation currently reflects the codebase as of this session; future feature additions should update the docs.

**Next Session:**

- Keep `dev.md` and `md/FEATURES.md` in sync with any new shortcut types or generator changes.

## 2026-06-10 17:10 - Exclusion rule list assignment bugfix

**What We Accomplished:**

- Fixed bug where newly added exclusion rules defaulted to the text shortcuts list.
- Implemented robust database migration logic to move misplaced exclusion rules and context shortcuts from `text_shortcuts` back to their correct sections in the JSON database on startup.
- Documented the bug details and resolution steps in `md/PROBLEMS_AND_FIXES.md`.

**Files Modified:**

- `ahk_gui_pyqt.py`
- `md/PROBLEMS_AND_FIXES.md`
- `md/RECENT.md`

## 2026-06-10 18:48 - Per-field enable/disable toggles for context fields

**What We Accomplished:**

- Replaced single "Enable context filter" checkbox with per-field checkboxes for Window Title, Process Name, and Window Class in Context Shortcuts, Exclusion Rules, and Background Scripts dialogs.
- Each field's checkbox is its label — unchecking grays out the field and the generator ignores that field's value entirely.
- Data model uses `window_title_enabled`, `process_name_enabled`, `window_class_enabled` booleans (default `true`).
- Generator masks disabled fields to empty string before passing to `build_condition_clause` / `append_context_checker` / startup context logic.
- Removed now-redundant `context_filter_enabled` single-toggle field from all code paths.

**Files Modified:**

- `ahk_gui_pyqt.py`

## 2026-06-10 18:16 - Background scripts: context mode (active in / inactive in)

**What We Accomplished:**

- Added `context_mode`, `window_title`, `process_name`, `window_class` fields to background scripts.
- Dialog left panel now shows these fields for startup type with a mode combobox: "No context / Active in / Inactive in".
- Generator wraps startup script code with `#HotIf IsStartup<Name>Context()` (active) or `#HotIf !IsStartup<Name>Context()` (inactive) when fields are filled. Uses same `append_context_checker` as context shortcuts.
- Function name is sanitized with `re.sub(r'[^a-zA-Z0-9]', '', name)` to avoid invalid AHK identifiers.
- Display shows `🚀 ✅[proc]` or `🚀 🚫[proc]` in the list when context mode is set.
- Patched Macro Recorder JSON directly: `context_mode: inactive`, `process_name: chrome.exe` so ^r and ^e don't fire in Chrome.

**Files Modified:**

- `ahk_gui_pyqt.py`
- `ahk_shortcuts.json`

## 2026-06-10 17:49 - Per-hotkey exclusion: excluded_hotkeys field added to exclusion rules

**What We Accomplished:**

- Added `excluded_hotkeys` field to exclusion rules (one hotkey per line, e.g. `^r`, `^s`). Leave blank to exclude ALL shortcuts in matching app.
- Updated exclusion rule dialog: right panel now shows a text area for entering excluded hotkeys instead of a static info label.
- Rewrote script shortcuts generator: each shortcut only gets `#HotIf !IsShortcutExcluded()` guard if it matches an exclusion rule's hotkey list (or if any rule has blank hotkeys = exclude all).
- Updated context shortcuts generator same way: `#HotIf` drops `&& !IsShortcutExcluded()` unless the hotkey needs it.
- Updated exclusion rule display to show `🚫 [process | hotkeys]` in the list.
- Fixed existing Chrome exclusion rule JSON: cleared `window_title` ("vlr"), added `excluded_hotkeys: ""` so all shortcuts are excluded in Chrome.

**Files Modified:**

- `ahk_gui_pyqt.py`
- `ahk_shortcuts.json`

## 2026-06-10 17:42 - Historical exclusion behavior (superseded 2026-09-29)

**What We Accomplished:**

- Removed `#HotIf !IsShortcutExcluded()` wrapper from text shortcuts and file shortcuts sections — exclusion only applies to script shortcuts and context shortcuts, not text/file hotstrings.
- Fixed exclusion rule JSON data: cleared `window_title` ("vlr") from the Chrome rule so the rule now excludes Chrome based on process name alone, regardless of active tab title.

**Files Modified:**

- `ahk_gui_pyqt.py`
- `ahk_shortcuts.json`

**Next Session:**

- Re-run the GUI, click Generate AHK, then test that AHK shortcuts are suppressed in Chrome but text hotstrings still fire.

## 2026-06-10 17:20 - Exclusion rules variable warning fix & path relocation

**What We Accomplished:**

- Fixed AHK v2 variable warnings by dynamically initializing `processName`, `windowTitle`, and `windowClass` in `IsShortcutExcluded()` based on active exclusion filters.
- Relocated generated AHK output path from the hardcoded folder to the local workspace folder.
- Updated documentation `dev.md` to reflect the new location of `generated_shortcuts.ahk`.

**Files Modified:**

- `ahk_gui_pyqt.py`
- `dev.md`
- `md/PROBLEMS_AND_FIXES.md`
- `md/RECENT.md`




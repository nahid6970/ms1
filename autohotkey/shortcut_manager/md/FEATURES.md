# Feature Specifications

## Run as Admin (UAC Elevation)

**Status:** Complete

**Description:** Per-shortcut toggle that causes the action to run with administrator privileges. Uses a separate persistent elevated AHK instance instead of per-keypress UAC prompts.

**Applies to:** Script Shortcuts, Launcher Shortcuts

**How it works:**

- Shortcuts marked `run_as_admin: true` are collected into `generated_shortcuts_admin.ahk` instead of the main `generated_shortcuts.ahk`.
- `generated_shortcuts_admin.ahk` self-elevates once on startup (`if !A_IsAdmin { Run '*RunAs ...' ; ExitApp }`), then stays resident as an elevated AHK process.
- `ahk_v2.ahk` (main script) auto-launches this admin instance on reload via `Run '*RunAs ...'`.
- **One UAC prompt per session** — not per keypress. Shortcuts receive the active window context correctly because the process is already elevated and resident.
- If no admin shortcuts exist, `generated_shortcuts_admin.ahk` is deleted on Generate AHK to avoid stale hotkeys.
- Old `ahk_elv_*.ahk` companion files from the previous approach are cleaned up on every generate.

**UI:**

- Checkbox `🛡 Run as Admin (UAC elevation)` in Add/Edit dialog (orange, below Favourite).
- Stored as `"run_as_admin": true/false` in `ahk_shortcuts.json`.
- 🛡 icon shown before the shortcut name in the list for any admin-flagged shortcut.
- Status bar shows both filenames + count when admin shortcuts exist.

**Files Involved:**

- `ahk_gui_pyqt.py`
- `generated_shortcuts_admin.ahk` (generated output)
- `C:\@delta\ms1\ahk_v2.ahk` (auto-launches the admin instance)

## Visual Shortcut Builder

**Status:** Complete

**Description:** Lets the user build hotkeys visually instead of typing raw AHK prefix syntax.

**Implementation:**

- Supports Ctrl, Alt, Shift, Win
- Supports left/right-specific modifiers
- Supports keyboard rows, navigation cluster, numpad, and generic modifier strip

**Files Involved:**

- `ahk_gui_pyqt.py`

**Usage:**

- Click the keyboard icon next to a hotkey field.
- Select modifiers and a main key.
- Apply the generated hotkey string.

## Script Shortcuts

**Status:** Complete

**Description:** Global hotkeys that run AutoHotkey v2 code.

**Implementation:**

- Stored in `script_shortcuts`
- Supports single-line and multi-line action code
- Multi-line code is wrapped in a block when generated

**Files Involved:**

- `ahk_gui_pyqt.py`
- `ahk_shortcuts.json`

## Launcher Shortcuts

**Status:** Complete

**Description:** Hotkeys that run any script, app, or file directly without writing raw AutoHotkey code. Supports toggling the terminal window visibility.

**Implementation:**

- Stored in `launcher_shortcuts`
- Target path input with file browse dialog
- Supports optional command line arguments
- "Hide Terminal Window" toggle (boolean, `hide_terminal`); applies to script/console launchers, while direct GUI executables stay visible
- Generates `Run()` statements:
  - `.py`/`.pyw` files execute via `pythonw.exe` (hidden) or `python.exe` (shown)
  - `.ps1` files execute via `powershell.exe -WindowStyle Hidden` (hidden) or `powershell.exe -NoExit` (shown)
  - `.bat`/`.cmd` files run through `cmd.exe`; the console window is hidden or kept open according to the toggle
  - Direct executables and files run without hiding their main window, so GUI apps remain visible. When hiding is enabled for an `.exe`, it is started without creating a console window.

**Usage:**

- Select Launcher Shortcut from the ADD menu.
- Browse to the target script or application.
- Toggle terminal window hide/show using the checkbox.
- Set a hotkey and category.
- Generate and run the AHK script.

## External App

**Status:** Complete

**Description:** Displays keyboard shortcut cheat sheets for other applications. These are reference entries only and do not register hotkeys or produce AHK code.

**Implementation:**

- Stored in `external_app_shortcuts`
- Each entry has a name, optional process name, category, description, and multiline `shortcuts_text` (`Hotkey | Description` per line)
- Entries appear in the searchable **External App** section and can be added, edited, duplicated, enabled, or removed from the ADD menu and list context actions.

**Usage:**

- Select **External App** from the ADD menu.
- Enter one hotkey and description per line, separated with `|` (or ` - `).

## Context Shortcuts

**Status:** Complete

**Description:** Hotkeys that only activate in matching windows, with an optional mode to find and focus any open matching window.

**Implementation:**

- Stored in `context_shortcuts`
- Matches by window title, process name, and window class
- Supports comma-separated values for each field
- `match_foreground` (bool, default `false`):
  - `false`: generates `#HotIf Is<Name>Context()` guard that checks the active window `"A"` — shortcut only fires when the matching window is already focused.
  - `true`: emits a global hotkey (no `#HotIf`). The generated `Is<Name>Context()` function iterates `WinGetList()` and returns the first matching `hwnd`. The hotkey body activates that window (`WinActivate(hwnd)` + `Sleep(100)`) then runs the action.

**Usage:**

- Add a context shortcut and fill in one or more context fields.
- Enable "Match any foreground window" to have the shortcut find and focus the window even if it is not currently active.
- Generate the script and run it under AutoHotkey v2.

## Exclusion Rules

**Status:** Complete

**Description:** Prevents AHK shortcuts from firing in specific apps/windows.

**Implementation:**

- Stored in `exclusion_rules`
- Generates `IsShortcutExcluded()` function using `WinGetProcessName`, `WinGetTitle`, `WinGetClass`
- `excluded_hotkeys` field (one per line): if filled, only matching hotkeys are guarded; if blank, all shortcuts are guarded
- Applies to script, launcher, context, text-hotkey, key-remap, and background-script hotkeys. Blank rules also guard typed text and file shortcuts.
- A typed text or file trigger is only affected by a blank exclusion rule because it has no hotkey to compare against a specific excluded key.
- The generator emits `#HotIf !IsShortcutExcluded()` only where a shortcut needs the exclusion guard.

**Usage:**

- Add an exclusion rule, set process/title/class to match the app.
- Optionally enter specific hotkeys to exclude (e.g. `^r`). Leave blank to exclude all.
- Regenerate the script.

## Text Shortcuts

**Status:** Complete

**Description:** Hotstrings or hotkeys that expand text snippets or display an interactive selection menu/submenu structure.

**Implementation:**

- Stored in `text_shortcuts`
- Automatically detects if the trigger is a hotkey (e.g., starts with modifier chars like `^`, `!`, `+`, `#` or contains ` & `) or a hotstring, compiling as a hotkey (`trigger::`) or hotstring (`:X:trigger::`) dynamically.
- When "Show multi-line text as a selection menu" is checked, parses the replacement text to generate interactive hierarchically nested menus (up to 5 levels) in AutoHotkey v2 using leading-dash syntax.
- Renders using either a custom, high-performance GUI wrapper (`CustomMenu`/`CustomMenuGUI`) supporting full typography customization (font size and font family adjustable via the editor's Settings dialog), or standard Windows native context menus (`Menu` objects) via a toggle in the Settings dialog.
- Supports side-by-side cascading submenus (opens to the right of parent menu window by default) when using the custom GUI wrapper.
- Supports hover-to-expand behavior with 400ms debouncing and mouse-position verification to avoid accidental opening.
- Supports boundary-aware positioning (flips left if a submenu exceeds the right edge of the monitor, and clamps vertically within multi-monitor work areas).
- Supports backtracking navigation (hovering back onto a parent menu automatically closes/destroys active submenus down the stack and reactivates the parent menu window).
- Supports reliable global deactivation (monitors `WM_ACTIVATE` script-wide, closing all menus if focus shifts outside the active menu stack).
- Supports smooth keyboard arrow-key navigation (Esc to close, Left Arrow to go Back, Right/Enter to select).
- Supports modular option tags enclosed in brackets: `[name:Display Label]`, `[text:Text to paste]`, `[folder:Folder path to open in Explorer]`, and `[cmd:Shell command]` (configurable via `[shell:]` and `[show:]`).
- Uses standard AutoHotkey `Paste(...)` (or other selected delivery modes) for text insertion, and `OpenFolderInTab(...)` for opening folders (opening in a new tab if an existing Explorer window is present).
- **External source file support**: an optional `source_file` field (absolute path to a `.txt`/`.md`/etc. file) can be set in the edit dialog. The file content is auto-loaded into the replacement preview (read-only) and re-read fresh on every **Generate AHK**, so the user can edit the text in Notepad++ and regenerate without copy-pasting into the GUI. Missing files fall back to the last-saved text with a warning. File-backed shortcuts display a 📄 icon in the list.
- **Modify Markdown menu action**: text shortcuts can enable `show_modify_md` to append **Modify md File** to the generated selection menu. For linked `.md`/`.markdown` files, the action opens the file in Notepad++.

## File Shortcuts

**Status:** Complete

**Description:** Hotstrings that paste file paths or drop files.

**Implementation:**

- Stored in `file_shortcuts`
- Uses `PasteFile(...)`

## Background Scripts

**Status:** Complete

**Description:** Auto-executed code that runs when the generated AHK script starts. Supports optional context filtering.

**Implementation:**

- Stored in `startup_scripts`
- Emitted near the top of the generated file
- Optional fields: `context_mode` (`none` / `active` / `inactive`), `window_title`, `process_name`, `window_class`
- When context fields are set, code is wrapped with `#HotIf IsStartup<Name>Context()` (active) or `#HotIf !IsStartup<Name>Context()` (inactive)
- This allows inline hotkey definitions inside a startup script to be suppressed in specific apps

**Usage:**

- Set "Inactive in" + process name to stop a background script's hotkeys from firing in a conflicting app.
- Leave context mode as "No context" for scripts with no hotkeys (timers, hooks, globals).

## Favourites Bookmark Feature

**Status:** Complete

**Description:** Bookmark shortcuts of any type for quick access in a dedicated category.

**Implementation:**

- Shortcuts of any category can be favourited using the "⭐ Favourite" checkbox in the Add/Edit dialog.
- Favourited items display a ⭐ icon before their name in the editor.
- A collapsible "⭐ Favourites" category appears at the very top of the editor layout to aggregate and display all bookmarked shortcuts across all sections.
- Keyboard icons (⌨) and names are vertically aligned cleanly in the Favourites section using a fixed key column width and display-width-aware truncation (emoji/CJK count as double-width) so no key ever overflows the column.
- Favourites rows use a uniform main line — status, plain key (hotkey/trigger/type label), ⌨ icon, then ⭐ name + info — regardless of shortcut type.
- Window-context rules (window title / process / class / exclude hotkeys / startup context mode) render as dim `▸` sub-lines **below the name**, one rule per line, instead of being crammed into the key cell.

## Search and Organization

**Status:** Complete

**Description:** Filters shortcuts by name, hotkey, trigger, description, category, and context fields.

**Implementation:**

- Search box filters all shortcut lists. Empty sections are automatically collapsed/hidden if they contain no search results.
- Category grouping can be toggled on/off.
- Category colors are editable.



# AI Context: 5018_cell Spreadsheet Application

**Purpose:** This single comprehensive reference file enables web-based AI agents to understand the ENTIRE project architecture, feature mapping, diagnostic approaches, and system invariants without reading any other documentation.

---

## Tech Stack

| Category | Technology | Version | Purpose |
|----------|-----------|---------|---------|
| **Backend** | Python Flask | 3.1.3 | API server, JSON persistence |
| **Frontend** | Vanilla JavaScript | ES6+ | ~11k+ lines, core logic engine |
| **UI Framework** | HTML5 + CSS3 | - | No external frameworks |
| **Markdown Rendering** | Custom Parser | - | `static/markdown_parser.js` |
| **Standard Markdown** | marked.js | 12 | Optional per-cell CommonMark/GFM |
| **Math Rendering** | KaTeX | 0.16.9 | LaTeX equations in cells |
| **PDF Generation** | jsPDF + html2canvas | 2.5.1 / 1.4.1 | Visual cell export |
| **Image Storage** | Convex Cloud | - | Browser fetch API |
| **Font System** | Vrinda, JetBrains Mono | - | Bengali + Code support |

---

## Project Structure

```
5018_cell/
├── app.py                      # Flask backend (API routes, JSON I/O, AI endpoints)
├── export_static.py            # Standalone HTML generator
├── requirements.txt            # Python dependencies (Flask==3.1.3)
├── data.json                   # Sheets content (symlinked to C:\@delta\db\5018_cell\data.json)
├── custom_syntaxes.json        # User-defined color markers
├── quick_texts.json            # Reusable text snippets
├── syntax_replace_pins.json    # Find/replace patterns
│
├── templates/
│   └── index.html              # Main UI shell, modals, dialogs
│
├── static/
│   ├── script.js               # Core logic (~11k lines) - rendering, state, parsing
│   ├── style.css               # Application styling, themes
│   ├── markdown_parser.js      # Shared markdown parser (app + export)
│   ├── recent_edits.js         # Bookmark/history management
│   ├── temp_notepad.js         # Temporary notepad feature
│   ├── convex_image_uploads.js # Image upload to Convex storage
│   ├── app_icon.png            # App icon
│   └── favicon.svg             # Favicon
│
└── md/                         # Documentation (reorganized)
    ├── README.md               # Documentation index
    ├── core/                   # Current architecture truth
    │   ├── AI_CONTEXT.md       # ← THIS FILE (single source for AI)
    │   ├── ARCHITECTURE.md     # System design, data flow
    │   ├── FEATURES.md         # Feature catalog with file mapping
    │   └── UI_UX.md            # User interface patterns
    ├── changelog/              # Historical development
    │   ├── RECENT.md           # Last 5 sessions (session continuity)
    │   └── DEV.md              # Complete development log
    └── incidents/              # Problem resolution history
        └── PROBLEMS_AND_FIXES.md  # Bug fixes and root causes
```

---

## Feature → File Mapping

This table maps every major feature to its implementation files. Use this to locate code when investigating or modifying features.

| Feature | Primary File | Supporting Files | Description |
|---------|-------------|------------------|-------------|
| **Markdown Rendering** | `static/markdown_parser.js` | `static/script.js` (applyMarkdownFormatting) | Shared parser: `**bold**`, `@@color@@`, `{fg:red}`, etc. |
| **Standard Markdown Mode** | `static/script.js` (toggleCellStandardMarkdown) | `templates/index.html` (marked.js CDN) | Per-cell CommonMark/GFM via marked.js |
| **Edit Mode (WYSIWYG)** | `static/script.js` (handlePreviewMouseDown, contentEditable) | `static/style.css` (.markdown-preview.editing) | ContentEditable with visible syntax markers |
| **F3 Quick Formatter** | `static/script.js` (showQuickFormatter) | `templates/index.html` (#quickFormatterMenu) | Syntax shortcuts: bold, color, link, image |
| **F3 Outside-Edit Selection** | `static/script.js` (F3 keydown handler) | - | Hold F3 400ms to format hovered word |
| **Cell Context Menu** | `templates/index.html` (#cellContextMenu) | `static/script.js` (showCellContextMenu) | Right-click: bold, italic, center, merge, colors |
| **KaTeX Math** | `templates/index.html` (KaTeX CDN) | `static/markdown_parser.js` (inline/display mode) | `\(...\)` inline, `$$...$$` display |
| **Custom Color Syntaxes** | `custom_syntaxes.json` | `static/script.js` (applyCustomColorSyntaxes) | User-defined markers with fg/bg colors |
| **Image Uploads (Convex)** | `static/convex_image_uploads.js` | `templates/index.html` (#imageUploadModal) | Drag-drop, history, copy link, delete |
| **Inline Images** | `static/markdown_parser.js` (image regex) | `static/style.css` (.md-image) | `![alt](url)` or `![alt;width;height](url)` |
| **AI Cell Instructions** | `templates/index.html` (✦ sparkle button) | `static/script.js` (Gemini API, voice input) | Per-cell AI updates via Gemini Flash |
| **CLI Cell Proposals** | `app.py` (/ai/cell/.../proposal) | `static/script.js` (pollCellAiProposals) | Review CLI edits before applying |
| **Pipe Tables** | `static/markdown_parser.js` (parseGridTable) | `static/style.css` (.md-table) | `\|Header\|...\|` with colspan/rowspan |
| **Table Rowspan** | `static/markdown_parser.js` (^^ syntax) | - | `^^` repeats cell above in table |
| **Separators** | `static/markdown_parser.js` (--Separator--) | `static/style.css` (.md-separator) | `--text--` horizontal divider |
| **Sub-Sheet Navigation** | `static/script.js` (toggleSubSheetDropdown) | `templates/index.html` (#subSheetDropdown) | Hierarchical sheet organization |
| **Sidebar Tree View** | `static/script.js` (renderSidebarTree) | `templates/index.html` (#sidebar) | Category-based sheet browser |
| **Recent Edits Bookmark** | `static/recent_edits.js` | `templates/index.html` (#lastEditedPopup) | Cell bookmark history (F2 or 🕒) |
| **Temporary Notepad** | `static/temp_notepad.js` | `templates/index.html` (#tempNotepadPopup) | Quick notes (📝 button) |
| **Search (Voice)** | `static/script.js` (toggleVoiceSearch) | `templates/index.html` (#voiceSearchBtn) | English/Bengali speech recognition |
| **Multi-Cursor Edit** | `static/script.js` (Ctrl+Alt+Arrow) | - | Vertical multi-line cursor |
| **Line Swap** | `static/script.js` (F9 keydown) | - | Swap current/selected word with next |
| **Find & Replace Syntax** | `static/script.js` (F4 keydown) | `templates/index.html` (#textReplacerFormatterMenu) | Pattern-based syntax conversion |
| **Find & Replace Text** | `static/script.js` (Ctrl+H keydown) | `templates/index.html` (#findReplaceTextMenu) | Literal text search/replace |
| **Sort Lines** | `static/script.js` (F6/F7 keydown) | - | Alphabetical or Bengali date sort |
| **Cell Merge/Unmerge** | `static/script.js` (mergeCells, unmergeCell) | `app.py` (mergedCells dict) | Span cells with hidden markers |
| **Single Row View** | `static/script.js` (Ctrl+D keydown) | - | Focus mode for one row |
| **Static HTML Export** | `export_static.py` | - | Standalone HTML with embedded JS/CSS |
| **PDF Export (Cell)** | `static/script.js` (exportCellToPDF) | jsPDF + html2canvas | Visual capture to PDF |

---

## Entry Points (Where Major Flows Start)

### Backend Routes (app.py)
| Route | Method | Purpose |
|-------|--------|---------|
| `/` | GET | Serve index.html |
| `/api/data` | GET | Load all sheets and metadata |
| `/api/data` | POST | Save sheets (triggers export_static.py) |
| `/api/active-sheet` | POST | Save active sheet index |
| `/api/sheets` | POST | Add new sheet |
| `/api/sheets/<int:index>` | DELETE | Delete sheet |
| `/api/sheets/<int:index>/rename` | POST | Rename sheet |
| `/api/columns` | POST | Add column |
| `/api/columns/<int:sheet>/<int:col>` | DELETE | Delete column |
| `/api/rows` | POST | Add row(s) |
| `/api/rows/<int:sheet>/<int:row>` | DELETE | Delete row |
| `/api/custom-syntaxes` | GET/POST | Load/save custom color syntaxes |
| `/api/quick-texts` | GET/POST | Load/save quick text snippets |
| `/api/syntax-replace-pins` | GET/POST | Load/save find/replace patterns |
| `/api/settings` | GET/POST | Load/save user settings |
| `/ai/syntaxes` | GET | Return syntax reference for AI agents |
| `/ai/schema` | GET | Return sheet structure for AI agents |
| `/ai/sheet/<sheet_id>` | GET | Get sheet data (by array or custom index) |
| `/ai/cell/<sheet>/<row>/<col>` | GET/POST | Get/set cell value |
| `/ai/cell/<sheet>/<row>/<col>/proposal` | POST | Submit cell edit for review |
| `/ai/sheet/<sheet>/proposal` | POST | Submit batch edits for review |
| `/ai/proposals` | GET | List pending proposals |
| `/ai/proposals/<id>` | GET | Get proposal details |
| `/ai/proposals/<id>/approve` | POST | Approve and apply proposal |
| `/ai/proposals/<id>/reject` | POST | Reject proposal |

### Frontend Initialization (static/script.js)
| Function | When Called | Purpose |
|----------|-------------|---------|
| `window.onload` → `initializeApp()` | Page load | Initialize app, load data, set up handlers |
| `loadData()` | Page load, after save | Fetch `/api/data`, populate `tableData` |
| `renderTable()` | After loadData, on sheet switch | Render current sheet to DOM |
| `switchSheet(index)` | User clicks sheet/sub-sheet | Change active sheet, save state |
| `saveData()` | Cell edit, row/col add/delete | POST to `/api/data` |
| `handleKeyboardShortcuts()` | Global keydown | Route F1-F9, Ctrl+, Alt+ shortcuts |

### Modal/Dialog Triggers
| UI Element | Event | Handler |
|------------|-------|---------|
| ☰ Menu Button | Click | `toggleSidebar()` |
| ⋮ Sub-Sheet Dropdown | Click | `toggleSubSheetDropdown()` |
| 🕒 Bookmark Button | Click | `toggleLastEditedPopup()` |
| 📝 Notepad Button | Click | `toggleTempNotepad()` |
| ⚙️ Settings Button | Click | `openSettings()` |
| Cell Right-Click | contextmenu | `showCellContextMenu()` |
| Cell Click (Visual Mode) | mousedown | `handlePreviewMouseDown()` → edit mode |
| F3 (in edit) | keydown | `showQuickFormatter()` |
| F3 (outside edit, hold 400ms) | keydown | Select word → `showQuickFormatter()` |
| F4 | keydown | `showTextReplacerMenu()` |
| Ctrl+H | keydown | `showFindReplaceTextMenu()` |

---

## Diagnostic Commands

Use these CLI commands to investigate subsystems:

### Inspect Data Structure
```bash
# View sheets, rows, columns
python -c "import json; print(json.dumps(json.load(open('data.json')), indent=2)[:500])"

# Count sheets
python -c "import json; print(f\"Sheets: {len(json.load(open('data.json'))['sheets'])}\")"

# View custom syntaxes
python -c "import json; print(json.dumps(json.load(open('custom_syntaxes.json')), indent=2))"
```

### Test Flask Backend
```bash
# Start Flask dev server
python app.py

# Test data endpoint
curl http://localhost:5000/api/data | python -m json.tool | head -n 50

# Test AI syntax endpoint
curl http://localhost:5000/ai/syntaxes | python -m json.tool | head -n 30
```

### Validate JavaScript
```bash
# Check syntax (requires Node.js)
node --check static/script.js
node --check static/markdown_parser.js
node --check static/convex_image_uploads.js
```

### Validate Python
```bash
# Check syntax
python -m py_compile app.py
python -m py_compile export_static.py
```

### Export Static HTML
```bash
# Generate standalone HTML
python export_static.py

# Verify export
ls -lh "C:\@delta\output\5018_output\cell_data_viewer.html"
```

### Search Codebase
```bash
# Find all TODO comments
grep -r "TODO" --include="*.js" --include="*.py" .

# Find function definitions in script.js
grep -n "^function " static/script.js | head -n 20

# Find API route handlers in app.py
grep -n "@app.route" app.py
```

---

## 'Where Is?' Quick Reference

Common questions about file/feature locations:

| Question | Answer |
|----------|--------|
| **Where is the markdown parser?** | `static/markdown_parser.js` (shared by app and export) |
| **Where is bold/italic rendering?** | `markdown_parser.js` → `applyInlineMarkdownFormatting()` |
| **Where is table parsing?** | `markdown_parser.js` → `parseGridTable()` |
| **Where is KaTeX rendering?** | `templates/index.html` (CDN), `markdown_parser.js` (inline/display regex) |
| **Where is the edit mode handler?** | `static/script.js` → `handlePreviewMouseDown()`, blur handler |
| **Where is F3 formatter logic?** | `static/script.js` → `showQuickFormatter()`, `applyQuickFormat()` |
| **Where is cell context menu?** | `templates/index.html` (#cellContextMenu), `script.js` (handlers) |
| **Where is AI cell update?** | `templates/index.html` (✦ button), `script.js` (updateCellWithAi) |
| **Where is CLI proposal review?** | `app.py` (/ai/cell/.../proposal), `script.js` (pollCellAiProposals) |
| **Where is image upload?** | `static/convex_image_uploads.js`, `templates/index.html` (#imageUploadModal) |
| **Where is sub-sheet dropdown?** | `static/script.js` → `toggleSubSheetDropdown()`, `renderSubSheetDropdown()` |
| **Where is the sidebar tree?** | `static/script.js` → `renderSidebarTree()` |
| **Where is voice search?** | `static/script.js` → `toggleVoiceSearch()` |
| **Where is multi-cursor?** | `static/script.js` → Ctrl+Alt+Arrow handler |
| **Where is line swap (F9)?** | `static/script.js` → F9 keydown handler |
| **Where is find/replace?** | `static/script.js` → F4 (syntax), Ctrl+H (text) handlers |
| **Where is cell merge?** | `static/script.js` → `mergeCells()`, `unmergeCell()` |
| **Where is static export?** | `export_static.py` (standalone generator) |
| **Where is data persistence?** | `app.py` → `save_data()`, `atomic_write_json()` |
| **Where are custom syntaxes stored?** | `custom_syntaxes.json`, loaded by `script.js` |
| **Where is the Recent log?** | `md/changelog/RECENT.md` (last 5 sessions) |
| **Where is the Problems log?** | `md/incidents/PROBLEMS_AND_FIXES.md` (bug history) |

---

## Critical Invariants (Never Violate These)

### Data Integrity
1. **Atomic Writes:** All JSON writes MUST use `atomic_write_json()` (temp file + `os.replace()`), never direct `open(..., 'w')`.
2. **Lock Serialization:** Reads/writes to `data.json` and `sheet_active.json` MUST acquire `DATA_LOCK` to prevent race conditions.
3. **Payload Validation:** `POST /api/data` MUST validate `isinstance(data, dict) and isinstance(data.get('sheets'), list)` before writing.
4. **Export Trigger:** `save_data()` MUST call `export_static.py` OUTSIDE the lock to avoid blocking refreshes.

### Parser Consistency
5. **Single Source Parser:** Markdown syntax MUST be added to `static/markdown_parser.js`, NOT duplicated in `script.js` or `export_static.py`.
6. **Shared Functions:** `applyInlineMarkdownFormatting()`, `parseGridTable()`, `checkHasMarkdown()`, `stripMarkdown()` are the canonical implementations.
7. **Export Parity:** `export_static.py` MUST embed `markdown_parser.js` directly, never reimplement parsing logic.

### Edit Mode Behavior
8. **ContentEditable Source:** The underlying `<input>` or `<textarea>` is always the source of truth, NOT the `.markdown-preview` div.
9. **Sync on Change:** Every contentEditable change MUST call `extractRawText()` and update the input, triggering `updateCell()`.
10. **Blur Transition:** On blur, preview MUST switch from `highlightSyntax()` (visible markers) back to `parseMarkdown()` (hidden markers).

### Cell Rendering
11. **Wrap Detection:** If `wrapEnabled || hasMarkdown`, use `<textarea>`; otherwise use `<input>` (except if value contains `\n`, force `<textarea>`).
12. **Height Sync:** `adjustCellHeightForMarkdown()` MUST set both input and preview to `Math.max(scrollHeight1, scrollHeight2) + 5px`.
13. **Standard Markdown Flag:** If `cellStyles[key].standardMarkdown === true`, render with `marked.parse()` instead of custom parser.

### Font System
14. **Vrinda Toggle:** Disabling Vrinda MUST add `.disable-vrinda` class to `#dataTable`, not remove Vrinda from CSS.
15. **Nerd Font Fallback:** JetBrains Mono font stack MUST include `'JetBrainsMono Nerd Font'` fallback for icon glyphs.
16. **Icon Spacing:** Nerd Font icons MUST be followed by a space to prevent text overlap (e.g., ` text` not `text`).

### Keyboard Shortcuts
17. **F3 Context:** F3 behavior depends on focus: edit mode → open formatter; outside edit → select word (hold 400ms for formatter).
18. **Raw Mode Handoff:** Visual-mode shortcuts that need raw text (Ctrl+Shift+D, Select All Matching) MUST call `ensureRawMode()` first.
19. **Capture Phase:** Keyboard handlers MUST use `addEventListener(..., true)` (capture phase) to intercept before contentEditable.

### AI Integration
20. **Proposal Review:** CLI agents MUST use `/ai/cell/.../proposal`, NOT direct `/ai/cell/.../` POST, to queue edits for review.
21. **Stale Check:** Approving a proposal MUST reject if `originalValue` no longer matches the current cell (user edited it).
22. **Memory Ephemeral:** Proposals are stored in `AI_CELL_PROPOSALS` dict (memory), cleared on Flask restart.

---

## Common Gotchas (Things That Commonly Break)

### Markdown Parsing
- **Escaping in Python Strings:** When embedding regex in `export_static.py`, use `\\\\` for a single backslash in the final JS (e.g., `\\\\[` → `\[` in JS).
- **KaTeX Invisible Nodes:** `.katex-mathml` nodes must be skipped when counting preview text offsets (use `shouldSkipPreviewNode()`).
- **Standard Markdown Expected Text:** For `.standard-markdown-preview`, expected text must be generated via `marked.parse()`, not `calculateVisibleToRawMap()`.

### ContentEditable Issues
- **Cursor Drift:** Raw text extraction from contentEditable MUST use `getRenderedTextOffset()` (filters `\u200B`), not raw `textContent`.
- **Paste Handling:** Paste into `<input>` with newlines MUST convert to `<textarea>` via paste handler, not rely on browser auto-convert (which collapses newlines).
- **Scroll Jump:** Edit mode transitions MUST save/restore `scrollTop` with caret screen position anchoring, not just cell-top offset.

### Cell Height Synchronization
- **Fixed Height Bug:** NEVER set `cell.style.height = maxHeight + 'px'` (restricts growth). Use `minHeight` floor only.
- **Font Settling:** Measure `scrollHeight` in a second `requestAnimationFrame` to account for font rendering delays.
- **Wrap Mode:** Textareas in wrap mode MUST auto-resize on `input` event via `autoResizeTextarea()`.

### Data Persistence
- **Refresh During Save:** Users refreshing during save can hit truncated JSON if `open(..., 'w')` is used. Always use `atomic_write_json()`.
- **Symlink Handling:** Resolve symlinks via `os.path.realpath()` before `os.replace()` to update the real target file.
- **Permission Retry:** Windows `os.replace()` can fail with `PermissionError` during concurrent access. Retry 5 times with 50ms delay.

### F3 Quick Formatter
- **Outside-Edit Selection:** Stored F3 span MUST track the actual `<input>` element, not a stale reference (update `f10FormatterAnchor.input` on re-render).
- **Raw vs Visible Offset:** Markdown markers are hidden in preview but visible in raw text. Map offsets via `calculateVisibleToRawMap()`.
- **Word Occurrence:** Duplicate words in a cell MUST be distinguished by occurrence index, not just text match.

### Static Export
- **Markdown Parser Embed:** Embed `static/markdown_parser.js` directly into `export_static.py` output, never copy-paste parsing logic.
- **Custom Syntax Sync:** Export MUST load `custom_syntaxes.json` and apply the same `applyCustomColorSyntaxes()` logic as the app.
- **Image Sizing:** Exported images MUST respect `max-width: 100%` and `max-height: 320px` with `object-fit: contain`.

### Multi-Cursor Editing
- **Row Index:** Read `cell.dataset.row`, NOT `cell.parentElement.dataset.row` (only `<td>` has `data-row`, not `<tr>`).
- **ContentEditable Support:** Ctrl+Alt+Arrow MUST work in both `<textarea>` and `.markdown-preview.editing` (contentEditable).
- **Sync Path:** Multi-cursor edits MUST call `syncMultiCursorValue()` → `updateCell()` → `saveData()` to persist.

### Voice Search
- **Language Toggle:** Right-click voice button to toggle English/Bengali; left-click to start recognition.
- **Interim Results:** Show interim transcription via `result.isFinal === false`, finalize on `result.isFinal === true`.
- **Error Handling:** Catch `error.error === 'no-speech'` and prompt user to retry.

### Sub-Sheet Navigation
- **Dynamic Height:** Dropdown max-height MUST be calculated from button position to window bottom (not hardcoded `400px`).
- **Search Filter:** Filter MUST match both parent sheet name and child sub-sheet names, preserving hierarchy.
- **Drag Reordering:** Reordering sub-sheets MUST update `parentSheet` references and save to `data.json`.

---

## System Architecture Summary

### Data Flow (Read Path)
1. User loads page → `window.onload` → `initializeApp()`
2. `loadData()` → `fetch('/api/data')` → Flask reads `data.json` + `sheet_active.json` with `DATA_LOCK`
3. `tableData` populated → `renderTable()` called
4. `renderTable()` creates `DocumentFragment` → `applyMarkdownFormatting()` for each cell
5. DOM updated → `applyFontSizeScale()` → page ready

### Data Flow (Write Path)
1. User edits cell → `input` event → `updateCell(row, col, value)`
2. `tableData.sheets[currentSheet].rows[row][col] = value`
3. `saveData()` called → `DATA_LOCK` acquired
4. `atomic_write_json()` writes temp file → `os.replace()` → release lock
5. `export_static.py` called outside lock (non-blocking)
6. Static HTML written to `C:\@delta\output\5018_output\cell_data_viewer.html`

### View Mode Transitions
- **Raw → Visual:** User clicks 📄 button → `setMode(1)` → add `.markdown-preview` overlays, hide inputs
- **Visual → Raw:** User clicks 📄 button → `setMode(0)` → remove overlays, show inputs
- **Preview → Edit:** User clicks cell in Visual mode → `handlePreviewMouseDown()` → `contentEditable="true"`, `highlightSyntax()`
- **Edit → Preview:** User blurs cell → blur handler → `extractRawText()`, `parseMarkdown()`, `contentEditable="false"`

### Markdown Rendering Pipeline
1. **Input:** Raw text (e.g., `**bold** @@red@@text@@`)
2. **Detection:** `checkHasMarkdown(value)` → returns `true`
3. **Parse Inline:** `applyInlineMarkdownFormatting(text)` → returns `<strong>bold</strong> <span class="...">text</span>`
4. **Parse Block:** `oldParseMarkdownBody(text)` → wraps lists, tables, separators in block elements
5. **Render:** HTML inserted into `.markdown-preview` → KaTeX processes math → fonts load → visible

### Edit Mode Rendering Pipeline
1. **Input:** Raw text (e.g., `**bold** text`)
2. **Highlight Syntax:** `highlightSyntax(value)` → returns `<span class="syn-marker">**</span><strong>bold</strong><span class="syn-marker">**</span> text`
3. **Render:** HTML inserted into `.markdown-preview.editing` (contentEditable)
4. **User Edits:** Changes in contentEditable
5. **Extract:** `extractRawText(preview)` → returns raw text with markers
6. **Sync:** Update underlying `<input>` → `updateCell()` → `saveData()`

---

## Development Workflow

### Before Making Changes
1. **Read Recent Log:** Check `md/changelog/RECENT.md` for last 5 sessions
2. **Check Problems Log:** Review `md/incidents/PROBLEMS_AND_FIXES.md` for known issues
3. **Run Diagnostics:** Use commands above to inspect current state
4. **Identify Entry Point:** Use Feature→File mapping to locate relevant code

### Making Changes
1. **Update Shared Parser First:** If adding markdown syntax, update `static/markdown_parser.js`
2. **Maintain Parity:** Ensure `export_static.py` embeds updated parser
3. **Test Both Modes:** Verify in Raw Mode AND Visual Mode (Edit + Preview)
4. **Validate Syntax:** Run `node --check` and `python -m py_compile`

### After Changes
1. **Update Documentation:** Add to `md/changelog/RECENT.md` (append to top)
2. **Document Bugs:** Add fixes to `md/incidents/PROBLEMS_AND_FIXES.md`
3. **Test Export:** Run `python export_static.py` and verify standalone HTML
4. **Commit:** Wait for "commit" command, update docs first, then Git add/commit/push

---

## Emergency Troubleshooting

### App Won't Load / Blank Screen
- **Check Data File:** `python -c "import json; json.load(open('data.json'))"`
- **Check State File:** `python -c "import json; json.load(open('C:/Users/nahid/delta/db/5018_cell/sheet_active.json'))"`
- **Rollback Data:** Restore `data.json` from backup if corrupted
- **Clear Browser:** Ctrl+Shift+R (hard refresh), clear localStorage

### Cell Rendering Broken
- **Check Console:** Open DevTools Console for JS errors
- **Verify Parser:** Test `checkHasMarkdown()` in console: `checkHasMarkdown('**test**')`
- **Inspect DOM:** Check if `.markdown-preview` exists and has correct HTML
- **Font Issue:** Verify Vrinda/JetBrains Mono loaded in Network tab

### Save Not Persisting
- **Check Flask Logs:** Look for `PermissionError` or JSON validation errors
- **Verify Endpoint:** `curl -X POST http://localhost:5000/api/data -H 'Content-Type: application/json' -d '{"sheets":[]}'`
- **Check File Locks:** Ensure no other process has `data.json` open
- **Inspect Payload:** Check browser Network tab for POST request body

### Export Broken
- **Run Export:** `python export_static.py` and check for Python errors
- **Check Output:** Open `C:\@delta\output\5018_output\cell_data_viewer.html` in browser
- **Compare Parsers:** Verify `markdown_parser.js` matches app version
- **Test Standalone:** Disable network in DevTools, verify export still works

---

## Contact & References

- **Project Path:** `C:\@delta\ms1\flask\5018_cell\`
- **Data Path:** `C:\@delta\db\5018_cell\data.json` (symlinked)
- **Export Path:** `C:\@delta\output\5018_output\cell_data_viewer.html`
- **Docs:** `md/` folder (core/, changelog/, incidents/)
- **Recent Work:** `md/changelog/RECENT.md` (last 5 sessions)
- **Problems:** `md/incidents/PROBLEMS_AND_FIXES.md` (bug history)

---

**END OF AI_CONTEXT.md**

*This file is the single source of truth for AI agents. When features change, update this file first.*

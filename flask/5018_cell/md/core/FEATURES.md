# Feature Catalog

This document provides a comprehensive catalog of all features with implementation details and file locations.

---

## Core Spreadsheet Features

### Sheet Management
**Description:** Create, rename, delete, and organize sheets into categories and sub-sheets

**Files:**
- `app.py` - POST /api/sheets, DELETE /api/sheets/<index>, POST /api/sheets/<index>/rename
- `static/script.js` - addSheet(), deleteSheet(), renameSheet(), switchSheet()
- `templates/index.html` - Sheet tabs, sub-sheet bar

**UI Triggers:**
- ☰ sidebar → category/sheet tree
- ⋮ button → sub-sheet dropdown
- Right-click sheet tab → rename/delete/move

### Row & Column Management
**Description:** Add, delete, and configure rows and columns

**Files:**
- `app.py` - POST /api/rows, DELETE /api/rows/<sheet>/<row>, POST /api/columns, DELETE /api/columns/<sheet>/<col>
- `static/script.js` - addRowWithPrompt(), deleteRow(), addColumn(), deleteColumn()
- `templates/index.html` - Toolbar buttons (⬇️ ➡️)

**UI Triggers:**
- ⬇️ button → add column
- ➡️ button → add row
- Alt+N → quick add row at top
- Right-click header → delete column
- Cell context menu → delete row

### Cell Editing
**Description:** Edit cell content with live markdown preview

**Files:**
- `static/script.js` - updateCell(), applyMarkdownFormatting(), handlePreviewMouseDown()
- `static/style.css` - Input/textarea styling, preview overlay

**UI Triggers:**
- Click cell in Visual mode → enter edit mode
- Type in Raw mode → immediate update
- Blur → exit edit mode, render preview

---

## Markdown Rendering

### Custom Markdown Parser
**Description:** Shared markdown parser for app and export

**Files:**
- `static/markdown_parser.js` - applyInlineMarkdownFormatting(), parseGridTable(), oldParseMarkdownBody()

**Supported Syntax:**
- `**bold**`, `__italic__`, `~~strikethrough~~`
- `==highlight==`, `!!warning!!`, `??question??`
- `@@color@@text@@`, `{fg:red}text`, `{bg:yellow}text`
- `#20#large text`, `#/#small text`
- `\(...\)` inline math, `$$...$$` display math
- `![alt](url)` or `![alt;width;height](url)` images
- `[text](url)` links
- `- list`, `-- nested`, `--- deeper`
- `|table|pipes|`, `^^` rowspan
- `--Separator--`

**Documentation:** [MARKDOWN_SPECIAL.md](../MARKDOWN_SPECIAL.md)

### Standard Markdown Mode
**Description:** Per-cell CommonMark/GFM rendering via marked.js

**Files:**
- `static/script.js` - toggleCellStandardMarkdown(), marked.js integration
- `templates/index.html` - marked.js CDN, "Standard Markdown" context menu item
- `static/style.css` - .standard-markdown-preview styles

**UI Triggers:**
- Right-click cell → "Standard Markdown" (bottom of menu)

**Documentation:** [MARKDOWN_MODES.md](../MARKDOWN_MODES.md)

### KaTeX Math Rendering
**Description:** LaTeX equations in cells

**Files:**
- `templates/index.html` - KaTeX CDN (CSS + JS)
- `static/markdown_parser.js` - Inline `\(...\)` and display `$$...$$` regex
- `static/style.css` - .katex-display overflow fix

**Syntax:**
- Inline: `\(E = mc^2\)`
- Display: `$$\frac{-b \pm \sqrt{b^2 - 4ac}}{2a}$$`

**Documentation:** [KATEX_MATH.md](../KATEX_MATH.md)

### Custom Color Syntaxes
**Description:** User-defined color markers with fg/bg colors

**Files:**
- `custom_syntaxes.json` - Syntax definitions
- `static/script.js` - applyCustomColorSyntaxes(), settings UI
- `templates/index.html` - Settings → Custom Color Syntax section
- `export_static.py` - Apply same syntax in export

**UI Triggers:**
- ⚙️ Settings → Custom Color Syntax → Add/Edit/Delete

**Documentation:** [CUSTOM_SYNTAX.md](../CUSTOM_SYNTAX.md)

---

## Editing Tools

### F3 Quick Formatter
**Description:** Fast syntax application shortcuts

**Files:**
- `static/script.js` - showQuickFormatter(), applyQuickFormat()
- `templates/index.html` - #quickFormatterMenu modal
- `static/style.css` - Formatter popup styling

**UI Triggers:**
- F3 in edit mode → open formatter
- F3 outside edit (hold 400ms) → format hovered word

**Options:**
- Bold (`**`), Italic (`__`), Strikethrough (`~~`)
- Highlight (`==`), Warning (`!!`), Question (`??`)
- Color (`@@`), BG Color (`{bg:}`)
- Link (`[]()`), Image (`![]()`), Math (`\()`)
- Clear formatting

**Documentation:** [KEYBOARD_SHORTCUTS.md](../KEYBOARD_SHORTCUTS.md)

### F4 Find & Replace Syntax
**Description:** Pattern-based syntax conversion

**Files:**
- `static/script.js` - showTextReplacerMenu(), applyTextReplacer()
- `templates/index.html` - #textReplacerFormatterMenu modal

**UI Triggers:**
- F4 → open dialog
- Enter pattern (e.g., `**` → `==`)
- Apply to Left/Right/Both sides

**Documentation:** [FIND_REPLACE_SYNTAX.md](../FIND_REPLACE_SYNTAX.md)

### Ctrl+H Find & Replace Text
**Description:** Literal text search and replace

**Files:**
- `static/script.js` - showFindReplaceTextMenu(), applyFindReplaceText()
- `templates/index.html` - #findReplaceTextMenu modal

**UI Triggers:**
- Ctrl+H → open dialog
- Enter find/replace text
- Toggle case-sensitive
- Apply to current cell or selection

**Documentation:** [FIND_REPLACE_TEXT.md](../FIND_REPLACE_TEXT.md)

### Multi-Cursor Editing
**Description:** Vertical multi-line cursor like VSCode

**Files:**
- `static/script.js` - Ctrl+Alt+Arrow handlers, multi-cursor state

**UI Triggers:**
- Ctrl+Alt+Up/Down → add cursor above/below
- Type → edit all lines simultaneously
- Esc → exit multi-cursor mode

**Supported:** Both `<textarea>` and contentEditable

**Documentation:** [KEYBOARD_SHORTCUTS.md](../KEYBOARD_SHORTCUTS.md)

### Line Tools
**Description:** Alt+Up/Down swap, Ctrl+Shift+D duplicate

**Files:**
- `static/script.js` - Alt+Arrow handlers, Ctrl+Shift+D handler

**UI Triggers:**
- Alt+Up → swap line up
- Alt+Down → swap line down
- Ctrl+Shift+D → duplicate line

**Supported:** Both Raw and Visual modes

**Documentation:** [EDITING_EXTENSIONS.md](../EDITING_EXTENSIONS.md)

### F9 Word Swap
**Description:** Swap current/selected word with next word

**Files:**
- `static/script.js` - F9 keydown handler

**UI Triggers:**
- F9 → swap word at cursor with next word

### Search & Voice Search
**Description:** Find text across all cells with voice input

**Files:**
- `static/script.js` - searchTable(), toggleVoiceSearch()
- `templates/index.html` - #searchInput, #voiceSearchBtn

**UI Triggers:**
- Type in search box → highlight matches
- Left-click voice button → start recognition (English/Bengali)
- Right-click voice button → toggle language

---

## Cell Styling

### Cell Context Menu
**Description:** Right-click menu for cell formatting

**Files:**
- `templates/index.html` - #cellContextMenu
- `static/script.js` - showCellContextMenu(), toggle functions

**Options:**
- Bold, Italic, Center, Justify
- Mark Complete (strikethrough)
- Superscript Mode
- Cell Colors (fg/bg)
- Font Size, Font Family
- Sort Rank
- Clear Formatting
- Merge/Unmerge Cells
- Bookmark Cell
- Export Cell to PDF
- Copy Sheet Index
- Standard Markdown Mode

### Cell Colors
**Description:** Unified color picker for fg/bg/border

**Files:**
- `static/script.js` - showUnifiedColorPicker(), applyUnifiedColor()
- `static/style.css` - Color picker modal

**UI Triggers:**
- Right-click cell → Cell Colors

### Border Options
**Description:** Per-edge border styling

**Files:**
- `static/script.js` - showUnifiedBorderOptions(), applyBorderOptions()
- `static/style.css` - Border options modal

**UI Triggers:**
- Right-click cell → Border Options

### Cell Merge/Unmerge
**Description:** Span cells across rows/columns

**Files:**
- `static/script.js` - mergeCells(), unmergeCell()
- `app.py` - mergedCells dict in cellStyles

**UI Triggers:**
- Select cells → right-click → Merge Cells
- Right-click merged cell → Unmerge Cell

**Documentation:** [CELL_FEATURES.md](../CELL_FEATURES.md)

---

## Advanced Features

### AI Cell Instructions
**Description:** Per-cell AI updates via Gemini API

**Files:**
- `templates/index.html` - ✦ sparkle button, AI instruction editor
- `static/script.js` - updateCellWithAi(), voice input

**UI Triggers:**
- Right-click cell → AI Cell Instructions → ✦ button appears
- Click ✦ → instruction editor
- Type or speak instruction
- Click Update

**Documentation:** [AI_CELL_INSTRUCTIONS.md](../AI_CELL_INSTRUCTIONS.md)

### CLI Cell Proposals
**Description:** Review CLI agent edits before applying

**Files:**
- `app.py` - POST /ai/cell/.../proposal, approval/rejection endpoints
- `static/script.js` - pollCellAiProposals(), showProposalReviewDialog()
- `templates/index.html` - #proposalReviewDialog

**UI Triggers:**
- CLI agent submits proposal → toast notification
- Click notification → review dialog
- Preview rendered/source diff
- Approve or Reject

**Documentation:** [AI_CELL_INSTRUCTIONS.md](../AI_CELL_INSTRUCTIONS.md), [AI_API.md](../../AI_API.md)

### Image Uploads (Convex)
**Description:** Upload images to Convex storage, copy links

**Files:**
- `static/convex_image_uploads.js` - Upload, history, delete
- `templates/index.html` - #imageUploadModal
- `static/style.css` - Upload modal styling

**UI Triggers:**
- Click image upload button (purple icon before ⚙️)
- Drag-drop or select files
- Copy link from preview or history
- Delete from history

**Paste:** Paste image from clipboard in cell → auto-upload, insert URL

**Documentation:** [CONVEX_IMAGE_UPLOADS.md](../CONVEX_IMAGE_UPLOADS.md)

### Inline Images
**Description:** Display images in cells

**Files:**
- `static/markdown_parser.js` - Image regex `![alt](url)` or `![alt;width;height](url)`
- `static/style.css` - .md-image styling
- `export_static.py` - Image sizing in export

**Syntax:**
- `![alt text](https://example.com/image.png)`
- `![alt text;300;200](https://example.com/image.png)` (width x height)

**Documentation:** [IMAGE_MARKDOWN.md](../IMAGE_MARKDOWN.md)

### Pipe Tables
**Description:** Advanced table rendering with spanning

**Files:**
- `static/markdown_parser.js` - parseGridTable()
- `static/style.css` - .md-table styles

**Syntax:**
```
|Header1|Header2|Header3|
|-------|-------|-------|
|Cell1  |Cell2  |Cell3  |
|^^     |Cell5  |Cell6  |
```
(`^^` repeats cell above)

**Spanning:** `==Cell1 | Cell2 | Cell3==` (bold spans 3 cells)

**Documentation:** [TABLE_ADVANCED.md](../TABLE_ADVANCED.md)

### Recent Edits Bookmark
**Description:** Quick access to recently edited cells

**Files:**
- `static/recent_edits.js` - Bookmark management
- `static/script.js` - addToRecentEdits(), toggleLastEditedPopup()
- `templates/index.html` - #lastEditedPopup

**UI Triggers:**
- Right-click cell → Bookmark Cell
- Click 🕒 button → view bookmarks
- Click bookmark → jump to cell

### Temporary Notepad
**Description:** Scratch pad for quick notes

**Files:**
- `static/temp_notepad.js` - Notepad state
- `static/script.js` - toggleTempNotepad()
- `templates/index.html` - #tempNotepadPopup

**UI Triggers:**
- Click 📝 button → open notepad
- Type notes (persisted to localStorage)

**Documentation:** [TEMP_NOTEPAD_FEATURE.md](../TEMP_NOTEPAD_FEATURE.md)

### Single Row View
**Description:** Focus mode showing one row at a time

**Files:**
- `static/script.js` - Ctrl+D handler, renderSingleRow()

**UI Triggers:**
- Ctrl+D → toggle single row mode
- Arrow keys → navigate rows
- Esc → exit single row view
- Right-click counter → jump to row

**Documentation:** [CELL_FEATURES.md](../CELL_FEATURES.md)

---

## Navigation & UI

### Sidebar Tree View
**Description:** Category-based sheet browser

**Files:**
- `static/script.js` - renderSidebarTree(), toggleSidebar()
- `templates/index.html` - #sidebar
- `static/style.css` - Sidebar styling

**UI Triggers:**
- ☰ button → open sidebar
- Click category → expand/collapse
- Click sheet → switch to sheet
- Drag-drop → reorder

**Documentation:** [UX_NAVIGATION.md](../UX_NAVIGATION.md)

### Sub-Sheet Dropdown
**Description:** Hierarchical sub-sheet navigation

**Files:**
- `static/script.js` - toggleSubSheetDropdown(), renderSubSheetDropdown()
- `templates/index.html` - #subSheetDropdown
- `static/style.css` - Dropdown styling

**UI Triggers:**
- Click ⋮ button → open dropdown
- Search bar → filter sheets
- Click sheet → switch
- Dynamic height (window bottom - button position)

**Documentation:** [UX_NAVIGATION.md](../UX_NAVIGATION.md)

### F1 Quick Navigation
**Description:** Fast sheet switching popup

**Files:**
- `static/script.js` - F1 handler, navigation popup

**UI Triggers:**
- F1 → open sheet list
- Type to filter
- Arrow keys to select
- Enter to switch

**Documentation:** [UX_NAVIGATION.md](../UX_NAVIGATION.md)

### F2 Recent Sheets
**Description:** Navigation history

**Files:**
- `static/script.js` - F2 handler, sheetHistory array

**UI Triggers:**
- F2 → show recent sheets
- Click to switch

---

## Export & PDF

### Static HTML Export
**Description:** Generate standalone HTML file

**Files:**
- `export_static.py` - Standalone generator
- `static/markdown_parser.js` - Embedded in export

**Trigger:**
- Automatic on every save
- Output: `C:\@delta\output\5018_output\cell_data_viewer.html`

**Features:**
- All markdown rendering
- Custom color syntaxes
- KaTeX math
- Inline images
- Works offline

### PDF Export (Cell)
**Description:** Export single cell to PDF

**Files:**
- `static/script.js` - exportCellToPDF(), printCellToPDF()
- `templates/index.html` - jsPDF + html2canvas CDN

**UI Triggers:**
- Right-click cell → Export Cell to PDF (Image)
- Right-click cell → Print Cell (Selectable PDF)

**Documentation:** [CELL_PDF_EXPORT_FEATURE.md](../CELL_PDF_EXPORT_FEATURE.md)

---

## Settings & Preferences

### Settings Modal
**Description:** Global app configuration

**Files:**
- `static/script.js` - openSettings(), save settings handlers
- `templates/index.html` - #settingsModal
- `app.py` - GET/POST /api/settings

**Options:**
- Font size scale (zoom)
- Grid line color
- Vrinda font toggle
- Hidden text toggle
- Custom color syntaxes
- Quick text snippets
- Find/replace patterns

**UI Triggers:**
- Click ⚙️ button → open settings

---

## Keyboard Shortcuts Summary

| Shortcut | Feature | Context |
|----------|---------|---------|
| **F1** | Quick Navigation | Global |
| **F2** | Recent Sheets | Global |
| **F3** | Quick Formatter / Word Selection | Edit / Outside Edit |
| **F4** | Find & Replace Syntax | Global |
| **F6** | Sort Lines Alphabetically | Global |
| **F7** | Sort Lines by Bengali Date | Global |
| **F8** | Hover Word Search | Global |
| **F9** | Swap Word | Cell |
| **Alt+N** | Add Row at Top | Global |
| **Alt+M** | Toggle Recent Sheets | Global |
| **Alt+Up/Down** | Swap Line | Cell |
| **Ctrl+D** | Single Row View | Global |
| **Ctrl+H** | Find & Replace Text | Global |
| **Ctrl+L** | Select Line (F3 mode) | Outside Edit |
| **Ctrl+S** | Save Data | Global |
| **Ctrl+Alt+Up/Down** | Multi-Cursor | Cell |
| **Ctrl+Shift+D** | Duplicate Line | Cell |
| **Esc** | Close Modal / Exit Mode | Context |

**Full Reference:** [KEYBOARD_SHORTCUTS.md](../KEYBOARD_SHORTCUTS.md)

---

## Related Documentation

### Current Truth (md/core/)
- [AI_CONTEXT.md](AI_CONTEXT.md) - Single source AI reference
- [ARCHITECTURE.md](ARCHITECTURE.md) - System design
- [FEATURES.md](FEATURES.md) - This file
- [UI_UX.md](UI_UX.md) - UI patterns

### History (md/changelog/)
- [RECENT.md](../changelog/RECENT.md) - Last 5 sessions
- [DEV.md](../changelog/DEV.md) - Complete dev log

### Incidents (md/incidents/)
- [PROBLEMS_AND_FIXES.md](../incidents/PROBLEMS_AND_FIXES.md) - Bug fixes

### Feature Specs (md/)
- [MARKDOWN_SPECIAL.md](../MARKDOWN_SPECIAL.md) - Markdown syntax
- [CELL_FEATURES.md](../CELL_FEATURES.md) - Cell-specific features
- [EDITING_EXTENSIONS.md](../EDITING_EXTENSIONS.md) - Editing tools
- [TABLE_ADVANCED.md](../TABLE_ADVANCED.md) - Table features
- [KATEX_MATH.md](../KATEX_MATH.md) - Math rendering
- [CUSTOM_SYNTAX.md](../CUSTOM_SYNTAX.md) - Custom colors
- [UX_NAVIGATION.md](../UX_NAVIGATION.md) - Navigation
- [AI_CELL_INSTRUCTIONS.md](../AI_CELL_INSTRUCTIONS.md) - AI features
- [CONVEX_IMAGE_UPLOADS.md](../CONVEX_IMAGE_UPLOADS.md) - Image uploads
- [IMAGE_MARKDOWN.md](../IMAGE_MARKDOWN.md) - Inline images

# System Architecture

## Overview
5018_cell is a Flask-based web application providing a dynamic, markdown-enabled spreadsheet interface with rich formatting, AI integration, and offline export capabilities.

## Technology Stack
- **Backend:** Python Flask 3.1.3
- **Frontend:** Vanilla JavaScript (ES6+), ~11k lines
- **Rendering:** Custom markdown parser + KaTeX + marked.js
- **Storage:** JSON files with atomic writes
- **Export:** Standalone HTML generation

## System Components

### Backend (Flask)
**File:** `app.py`

**Responsibilities:**
- Serve static files and templates
- Handle API requests for data CRUD
- Persist data to JSON with atomic writes and locking
- Provide AI-accessible endpoints
- Trigger static HTML export on save

**Key Functions:**
- `load_data()` - Read sheets from data.json and sheet_active.json
- `save_data()` - Atomic write with DATA_LOCK, trigger export
- `atomic_write_json()` - Temp file + os.replace() pattern
- `resolve_sheet()` - Map array or custom index to sheet object

### Frontend (JavaScript)
**File:** `static/script.js` (~11k lines)

**Responsibilities:**
- Render tables from tableData state
- Handle user interactions and keyboard shortcuts
- Apply markdown formatting and syntax highlighting
- Manage edit mode and contentEditable
- Sync changes to backend via fetch API

**Key Functions:**
- `initializeApp()` - Initialize on page load
- `loadData()` - Fetch data from backend
- `renderTable()` - Build DOM from tableData
- `applyMarkdownFormatting()` - Create preview overlays
- `updateCell()` - Update state and persist
- `saveData()` - POST to backend
- `handleKeyboardShortcuts()` - Route F1-F9, Ctrl+, Alt+ keys

### Markdown Parser
**File:** `static/markdown_parser.js`

**Shared by:** Main app and static export

**Functions:**
- `applyInlineMarkdownFormatting()` - Bold, italic, colors, links, images, math
- `parseGridTable()` - Pipe table parsing with colspan/rowspan
- `oldParseMarkdownBody()` - Block-level wrapping (lists, separators, tables)
- `checkHasMarkdown()` - Detect markdown syntax in text
- `stripMarkdown()` - Remove all markdown for plain text
- `highlightSyntax()` - Edit-mode rendering with visible markers

### Static Export
**File:** `export_static.py`

**Purpose:** Generate standalone HTML with embedded JS/CSS

**Process:**
1. Read data.json and custom_syntaxes.json
2. Build HTML template with all data embedded
3. Embed markdown_parser.js directly
4. Write to C:\@delta\output\5018_output\cell_data_viewer.html

## Data Architecture

### State Object: `tableData`
```javascript
{
  sheets: [
    {
      name: "Sheet1",
      nickname: "Search alias",
      customIndex: "20270101123456",  // 14-digit timestamp
      parentSheet: 2,                  // Parent sheet index (for sub-sheets)
      columns: [
        {
          name: "A",
          type: "text",
          width: 150,
          color: "#ffffff",
          textColor: "#000000",
          font: "JetBrains Mono",
          fontSize: 20,
          headerBgColor: "#f8f9fa",
          headerTextColor: "#333333",
          headerBold: true,
          headerItalic: false,
          headerCenter: false
        }
      ],
      rows: [
        ["cell content", "more content"],
        ["row 2 col 1", "row 2 col 2"]
      ],
      cellStyles: {
        "0-1": {
          bold: true,
          italic: false,
          center: false,
          justify: false,
          complete: false,
          superscriptMode: false,
          standardMarkdown: false,
          bgColor: "#ffff00",
          textColor: "#000000",
          fontSize: 24,
          fontFamily: "Arial",
          rank: 5,
          borderTop: "2px solid #000",
          borderRight: "1px dashed #ccc",
          borderBottom: "2px solid #000",
          borderLeft: "1px dashed #ccc"
        }
      },
      mergedCells: {
        "0-1": {
          rowspan: 2,
          colspan: 3,
          hidden: false
        },
        "1-1": {
          hidden: true,
          mainRow: 0,
          mainCol: 1
        }
      }
    }
  ],
  activeSheet: 0,
  categories: ["Category1", "Category2"],
  sheetCategories: {
    "0": "Category1",
    "1": "Category2"
  }
}
```

### Persistence Files
- **data.json:** All sheets, columns, rows, styles (symlinked to C:\@delta\db\5018_cell\data.json)
- **sheet_active.json:** Current active sheet index only
- **custom_syntaxes.json:** User-defined color markers
- **quick_texts.json:** Reusable text snippets
- **syntax_replace_pins.json:** Find/replace patterns

## View Modes

### Mode 0: Raw Mode
- Display raw `<input>` or `<textarea>` elements
- Show markdown syntax as plain text
- No rendering or overlay
- Fast and direct editing
- Toggle: 📄 button or `toggleRawMode()`

### Mode 1: Visual Mode (Preview)
- Render `.markdown-preview` overlay on top of input
- Hide markdown syntax, show formatted output
- Input becomes transparent underneath
- Typing happens "through" the preview
- Click to enter Edit Mode

### Mode 2: Standard Mode (Clean WYSIWYG)
- Similar to Visual Mode but cleaner appearance
- Optimized for presentation

### Edit Mode (ContentEditable)
**Trigger:** Click cell in Visual/Standard mode

**Behavior:**
1. Preview becomes `contentEditable="true"`
2. Content switches to `highlightSyntax()` (visible markers)
3. Syntax markers shown with `.syn-marker` class (dimmed)
4. User edits with visible syntax
5. On blur: extract raw text, update input, switch back to `parseMarkdown()`

**Key:** Input/textarea is always source of truth, contentEditable is editing surface

## Rendering Pipeline

### Markdown Preview Rendering
```
Raw Text (input) 
  → checkHasMarkdown() 
  → applyInlineMarkdownFormatting() 
  → oldParseMarkdownBody() 
  → HTML string 
  → .markdown-preview.innerHTML 
  → KaTeX processes math 
  → Fonts load 
  → Visible
```

### Edit Mode Rendering
```
Raw Text (input) 
  → highlightSyntax() 
  → HTML with visible markers 
  → .markdown-preview.editing (contentEditable) 
  → User edits 
  → extractRawText() 
  → Update input 
  → updateCell() 
  → saveData()
```

### Table Rendering
```
renderTable() 
  → DocumentFragment 
  → For each row: create <tr> 
  → For each cell: create <td> + input/textarea 
  → applyMarkdownFormatting() 
  → Append to table 
  → applyFontSizeScale()
```

## Event Flow

### Cell Edit Flow
```
User types in input/textarea 
  → 'input' event 
  → updateCell(row, col, value) 
  → tableData.sheets[currentSheet].rows[row][col] = value 
  → saveData() 
  → POST /api/data 
  → atomic_write_json() 
  → export_static.py (async)
```

### Sheet Switch Flow
```
User clicks sheet/sub-sheet 
  → switchSheet(index) 
  → Save current scroll position 
  → tableData.activeSheet = index 
  → POST /api/active-sheet 
  → renderTable() 
  → Restore scroll position 
  → Update UI state
```

### Modal Open Flow
```
User clicks button (⚙️, 🕒, 📝, etc.) 
  → Modal function (openSettings, toggleLastEditedPopup, etc.) 
  → Build modal content 
  → Display modal 
  → Attach event handlers 
  → Focus first input
```

## Keyboard Shortcuts Architecture

### Handler: `handleKeyboardShortcuts(e)`
**Attached:** Document-level keydown, capture phase

**Routing:**
- Check modifier keys (Ctrl, Alt, Shift)
- Check key code
- Route to specific handler
- Prevent default if handled

### Context-Aware Shortcuts
- **F3:** Edit mode → formatter; Outside edit → word selection
- **Ctrl+Alt+Arrow:** Multi-cursor in both textarea and contentEditable
- **Alt+Up/Down:** Line swap in both Raw and Visual modes

### Global vs. Cell-Specific
- **Global:** F1 (nav), F2 (recent), Ctrl+S (save), Alt+N (add row)
- **Cell-Specific:** F3 (format), F4 (replace syntax), F9 (swap), Ctrl+D (single row)

## Security & Data Integrity

### Atomic Writes
**Problem:** Concurrent access can corrupt JSON files

**Solution:**
1. Write to temp file in same directory
2. Flush and fsync
3. Use os.replace() to atomically swap
4. Resolve symlinks via os.path.realpath()
5. Retry on Windows PermissionError (5x with 50ms delay)

### Locking
**Mechanism:** `threading.RLock()` named `DATA_LOCK`

**Protected Operations:**
- load_data()
- save_data()
- save_active_sheet()

**Not Protected:** export_static.py (runs outside lock)

### Validation
- POST /api/data validates payload is dict with sheets list
- Rejects malformed JSON with 400 error
- Prevents saving empty/null sheets

## Performance Optimizations

### Rendering
- Use DocumentFragment for batch DOM operations
- Lazy-load markdown previews only when visible
- Cache rendered HTML for unchanged cells

### Scrolling
- `will-change: scroll-position` on .table-container
- `transform: translateZ(0)` on sticky headers
- `{ passive: true }` on scroll listeners

### Font Loading
- Preconnect to fonts.googleapis.com
- Use system font stack fallbacks
- Measure scrollHeight after fonts load

### Save Throttling
- Debounce saveData() calls (300ms)
- Use navigator.sendBeacon() for unload
- Fallback to fetch() if sendBeacon fails

## Extension Points

### Adding Markdown Syntax
1. Update `applyInlineMarkdownFormatting()` in markdown_parser.js
2. Update `checkHasMarkdown()` to detect new syntax
3. Update `stripMarkdown()` to remove new syntax
4. Add CSS classes to static/style.css
5. Update export_static.py CSS if needed
6. Document in md/MARKDOWN_SPECIAL.md

### Adding Keyboard Shortcut
1. Add handler in `handleKeyboardShortcuts()`
2. Check for conflicts with browser shortcuts
3. Support both Raw and Visual modes
4. Document in md/KEYBOARD_SHORTCUTS.md

### Adding API Endpoint
1. Add route in app.py
2. Validate input
3. Use DATA_LOCK for data access
4. Return JSON response
5. Document in AI_API.md

### Adding Cell Style
1. Add property to cellStyles dict
2. Add UI control in cell context menu
3. Apply CSS class in renderTable()
4. Persist via saveData()
5. Update export_static.py renderer

## Debugging Guide

### Browser DevTools
- **Console:** Check for JS errors
- **Network:** Inspect API requests/responses
- **Elements:** Inspect DOM structure and classes
- **Application:** Check localStorage values

### Flask Logs
- Terminal output shows requests and errors
- Check for PermissionError, JSONDecodeError
- Validate POST payload structure

### Common Issues
- **Blank screen:** Check data.json syntax
- **Cell not rendering:** Check checkHasMarkdown() return
- **Save not working:** Check DATA_LOCK and atomic_write_json()
- **Cursor drift:** Check extractRawText() and setCaretPosition()

## Related Documentation
- [AI_CONTEXT.md](AI_CONTEXT.md) - Single source AI reference
- [FEATURES.md](FEATURES.md) - Feature catalog
- [UI_UX.md](UI_UX.md) - User interface patterns
- [../changelog/RECENT.md](../changelog/RECENT.md) - Recent work log
- [../incidents/PROBLEMS_AND_FIXES.md](../incidents/PROBLEMS_AND_FIXES.md) - Bug history

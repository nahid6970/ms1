# 5018_cell: Markdown-Enabled Spreadsheet Application

A Flask-based web application providing a rich, markdown-enabled spreadsheet interface with AI integration, advanced formatting, and offline export capabilities.

---

## Quick Start

### Run the Application
```bash
cd c:\@delta\ms1\flask\5018_cell
python app.py
```
Navigate to `http://localhost:5000`

### Export Static HTML
```bash
python export_static.py
```
Output: `C:\@delta\output\5018_output\cell_data_viewer.html`

---

## Documentation Structure

### 📘 Core Documentation (`md/core/`)
**Current architecture truth - read these first**

1. **[AI_CONTEXT.md](md/core/AI_CONTEXT.md)** ⭐ **START HERE**
   - **Single comprehensive reference for AI agents**
   - Complete project overview without reading anything else
   - Feature→File mapping tables
   - Diagnostic commands for investigation
   - Entry points for major flows
   - 'Where Is?' quick reference
   - Critical invariants and common gotchas
   - **Upload this ONE file to web-based AI agents for full context**

2. **[ARCHITECTURE.md](md/core/ARCHITECTURE.md)**
   - System components and data flow
   - View modes and rendering pipeline
   - Event flow and keyboard architecture
   - Security and performance

3. **[FEATURES.md](md/core/FEATURES.md)**
   - Complete feature catalog with file locations
   - Implementation details
   - UI triggers and shortcuts

4. **[UI_UX.md](md/core/UI_UX.md)**
   - Layout structure and patterns
   - Modal/dialog designs
   - Visual feedback and accessibility

### 📅 Changelog (`md/changelog/`)
**Historical development - track progress over time**

- **[RECENT.md](md/changelog/RECENT.md)** - Last 5 development sessions with timestamps
- **[DEV.md](md/changelog/DEV.md)** - Complete development log (original dev.md)

### 🔧 Incidents (`md/incidents/`)
**Problem resolution history - learn from past fixes**

- **[PROBLEMS_AND_FIXES.md](md/incidents/PROBLEMS_AND_FIXES.md)** - Bug fixes with root causes

### 📖 Feature Specs (`md/`)
**Detailed feature documentation**

#### Markdown & Formatting
- [MARKDOWN_SPECIAL.md](md/MARKDOWN_SPECIAL.md) - Custom markdown syntax reference
- [MARKDOWN_MODES.md](md/MARKDOWN_MODES.md) - View modes (Raw, Visual, Standard)
- [MARKDOWN_PARSER.md](md/MARKDOWN_PARSER.md) - Parser architecture
- [CUSTOM_SYNTAX.md](md/CUSTOM_SYNTAX.md) - User-defined color markers
- [KATEX_MATH.md](md/KATEX_MATH.md) - LaTeX math rendering
- [IMAGE_MARKDOWN.md](md/IMAGE_MARKDOWN.md) - Inline image syntax

#### Cell Features
- [CELL_FEATURES.md](md/CELL_FEATURES.md) - Cell-specific features
- [CELL_JUSTIFY_ALIGN.md](md/CELL_JUSTIFY_ALIGN.md) - Text justification
- [TEXT_STROKE.md](md/TEXT_STROKE.md) - Text outline/stroke
- [HIDDEN_CONTENT.md](md/HIDDEN_CONTENT.md) - Collapsible content
- [CELL_PDF_EXPORT_FEATURE.md](md/CELL_PDF_EXPORT_FEATURE.md) - PDF export

#### Editing Tools
- [EDITING_EXTENSIONS.md](md/EDITING_EXTENSIONS.md) - Multi-term search, line tools
- [FIND_REPLACE_SYNTAX.md](md/FIND_REPLACE_SYNTAX.md) - Pattern-based conversion
- [FIND_REPLACE_TEXT.md](md/FIND_REPLACE_TEXT.md) - Literal search/replace
- [WYSIWYG_EDIT_MODE.md](md/WYSIWYG_EDIT_MODE.md) - ContentEditable interface
- [EDIT_MODE_ARCHITECTURE.md](md/EDIT_MODE_ARCHITECTURE.md) - Edit mode technical details
- [CLICK_TO_EDIT_CURSOR_POSITIONING.md](md/CLICK_TO_EDIT_CURSOR_POSITIONING.md) - Cursor mapping
- [F3_SELECTION_HIGHLIGHT.md](md/F3_SELECTION_HIGHLIGHT.md) - F3 selection behavior

#### Advanced Features
- [TABLE_ADVANCED.md](md/TABLE_ADVANCED.md) - Pipe tables, rowspan, formatting
- [AI_CELL_INSTRUCTIONS.md](md/AI_CELL_INSTRUCTIONS.md) - AI integration
- [CONVEX_IMAGE_UPLOADS.md](md/CONVEX_IMAGE_UPLOADS.md) - Image storage
- [TEMP_NOTEPAD_FEATURE.md](md/TEMP_NOTEPAD_FEATURE.md) - Scratch pad

#### Navigation & UI
- [UX_NAVIGATION.md](md/UX_NAVIGATION.md) - Sidebar, sub-sheets, shortcuts
- [KEYBOARD_SHORTCUTS.md](md/KEYBOARD_SHORTCUTS.md) - Complete shortcut reference

#### System & Architecture
- [CORE_SYSTEMS.md](md/CORE_SYSTEMS.md) - Font system, performance
- [RICH_MARKDOWN_EDITING.md](md/RICH_MARKDOWN_EDITING.md) - Rich editing patterns
- [CANVAS_BASED_EDITOR.md](md/CANVAS_BASED_EDITOR.md) - Canvas rendering (archived)

### 🤖 AI API Documentation
- **[AI_API.md](AI_API.md)** - REST endpoints for AI agents

---

## For AI Agents

### Web-Based AI Agents (ChatGPT, Claude, etc.)
**Upload this ONE file for complete project understanding:**
📄 **[md/core/AI_CONTEXT.md](md/core/AI_CONTEXT.md)**

This single comprehensive reference contains:
- Complete tech stack
- Project structure with file purposes
- Feature→File mapping (where every feature is implemented)
- Entry points (where major flows start)
- Diagnostic commands (what CLI commands to run)
- 'Where Is?' lookup (common questions answered)
- Critical invariants (rules that must never be violated)
- Common gotchas (things that commonly break)

**You do NOT need to read any other documentation.** AI_CONTEXT.md is specifically designed to give you full system understanding in one file.

### Local AI Assistants (Already in Project)
You have access to all documentation. Start with:
1. [md/changelog/RECENT.md](md/changelog/RECENT.md) - Understand current work
2. [md/core/AI_CONTEXT.md](md/core/AI_CONTEXT.md) - System overview
3. [md/incidents/PROBLEMS_AND_FIXES.md](md/incidents/PROBLEMS_AND_FIXES.md) - Learn from past issues
4. Feature-specific docs in `md/` as needed

---

## Project Structure

```
5018_cell/
├── README.md                    ← You are here
├── app.py                       ← Flask backend
├── export_static.py             ← Static HTML generator
├── requirements.txt             ← Python dependencies
├── data.json                    ← Sheets content (symlinked)
├── custom_syntaxes.json         ← User-defined color markers
├── quick_texts.json             ← Reusable text snippets
├── syntax_replace_pins.json     ← Find/replace patterns
├── AI_API.md                    ← AI endpoints reference
│
├── templates/
│   └── index.html               ← Main UI shell
│
├── static/
│   ├── script.js                ← Core logic (~11k lines)
│   ├── style.css                ← Application styling
│   ├── markdown_parser.js       ← Shared markdown parser
│   ├── recent_edits.js          ← Bookmark management
│   ├── temp_notepad.js          ← Notepad feature
│   ├── convex_image_uploads.js  ← Image upload
│   ├── app_icon.png             ← App icon
│   └── favicon.svg              ← Favicon
│
└── md/                          ← Documentation
    ├── README.md                ← Documentation index
    ├── core/                    ← Current architecture truth
    │   ├── AI_CONTEXT.md        ⭐ Single source for AI agents
    │   ├── ARCHITECTURE.md      ← System design
    │   ├── FEATURES.md          ← Feature catalog
    │   └── UI_UX.md             ← UI patterns
    ├── changelog/               ← Historical development
    │   ├── RECENT.md            ← Last 5 sessions
    │   └── DEV.md               ← Complete dev log
    ├── incidents/               ← Problem resolution
    │   └── PROBLEMS_AND_FIXES.md ← Bug fixes
    └── [feature specs...]       ← Detailed documentation
```

---

## Key Technologies

- **Backend:** Python Flask 3.1.3
- **Frontend:** Vanilla JavaScript (ES6+), ~11k lines
- **Markdown:** Custom parser + marked.js (optional)
- **Math:** KaTeX 0.16.9
- **PDF:** jsPDF + html2canvas
- **Storage:** JSON with atomic writes
- **Images:** Convex Cloud storage

---

## Development Workflow

### Before Making Changes
1. Read **[md/changelog/RECENT.md](md/changelog/RECENT.md)** - Understand current state
2. Read **[md/core/AI_CONTEXT.md](md/core/AI_CONTEXT.md)** - System overview
3. Check **[md/incidents/PROBLEMS_AND_FIXES.md](md/incidents/PROBLEMS_AND_FIXES.md)** - Learn from past issues

### Making Changes
1. Update **`static/markdown_parser.js`** first (shared parser)
2. Maintain parity in **`export_static.py`**
3. Test in both Raw and Visual modes
4. Validate syntax: `node --check`, `python -m py_compile`

### After Changes
1. Update **[md/changelog/RECENT.md](md/changelog/RECENT.md)** (append to top)
2. Document bugs in **[md/incidents/PROBLEMS_AND_FIXES.md](md/incidents/PROBLEMS_AND_FIXES.md)**
3. Update **[md/core/AI_CONTEXT.md](md/core/AI_CONTEXT.md)** if architecture changed
4. Test export: `python export_static.py`
5. Commit: Wait for "commit" command, update docs first, then Git

---

## Diagnostic Commands

### Quick Health Check
```bash
# Check data file
python -c "import json; print(f\"Sheets: {len(json.load(open('data.json'))['sheets'])}\")"

# Test backend
curl http://localhost:5000/api/data | python -m json.tool | head -n 20

# Validate JS
node --check static/script.js

# Validate Python
python -m py_compile app.py
```

See [md/core/AI_CONTEXT.md](md/core/AI_CONTEXT.md) for complete diagnostic command reference.

---

## Quick Feature Reference

### Keyboard Shortcuts
- **F1** - Quick navigation
- **F2** - Recent sheets
- **F3** - Quick formatter / Word selection
- **F4** - Find & replace syntax
- **Ctrl+H** - Find & replace text
- **Ctrl+D** - Single row view
- **Alt+N** - Add row at top
- **Ctrl+Alt+Arrow** - Multi-cursor

See [md/KEYBOARD_SHORTCUTS.md](md/KEYBOARD_SHORTCUTS.md) for complete reference.

### Markdown Syntax
- `**bold**`, `__italic__`, `~~strikethrough~~`
- `==highlight==`, `!!warning!!`, `??question??`
- `@@color@@text@@`, `{fg:red}`, `{bg:yellow}`
- `\(math\)`, `$$display math$$`
- `![alt](url)`, `[text](url)`
- `|table|pipes|`, `^^` rowspan
- `- list`, `-- nested`, `--- deeper`

See [md/MARKDOWN_SPECIAL.md](md/MARKDOWN_SPECIAL.md) for complete reference.

---

## Contact & Paths

- **Project:** `C:\@delta\ms1\flask\5018_cell\`
- **Data:** `C:\@delta\db\5018_cell\data.json` (symlinked)
- **Export:** `C:\@delta\output\5018_output\cell_data_viewer.html`
- **Docs:** `md/` folder

---

## License & Credits

Built by Nahid Rahman for personal use. Uses open-source libraries (Flask, KaTeX, marked.js, jsPDF).

---

**For complete system understanding, start with [md/core/AI_CONTEXT.md](md/core/AI_CONTEXT.md) ⭐**

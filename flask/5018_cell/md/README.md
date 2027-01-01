# Documentation Index

This folder contains all project documentation organized by category.

---

## 📘 Core Documentation (`core/`)
**Current architecture truth - START HERE**

### ⭐ For AI Agents: Upload This ONE File
**[core/AI_CONTEXT.md](core/AI_CONTEXT.md)** - Single comprehensive reference containing:
- Complete tech stack and project structure
- Feature→File mapping tables
- Diagnostic commands for investigation
- Entry points for all major flows
- 'Where Is?' quick reference lookup
- Critical invariants (rules that must never be violated)
- Common gotchas (things that commonly break)

**Web-based AI agents can understand the entire project by uploading ONLY this file.**

### Other Core Documentation
- **[core/ARCHITECTURE.md](core/ARCHITECTURE.md)** - System components, data flow, view modes
- **[core/FEATURES.md](core/FEATURES.md)** - Complete feature catalog with file locations
- **[core/UI_UX.md](core/UI_UX.md)** - Layout structure, modals, visual feedback

---

## 📅 Changelog (`changelog/`)
**Historical development - track progress over time**

- **[changelog/RECENT.md](changelog/RECENT.md)** - Last 5 development sessions with timestamps
- **[changelog/DEV.md](changelog/DEV.md)** - Complete development log (original dev.md)

---

## 🔧 Incidents (`incidents/`)
**Problem resolution history - learn from past fixes**

- **[incidents/PROBLEMS_AND_FIXES.md](incidents/PROBLEMS_AND_FIXES.md)** - Bug fixes with root causes

---

## 📖 Feature Documentation (this folder)
**Detailed feature specifications**

### Markdown & Formatting
- **[MARKDOWN_SPECIAL.md](MARKDOWN_SPECIAL.md)** - Custom markdown syntax reference
- **[MARKDOWN_MODES.md](MARKDOWN_MODES.md)** - View modes (Raw, Visual, Standard)
- **[MARKDOWN_PARSER.md](MARKDOWN_PARSER.md)** - Parser architecture
- **[CUSTOM_SYNTAX.md](CUSTOM_SYNTAX.md)** - User-defined color markers
- **[KATEX_MATH.md](KATEX_MATH.md)** - LaTeX math rendering
- **[IMAGE_MARKDOWN.md](IMAGE_MARKDOWN.md)** - Inline image syntax
- **[SEPARATOR_BACKGROUND_COLOR.md](SEPARATOR_BACKGROUND_COLOR.md)** - Separator colors

### Cell Features
- **[CELL_FEATURES.md](CELL_FEATURES.md)** - Cell-specific features
- **[CELL_JUSTIFY_ALIGN.md](CELL_JUSTIFY_ALIGN.md)** - Text justification
- **[CELL_PDF_EXPORT_FEATURE.md](CELL_PDF_EXPORT_FEATURE.md)** - PDF export
- **[TEXT_STROKE.md](TEXT_STROKE.md)** - Text outline/stroke
- **[HIDDEN_CONTENT.md](HIDDEN_CONTENT.md)** - Collapsible content

### Editing Tools
- **[EDITING_EXTENSIONS.md](EDITING_EXTENSIONS.md)** - Multi-term search, line tools
- **[FIND_REPLACE_SYNTAX.md](FIND_REPLACE_SYNTAX.md)** - Pattern-based conversion
- **[FIND_REPLACE_TEXT.md](FIND_REPLACE_TEXT.md)** - Literal search/replace
- **[WYSIWYG_EDIT_MODE.md](WYSIWYG_EDIT_MODE.md)** - ContentEditable interface
- **[EDIT_MODE_ARCHITECTURE.md](EDIT_MODE_ARCHITECTURE.md)** - Edit mode technical details
- **[CLICK_TO_EDIT_CURSOR_POSITIONING.md](CLICK_TO_EDIT_CURSOR_POSITIONING.md)** - Cursor mapping
- **[F3_SELECTION_HIGHLIGHT.md](F3_SELECTION_HIGHLIGHT.md)** - F3 selection behavior
- **[F10_MULTI_MATCH_FIX.md](F10_MULTI_MATCH_FIX.md)** - F10 multiple match handling

### Advanced Features
- **[TABLE_ADVANCED.md](TABLE_ADVANCED.md)** - Pipe tables, rowspan, formatting
- **[TABLE_ROWSPAN.md](TABLE_ROWSPAN.md)** - Rowspan `^^` syntax
- **[TABLE_UPDATE.md](TABLE_UPDATE.md)** - Table feature updates
- **[AI_CELL_INSTRUCTIONS.md](AI_CELL_INSTRUCTIONS.md)** - AI integration
- **[CONVEX_IMAGE_UPLOADS.md](CONVEX_IMAGE_UPLOADS.md)** - Image storage
- **[TEMP_NOTEPAD_FEATURE.md](TEMP_NOTEPAD_FEATURE.md)** - Scratch pad

### Navigation & UI
- **[UX_NAVIGATION.md](UX_NAVIGATION.md)** - Sidebar, sub-sheets, shortcuts
- **[KEYBOARD_SHORTCUTS.md](KEYBOARD_SHORTCUTS.md)** - Complete shortcut reference

### System & Architecture
- **[CORE_SYSTEMS.md](CORE_SYSTEMS.md)** - Font system, performance
- **[RICH_MARKDOWN_EDITING.md](RICH_MARKDOWN_EDITING.md)** - Rich editing patterns
- **[MARKDOWN_HEIGHT_FIX.md](MARKDOWN_HEIGHT_FIX.md)** - Cell height adjustment

### Test Files
- **[SEPARATOR_BG_TEST.md](SEPARATOR_BG_TEST.md)** - Separator color tests
- **[TABLE_COLOR_TEST.md](TABLE_COLOR_TEST.md)** - Table color tests
- **[TABLE_FORMATTER_TEST.md](TABLE_FORMATTER_TEST.md)** - Pipe table formatter tests
- **[TABLE_ROWSPAN_TEST.md](TABLE_ROWSPAN_TEST.md)** - Rowspan tests
- **[TIMELINE_TEST.md](TIMELINE_TEST.md)** - Timeline layout tests
- **[WORD_CONNECTOR_TEST.md](WORD_CONNECTOR_TEST.md)** - Word connector tests

### Specifications & Archived
- **[COPY_PASTE_FEATURE_SPEC.md](COPY_PASTE_FEATURE_SPEC.md)** - Copy/paste spec
- **[CANVAS_BASED_EDITOR.md](CANVAS_BASED_EDITOR.md)** - Canvas rendering (archived)

---

## How to Use This Documentation

### For AI Agents (Web-Based)
**Upload ONLY:** [core/AI_CONTEXT.md](core/AI_CONTEXT.md) ⭐

This single file gives complete project understanding without reading anything else.

### For Developers (New to Project)
1. Read **[../README.md](../README.md)** - Project overview
2. Read **[core/AI_CONTEXT.md](core/AI_CONTEXT.md)** - Complete system reference
3. Read **[changelog/RECENT.md](changelog/RECENT.md)** - Current work status
4. Explore feature-specific docs in this folder as needed

### For Debugging
1. Check **[incidents/PROBLEMS_AND_FIXES.md](incidents/PROBLEMS_AND_FIXES.md)** - Past issues
2. Use diagnostic commands from **[core/AI_CONTEXT.md](core/AI_CONTEXT.md)**
3. Review **[core/ARCHITECTURE.md](core/ARCHITECTURE.md)** - System design

### For Adding Features
1. Read **[core/FEATURES.md](core/FEATURES.md)** - Locate existing implementation
2. Follow patterns in **[core/ARCHITECTURE.md](core/ARCHITECTURE.md)**
3. Update **[core/AI_CONTEXT.md](core/AI_CONTEXT.md)** after changes
4. Document in **[changelog/RECENT.md](changelog/RECENT.md)**

---

## Documentation Structure Philosophy

### Separation of Concerns
- **core/** - Current truth (what the system IS now)
- **changelog/** - History (how it GOT here)
- **incidents/** - Lessons (what went WRONG and how we fixed it)
- **md/** - Specs (DETAILED feature documentation)

### Why AI_CONTEXT.md is Special
Web-based AI agents can't browse file systems or follow links efficiently. They need ONE file that contains:
- Complete architecture overview
- Exact file locations for every feature
- Diagnostic commands to run
- Critical rules and gotchas

**AI_CONTEXT.md is that ONE file.** Upload it to ChatGPT, Claude, or any web AI, and they instantly understand the entire project.

---

**Quick Links:**
- [Project Root README](../README.md)
- [AI Context (START HERE)](core/AI_CONTEXT.md) ⭐
- [Architecture](core/ARCHITECTURE.md)
- [Features](core/FEATURES.md)
- [Recent Work](changelog/RECENT.md)
- [Problems & Fixes](incidents/PROBLEMS_AND_FIXES.md)

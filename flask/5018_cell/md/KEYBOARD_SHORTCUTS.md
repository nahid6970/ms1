# Keyboard Shortcuts Reference

Complete guide to all keyboard shortcuts available in the application.

---

## 🎯 Navigation & Sheet Management

| Shortcut | Description |
|----------|-------------|
| **F1** | Open Quick Navigation popup (Categories & Sheets) |
| **F2** | Open Recent Sheets popup (with pinning support) |
| **F4** | Toggle top ribbons (hide/show header controls) |
| **Alt+M** | Toggle between current and previous sheet |
| **Alt+N** | Add new row to current sheet |
| **Tab** | Move to next cell (in cell editing mode) |
| **Shift+Tab** | Move to previous cell (in cell editing mode) |

---

## ✏️ Text Editing & Formatting

### Basic Editing
| Shortcut | Description |
|----------|-------------|
| **F3** | In edit mode, open the Quick Markdown Formatter; outside edit mode, quick-press to select the hovered word/span or hold to open the formatter |
| **Shift+Click syntax marker** | Open F3 to replace that syntax wrapper with another syntax |
| **Alt+Click syntax marker** | Remove that syntax wrapper while keeping its text |
| **Ctrl+C / Ctrl+X** | Copy / cut the active F3-selected text outside edit mode |
| **Ctrl+V** | Replace the active F3-selected text with plain clipboard text outside edit mode |
| **F8** | Search word under cursor/selection and copy to clipboard |
| **F9** | Swap two words separated by space/comma (with text selected) |
| **Ctrl+S** | Save data (manual save) |
| **Alt+N** | Quick add row |

### Quick Formatter (F3) Features
When text is selected, press F3 to open the formatter with these options:
- Applying a format to a one-line cell saves the syntax immediately, just like applying it in a multiline cell.
- **Bold** (`**text**`)
- **Italic** (`@@text@@`)
- **Underline** (`__text__`)
- **Strikethrough** (`~~text~~`)
- **Heading** (`##text##`)
- **Code** (`` `text` ``)
- **Superscript** (`^text^`)
- **Subscript** (`~text~`)
- **Highlight** (`==text==`)
- **Red highlight** (`!!text!!`)
- **Blue highlight** (`??text??`)
- **Links** (`{link:url}text{/}`)
- **Colors** (custom foreground/background)
- **Border box** (`#R#text#/#`)
- **Variable font size** (`#2#text#/#`)
- **Square root** (`\(\sqrt{text}\)`)
- **Smart math** (converts fractions to LaTeX)
- **Superscript** (`^text^`)
- **Subscript** (`~text~`)
- **📊 Format pipe table** - Auto-align table columns
- **🧹 Remove formatting** - Strip all markdown syntax
- **ABC/abc/Abc/বাং** - Change text case (UPPER/lower/Proper/Bangla Phonetic)
- **১২৩** - Convert English digits (0–9) to Bangla digits (০–৯) in selection (non-digit characters unchanged)
- **Lines ↔ Comma** - Convert between formats
- **🔍 Search in Google** - Search selected text
- **🎯 Select all matching** - Multi-cursor for all occurrences
- **🔄 Find & Replace Syntax** - Replace syntax patterns in entire cell
- **🔍➡️ Find & Replace Text** - Simple text search and replace in cell
- **🛠️ Syntax Inspector** - Inspect nested syntaxes and reorder them

### Outside-Edit F3 Behavior
When the mouse is over rendered cell text and the cell is not being edited:
- A quick **F3** press marks the hovered word for formatting.
- Press **F3** on a second word in the same cell to extend the marked span.
- Use **Ctrl+C** to copy the selected source text, or **Ctrl+X** to copy and remove it from the cell.
- Use **Ctrl+V** to replace the selected text with plain clipboard text, including newlines.
- Use **Ctrl+Arrow** to expand the active F3 selection. At hidden Markdown markers (e.g. `**`), **Ctrl+Left** and **Ctrl+Right** step separately through the visible character, the hidden syntax, and the adjacent space/character.
- Use **Ctrl+L** to select the complete raw Markdown line containing the active F3 selection; the line break is excluded.
- Use plain **Arrow** keys to move a collapsed selection. For a selected range, **Left** contracts its right edge and **Right** contracts its left edge. Shift does not expand the virtual F3 selection.
- The F3 selection indicator shows the selected source range in brackets, with nearby Markdown syntax visible; hover it for the raw Markdown context.
- The blue preview highlight marks the selected visible text. If its extent looks different from the text that gets formatted, the raw source selection is still what the formatter applies; see [F3 Selection and Preview Highlight](F3_SELECTION_HIGHLIGHT.md).
- When clicking rendered text to edit, the app matches nearby text and its occurrence in the edit layout, keeping the caret at the clicked screen position through table reflow. On exit, it keeps the caret in that screen position when the text can be matched.
- When the selection is inside a supported Markdown format, link, or configured custom syntax, click either revealed syntax marker in the cell to include the whole wrapped span; click it again to restore the text-only selection. Applying that same format to the included span removes its wrapper.
- Nested syntax markers are stacked by wrapper depth so each pair remains visible and clickable.
- Syntax marker controls are aligned to their matching rendered text when raw syntax offsets do not line up with the preview.
- Hold **Shift** and left-click a revealed syntax marker to open the F3 Quick Formatter for that wrapped text; choosing another format replaces the existing wrapper.
- Hold **Alt** and left-click a revealed syntax marker to remove that wrapper while keeping its text. A normal click still includes or excludes the wrapper from the selection.
- Hold **F3** for 400 ms or longer to open the Quick Formatter for the marked span.
- Formatting a marked span updates the cell and preview while keeping focus in the rendered cell view; it does not move the caret into the hidden cell input.
- The old **F10** hover-selection shortcut has been replaced by the outside-edit **F3** selection flow.

---

## 🎨 Multi-Cursor Editing

### Select Next Occurrence (Ctrl+Shift+D)
**Mode:** Raw mode only (📄 button)

| Shortcut | Description |
|----------|-------------|
| **Ctrl+Shift+D** | Select next occurrence of selected text |
| **Ctrl+Shift+D** (repeat) | Add more occurrences to selection |
| **Home** | Move all cursors to line start (consolidates per line) |
| **End** | Move all cursors to line end (consolidates per line) |
| **Arrow keys** | Move all cursors |
| **Type** | Replace all selected occurrences |
| **Escape** | Exit multi-cursor mode |

### Multi-Line Cursors (Ctrl+Alt+Arrows)
**Mode:** Raw mode and Visual mode

| Shortcut | Description |
|----------|-------------|
| **Ctrl+Alt+Down** | Add cursor on line below |
| **Ctrl+Alt+Up** | Add cursor on line above |
| **Arrow Left/Right** | Move all cursors left/right |
| **Home** | Move all cursors to line start |
| **End** | Move all cursors to line end |
| **Shift+Arrow** | Extend selection on all lines |
| **Shift+Home** | Select from cursor to line start on all lines |
| **Shift+End** | Select from cursor to line end on all lines |
| **Ctrl+Space** | Move cursors to next word boundary |
| **Type** | Insert text at all cursor positions |
| **Backspace/Delete** | Delete at all cursor positions |
| **Escape** | Exit multi-line cursor mode |

---

## 📝 Line Manipulation

| Shortcut | Description |
|----------|-------------|
| **Alt+Up** | Move selected lines up in Raw Mode or Visual Mode |
| **Alt+Down** | Move selected lines down in Raw Mode or Visual Mode |
| **Ctrl+D** | Duplicate current line |
| **Ctrl+Shift+K** | Delete current line |

---

## 🔍 Search & Replace

| Shortcut | Description |
|----------|-------------|
| **Ctrl+F** | Focus search box |
| **F8** | Search word under cursor and copy to clipboard |
| **Ctrl+Shift+D** | Select next occurrence (multi-cursor) |

---

## 📄 Raw Mode vs Markdown Preview Mode

### Toggle Modes
| Shortcut | Description |
|----------|-------------|
| **📄 Button** | Toggle Raw Mode (show markdown syntax) |

### Mode-Specific Features

**Raw Mode (📄 enabled):**
- See all markdown syntax
- Multi-cursor features work (Ctrl+Shift+D, Ctrl+Alt+arrows)
- Direct text editing
- Cell height adjusts to content

**Markdown Preview Mode (default):**
- See rendered markdown
- Click-to-edit with cursor positioning
- Links are clickable (don't enter edit mode)
- F3 formatter works
- F9 word swap works
- Alt+Up/Down line moves work and persist after refresh
- Ctrl+Alt+arrows work directly in Visual Mode
- Ctrl+Shift+D and Select All Matching also auto-switch to Raw Mode when needed

---

## 🎯 Context Menu Actions

**Right-click on cell:**
- Set cell color
- Set text color
- Set font size
- Set sort rank
- **Copy Sheet Index** (📋) - Copy the active sheet's index for internal linking
- Clear formatting
- Export cell to PDF

**Right-click on column header:**
- Rename column
- Delete column
- Set column color
- Set column text color

---

## 💡 Tips

1. **Multi-cursor consolidation:** When using Ctrl+Shift+D with multiple occurrences on the same line, pressing Home or End will consolidate to one cursor per line.

2. **F3 Formatter scroll:** The scroll position is maintained when applying formatting with F3.

3. **Word boundaries:** Ctrl+Space in multi-line cursor mode moves to the next space or special character.

4. **Selection visualization:** Multi-line cursors show blue selection highlights on all lines except the last (which shows native selection).

5. **Raw mode for advanced editing:** Switch to raw mode (📄) for multi-cursor features and direct syntax editing.

6. **Link clicking:** In markdown preview mode, click links to open them without entering edit mode.

7. **F2 Pinned Sheets:** Click the 📌 icon in the F2 popup to keep your favorite sheets at the top of the list forever.

---

## 🚫 Disabled Browser Shortcuts

These shortcuts are intercepted to prevent browser defaults:
- **Ctrl+Shift+D** - Prevented (Chrome bookmark shortcut)
- **Ctrl+Alt+Arrows** - Prevented (Windows screen rotation)
- **F9** - Prevented (browser default)

---

*Last updated: 2026-06-14*

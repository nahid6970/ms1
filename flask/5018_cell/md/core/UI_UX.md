# User Interface & UX Patterns

## Layout Structure

### Main Container
```
.container
├── .sheet-tabs           # Top navigation bar
│   ├── .btn-menu         # ☰ Sidebar toggle
│   ├── .current-sheet-info
│   │   ├── .current-sheet-title   # Active sheet name
│   │   ├── .current-category-title # Category label
│   │   └── .current-sheet-actions # ⋮ + ✦ # buttons
│   └── .sheet-controls
│       ├── .search-box   # Search input + voice button
│       ├── #btnLastEdited  # 🕒 Bookmarks
│       ├── #btnTempNotepad # 📝 Notepad
│       ├── image upload button
│       └── ⚙️ Settings
├── .toolbar              # Feature toggles
│   ├── ⬇️ Add Column
│   ├── ➡️ Add Row
│   ├── ↩️ Wrap Toggle
│   ├── #️⃣ Row Numbers Toggle
│   ├── 📝 Raw Mode Toggle
│   ├── 👁️ Visual Mode Toggle
│   ├── 📌 Sticky Edit Toggle
│   ├── 👁️ Toggle Collapsibles
│   └── 📋 Copy Sheet Content
├── #sidebar              # Category/sheet tree
├── .subsheet-bar         # Sub-sheet tabs
└── .table-container      # Scrollable table area
    └── #dataTable
        ├── <thead>       # Column headers
        └── <tbody>       # Rows and cells
```

---

## View Modes

### Mode Toggle Button (📄)
**Location:** Toolbar

**States:**
1. **Raw Mode (0):** Show raw inputs, no markdown rendering
2. **Visual Mode (1):** Show markdown previews, inputs transparent
3. **Standard Mode (2):** Clean WYSIWYG appearance

**Toggle:** Click button cycles through modes

### Raw Mode (Mode 0)
**Visual Appearance:**
- Plain `<input>` or `<textarea>` elements
- Markdown syntax visible as text (e.g., `**bold**`)
- No overlays or formatting

**Use Cases:**
- Deep editing
- Debugging syntax
- Bulk text operations
- Fast performance

### Visual Mode (Mode 1)
**Visual Appearance:**
- `.markdown-preview` div overlays input
- Formatted HTML rendered (bold, colors, math, tables)
- Input transparent underneath

**Interaction:**
- Click cell → enter Edit Mode (contentEditable)
- Type → updates through preview
- Blur → exit Edit Mode, render preview

**Use Cases:**
- Reading
- Presenting
- Rich-text editing

### Edit Mode (ContentEditable)
**Trigger:** Click cell in Visual/Standard mode

**Appearance:**
- Preview becomes `contentEditable="true"`
- Adds `.editing` class
- Switches to `highlightSyntax()` rendering
- Syntax markers visible but dimmed (`.syn-marker`)

**Example:**
```
**bold text**  →  **bold text**  (markers dimmed, text bold)
@@red@@text@@  →  @@text@@       (markers dimmed, text red)
```

**Exit:** Blur cell → extract raw text, update input, render preview

---

## Cell Rendering

### Cell Types

#### Plain Text Cell
**Conditions:** No markdown, single line, wrap disabled
**Element:** `<input type="text">`
**Behavior:** Direct text input, no preview

#### Multiline Cell
**Conditions:** Wrap enabled OR multiline content OR has markdown
**Element:** `<textarea>`
**Behavior:** Auto-resize height in wrap mode

#### Markdown Cell (Visual Mode)
**Structure:**
```html
<td>
  <textarea style="opacity: 0">raw content</textarea>
  <div class="markdown-preview">rendered HTML</div>
</td>
```
**Behavior:** Preview overlays input, typing updates both

### Cell States

#### Normal State
- Default styling
- No special borders or backgrounds
- Hover shows light gray background

#### Focused State (Edit Mode)
- Preview becomes contentEditable
- Caret visible (magenta color)
- Word highlight overlay (translucent gold outline)
- Scroll anchoring on entry/exit

#### Selected State (Multi-Select)
- Multiple cells can be selected
- Context menu operations apply to all
- Merge cells requires contiguous selection

#### Merged Cell
- Main cell has `rowspan`/`colspan`
- Hidden cells have `.hidden-cell` class
- Stored in `mergedCells` dict

---

## Modals & Dialogs

### Settings Modal
**Trigger:** ⚙️ button
**Sections:**
- General (font size, grid color, toggles)
- Custom Color Syntax (add/edit/delete markers)
- Quick Text Snippets (reusable text)
- Find/Replace Patterns (syntax pins)
- Keyboard Shortcuts Reference

**Layout:** Tabbed interface, full-height, scrollable sections

### Column Settings Modal
**Trigger:** ⬇️ button → Column name/width/type/colors
**Form Fields:**
- Column name (text)
- Width (px)
- Data type (text/number/date/email)
- Font size (px)
- Font family (dropdown)
- Cell colors (bg/text)
- Header colors (bg/text)
- Header styles (bold/italic/center)

**Actions:** Add Column, Edit Column (when editing existing)

### Cell Context Menu
**Trigger:** Right-click cell
**Layout:** Vertical list of options with icons and checkmarks

**Sections:**
1. Text Formatting (Bold, Italic, Center, Justify, Complete, Superscript)
2. Styling (Colors, Font Size, Font Family, Sort Rank, Clear Formatting)
3. Cell Operations (Merge, Unmerge)
4. Actions (Bookmark, Export PDF, Copy Index)
5. Mode (Standard Markdown)

**Checkmarks:** Indicate current state (bold, center, etc.)

### F3 Quick Formatter
**Trigger:** F3 in edit mode OR F3 hold 400ms outside edit
**Layout:** Grid of formatting buttons

**Buttons:**
- Bold (`**`), Italic (`__`), Strikethrough (`~~`)
- Highlight (`==`), Warning (`!!`), Question (`??`)
- Color (`@@`), BG Color (`{bg:}`)
- Link (`[]()`), Image (`![]()`), Math (`\()`)
- Clear (strip all syntax)

**Interaction:** Click button → wrap selection → close formatter

### F4 Text Replacer
**Trigger:** F4 key
**Fields:**
- Find pattern (text input)
- Replace pattern (text input)
- Side (Left/Right/Both radio buttons)

**Actions:** Apply to current cell

### Ctrl+H Find & Replace
**Trigger:** Ctrl+H key
**Fields:**
- Find text (text input)
- Replace text (text input)
- Case sensitive (checkbox)

**Actions:** Apply to current cell or selection

### Image Upload Modal
**Trigger:** Image upload button (purple icon)
**Sections:**
1. Drop zone (drag-drop or file select)
2. Upload status (progress, success, error)
3. New uploads (thumbnails, copy link, name/size)
4. History toggle button
5. History panel (all uploads, refresh, delete)

**Layout:** Full modal, scrollable history

### Proposal Review Dialog
**Trigger:** CLI agent submits proposal → toast notification
**Layout:** Split view with header/body/footer

**Header:**
- Sheet name and cell reference
- Close button

**Body:**
- Toggle button (Preview ↔ Diff)
- Current Value section (rendered or source)
- Proposed Value section (rendered or source)

**Footer:**
- Reject button (× icon)
- Approve button (✓ icon)

**Interaction:** Approve → apply edit, Reject → discard

---

## Popups & Dropdowns

### Sub-Sheet Dropdown
**Trigger:** ⋮ button in current-sheet-info
**Layout:**
- Search input (top)
- Scrollable items container (dynamic height)
- Each item: drag handle, icon, sheet name

**Features:**
- Real-time search filter
- Parent sheets highlighted (blue border)
- Active sheet highlighted (green background)
- Drag-drop reorder
- Dynamic height (button position to window bottom)

**Positioning:** Fixed, below ⋮ button, Z-index 999999

### Recent Edits Popup
**Trigger:** 🕒 button
**Layout:** List of bookmarked cells with timestamp

**Items:**
- Sheet name
- Cell reference (row, col)
- Preview of cell content (first 50 chars)
- Timestamp

**Interaction:** Click item → jump to cell

### Temporary Notepad Popup
**Trigger:** 📝 button
**Layout:** Simple textarea for quick notes

**Features:**
- Persistent to localStorage
- No save button (auto-save on change)
- Close button

### Tree Context Menu
**Trigger:** Right-click category or sheet in sidebar
**Options:**
- Add Sub-sheet
- Rename Category/Sheet
- Delete Category/Sheet
- Move to Category
- Set Custom Index

**Layout:** Vertical list, positioned at mouse cursor

### Subsheet Tab Context Menu
**Trigger:** Right-click sub-sheet tab
**Options:**
- Rename
- Delete
- Move to Category
- Convert to Top-Level Sheet

**Layout:** Vertical list, positioned at mouse cursor

---

## Sidebar Navigation

### Sidebar Structure
```
#sidebar
├── .sidebar-toolbar
│   └── Add Category button
└── .sidebar-tree
    ├── Category folders
    │   ├── Category name (collapsible)
    │   └── Sheets list
    │       └── Sheet items (click to switch)
    └── Uncategorized sheets
```

### Sidebar States
- **Closed:** Hidden, ☰ button visible
- **Open:** Visible over table, overlay darkens background

### Sidebar Interactions
- **☰ button:** Toggle open/close
- **Overlay click:** Close sidebar
- **Category click:** Expand/collapse folder
- **Sheet click:** Switch to sheet, close sidebar
- **Right-click category:** Show context menu
- **Right-click sheet:** Show context menu

---

## Toolbar Controls

### Toggle Buttons
**Visual:** Checkbox with icon label
**States:** Checked (enabled), Unchecked (disabled)

**Examples:**
- ↩️ Wrap Toggle → Enable/disable text wrapping
- #️⃣ Row Numbers → Show/hide row numbers
- 📝 Raw Mode → Force raw mode (always show inputs)
- 👁️ Visual Mode → Cycle view modes
- 📌 Sticky Edit → Keep edit mode on blur

### Action Buttons
**Visual:** Icon-only or icon+text
**Behavior:** Click to execute action

**Examples:**
- ⬇️ Add Column → Open column settings modal
- ➡️ Add Row → Prompt for row count, add at top
- 👁️ Toggle Collapsibles → Show/hide hidden `{{}}` content
- 📋 Copy Sheet Content → Copy all visible cells to clipboard

---

## Search & Filter

### Search Box
**Location:** Sheet controls (top right)
**Components:**
- Text input (type to search)
- ⇅ Move Matches button (appears when matches found)
- × Clear button
- Microphone button (voice search)

### Search Behavior
- **Input:** Type search term
- **Matching:** Highlight cells containing term
- **Navigation:** Tab through matches
- **Move:** Click ⇅ to move matched rows to top
- **Clear:** Click × to reset

### Voice Search
- **Left-click:** Start recognition (current language)
- **Right-click:** Toggle language (English ↔ Bengali)
- **Icon states:** Default, listening, interim, final

---

## Visual Feedback

### Toast Notifications
**Purpose:** Temporary success/error/info messages
**Location:** Top-right corner
**Duration:** 3 seconds (auto-dismiss)

**Examples:**
- "Data saved" (success)
- "Column added" (success)
- "Row deleted" (info)
- "Error saving data" (error)

**Styling:** Green (success), red (error), blue (info)

### Loading Indicators
**Load Time Indicator:**
- Location: Sheet controls
- Format: "⏱️ 0.45s"
- Shows page load performance

**Row Count Indicator:**
- Location: Sheet controls
- Format: "#️⃣ 125"
- Shows total rows in current sheet

### Hover Effects
**Cells:**
- Light gray background on hover
- Cursor changes to pointer in Visual mode

**Buttons:**
- Background color change
- Border color change (for bordered buttons)
- Transform/scale for some buttons

**Links:**
- Underline on hover
- Color change

---

## Accessibility

### Keyboard Navigation
- **Tab:** Move between focusable elements
- **Shift+Tab:** Move backward
- **Enter:** Activate button or link
- **Esc:** Close modal or exit mode
- **Arrow keys:** Navigate cells (in single row mode)

### ARIA Labels
- Modals have `role="dialog"` and `aria-modal="true"`
- Search inputs have `aria-label`
- Buttons have `aria-label` or `title` for icons

### Focus Management
- Modals auto-focus first input on open
- Focus returns to trigger element on close
- Tab trapped within modal when open

---

## Responsive Design

### Mobile Adaptations
- Reduced padding on small screens
- Touch-friendly button sizes
- Sidebar full-width on mobile
- Modals full-height on mobile

### Tablet Adaptations
- Adjusted toolbar layout
- Collapsible sub-sheet tabs
- Sidebar overlay instead of push

### Desktop Optimizations
- Multi-column toolbar
- Wider modals
- Sidebar can be persistent

---

## Color System

### App Theme
- **Primary:** #007bff (blue)
- **Success:** #28a745 (green)
- **Warning:** #ffc107 (yellow)
- **Danger:** #dc3545 (red)
- **Dark:** #333333
- **Light:** #f8f9fa
- **Border:** #dddddd (configurable via settings)

### Cell Colors
- **Default BG:** #ffffff
- **Default Text:** #000000
- **Header BG:** #f8f9fa
- **Header Text:** #333333
- **Selected:** #e7f3ff
- **Hover:** #f0f0f0

### Edit Mode Colors
- **Caret:** Magenta (#ff00ff)
- **Word Highlight:** Translucent gold outline
- **Syntax Markers:** Dimmed gray

### F3 Indicator
- **Background:** #0f2e20 (dark green)
- **Border:** #00ff9d (bright green)
- **Text:** #e0e0e0 (light gray)

---

## Animation & Transitions

### Modal Animations
- **Open:** Fade in + scale from 0.9 to 1
- **Close:** Fade out + scale from 1 to 0.9
- **Duration:** 0.2s

### Button Hover
- **Transition:** 0.2s ease
- **Properties:** background-color, border-color, transform

### Dropdown Slide
- **Open:** Slide down from top
- **Close:** Slide up to top
- **Duration:** 0.3s

### Cell Highlight
- **Fade in:** 0.3s
- **Fade out:** 0.3s
- **Color transition:** 0.2s

---

## Z-Index Hierarchy
1. **Base layer (0):** Table, inputs, textareas
2. **Preview layer (1):** .markdown-preview
3. **Sticky headers (10):** th elements
4. **Context menus (10000):** Cell context menu
5. **Modals (10001):** Settings, column settings, formatters
6. **Overlays (9999):** Sidebar overlay
7. **Dropdowns (999999):** Sub-sheet dropdown
8. **Toasts (100000):** Toast notifications
9. **Word highlight (5):** F3 caret word overlay
10. **Edit Mode (2):** .markdown-preview.editing

---

## Scrolling Behavior

### Table Container
- **Overflow:** auto (both axes)
- **GPU acceleration:** will-change: scroll-position
- **Isolation:** contain: strict
- **Listener:** Passive scroll events

### Sticky Headers
- **Position:** sticky, top: 0
- **GPU layer:** transform: translateZ(0)
- **Promotion:** will-change: transform

### Edit Mode Anchoring
- **On entry:** Save caret screen position, adjust scroll to keep at same position
- **On exit:** Save cell top position, adjust scroll after re-render

### Cell Auto-Resize
- **Wrap mode:** Textarea grows with content (autoResizeTextarea)
- **No wrap:** Fixed height based on font size
- **Markdown:** Preview and input heights synced (adjustCellHeightForMarkdown)

---

## Related Documentation
- [ARCHITECTURE.md](ARCHITECTURE.md) - System design
- [FEATURES.md](FEATURES.md) - Feature catalog
- [AI_CONTEXT.md](AI_CONTEXT.md) - Single source AI reference
- [../UX_NAVIGATION.md](../UX_NAVIGATION.md) - Navigation patterns
- [../KEYBOARD_SHORTCUTS.md](../KEYBOARD_SHORTCUTS.md) - Shortcut reference

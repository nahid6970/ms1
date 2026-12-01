# UX & Navigation Improvements

## F1 Quick Navigation Window
**Purpose:** Reorder categories and sheets via a cyberpunk-themed modal.
**Features:**
- Category context menus (Rename, Set Colors, Delete, Add).
- Sheet context menus (Rename, Set Colors, Move to Category, Delete).
- Drag and drop reorganization.
- Search modes (🔍 Category, * All Sheets, # Content).
- **Category Colors**: Right-click any category to set custom background and text colors. These colors apply **strictly** to the F1 window and Sidebar tree items for organizational visual grouping.
- **CSS:** `.f1-popup`, `.f1-search-mode-toggle`, `.f1-category-title`.

## Recent Sheets Popup (F2)
**Purpose:** Quick navigation to recently viewed sheets via a compact, minimalist interface.
**Features:**
- **Pinning:** Click the 📌 icon next to any sheet to pin it to the top of the list. Pinned sheets stay at the top regardless of recency.
- **Recency Sorting:** Unpinned sheets are sorted by how recently they were visited.
- **Compact UI:** Removed unnecessary headers and reduced padding for a streamlined, cyberpunk-themed look.
- Filter by **Sheet Name** or **Nickname**.
- Current sheet highlight.
- Sub-sheet indicators: `Sheet Name [Parent Name]`.
- **Functions:** `openF2Popup()`, `populateF2RecentSheets()`, `togglePinSheet()`.

## Quick Formatter (F3)
**Purpose:** Instant text formatting for selected text in cells.
**Layout Groups:**
1. Text Formatting (Bold, Italic, H, H+, S, W, □, T, Code)
2. Utilities (Link, Search, Search+, Sort Lines, 📊, ➡️, ⬇️, 🎯, 🧹)
3. Advanced (Hide Text 👁️, Correct Answer ✓)
4. Math (Superscript, Subscript, Square Root, Fraction)
5. Text Case (abc, ABC, Abc)
6. Quick Highlights (Custom Syntaxes automatically added here)

## Search Word Under Cursor (F8)
**Purpose:** Speed up searching by adding a word to the search box via hover or cursor position.
**Features:**
- **Hover-Pick:** Hover over any word and press **F8** to add it to the search.
- **Auto-Cleanup:** Strips syntax markers (`**`, `!!`, etc.) automatically.
- **Cross-Mode:** Works perfectly in both Parsed and Raw viewing modes.
- **Implementation:** `handleKeyboardShortcuts` (F8).

## Toolbar Utilities
### Temporary Notepad (📝)
**Purpose:** A persistent scratchpad for quick notes that survive page refreshes but are not saved to the sheet.
**Features:**
- **Toggle:** Click 📝 icon in the toolbar.
- **Behavior:** Dedicated popup with resizeable textarea.
- **Persistence:** Autosaves to `localStorage`.
- **Interaction:** Closes when clicking outside or opening other popups.

### Bookmark / Recent Edits (🕒)
**Purpose:** View and jump to recently edited cells from other sheets.
**Features:**
- **Toggle:** Click 🕒 icon.
- **Direct Edit:** Edit cell content directly within the popup.
- **Sync:** Updates in real-time as data changes.

## Markdown View Modes (📝 & 👁️/✨)
**Purpose:** Switch between different levels of markdown rendering and syntax visibility.
**Modes:**
1.  **Raw Mode (📝):** Displays raw text including tags (e.g., `**text**`) in standard inputs.
2.  **Visual Mode:** Renders HTML. Click to cycle between:
    *   **Standard (👁️):** Focus reveals dimmed syntax markers.
    *   **Clean (✨):** Focus hides all syntax markers (True WYSIWYG).
**Behavior:**
- **Toggle Raw:** Click 📝 to switch to source code view.
- **Cycle Visual:** Click or Right-click to switch between Standard and Clean modes.
- **Indicators:** Icon changes (👁️ vs ✨) and Clean mode adds a magenta glow.
- **Tooltips:** Hover over buttons to see the current active mode name.
- **Persistence:** Remembers selection via `localStorage.markdownPreviewMode`.
- **See Also:** [Markdown View Modes](md/MARKDOWN_MODES.md) for technical details.

## Swap Position (F9)
**Purpose:** Swap two words/phrases separated by a delimiter (space, tab, comma) while preserving alignment.
**Implementation:** `handleKeyboardShortcuts` (F9).

## Sub-Sheet Hierarchy
**Purpose:** Organize sheets in a parent-child structure.
**UI Elements:**
- **Action Pill**: A subtle container next to the main sheet title containing:
  - **Menu Button (⋮)**: Opens a compact dropdown showing the parent and all sibling sub-sheets. Automatically hides if no sub-sheets exist.
  - **Quick Add (+)**: Instant creation of a new sub-sheet under the current parent.
- **Compact Dropdown**: A cyberpunk-themed (dark green/black) menu matching the F2 aesthetic. Supports right-click management (Rename, Delete, Colors) directly from the list.
- **Search Bar**: A built-in search input at the top of the dropdown allows for real-time filtering of sub-sheets. It automatically receives focus when the menu is opened.
- **Flexible Height**: The dropdown dynamically adjusts its height based on the available space to the bottom of the window, automatically showing a scrollbar when content exceeds the viewable area.
- **Inheritance**: Sub-sheets inherit custom background/text colors from their **Parent Sheet** (if set). They no longer inherit from the Parent Category to avoid UI clutter in the header.
- **Navigation Bar**: Horizontal sub-sheet bar remains available below the toolbar for tabbed navigation.
- Deletion cascade (Parent -> Children).

## UI Aesthetic (Square Design)
The application employs a professional square-edge design. All components including the main container, navigation bars, buttons, and input boxes have a `border-radius: 0` for a sharp, modern appearance.

## Scroll Position Memory
**Purpose:** Remembers scroll position for each sheet.
**Implementation:**
- Stores to `localStorage.sheetScrollPositions`.
- Saves in `switchSheet()` before switch.
- Restores in `switchSheet()` after render (with `setTimeout`).

## Internal Sheet Linking (Interactive TOC)
**Purpose:** Create clickable links between sheets directly within cell content.
**Syntax:**
- **By Name:** `[[S:Sheet Name]]` or `[[S:Sheet Name:Custom Label]]`
- **By Index:** `[[I:Index]]` or `[[I:Index:Custom Label]]` (0-based indexing)
- **By Cell:** `[[C:SheetIndex:Row:Column]]` or `[[C:SheetIndex:Row:Column:Custom Label]]` (0-based row and column; sheet index may be a custom sheet index)
- **Auto-TOC:** `[[TOC]]` - Generates a complete, indented list of all sheets and sub-sheets.
**Features:**
- **Custom Labels:** Use a colon (`:`) after the sheet name or index to specify a display label.
- **Styling:** Links have **no underline** by default. They use `color: inherit`, allowing you to wrap them in custom color syntax (e.g., `{fg:red}[[S:Sheet]]{/}`) to style the link text.
- **Context Menu:** Right-click any cell and select **"Copy Sheet Index"** to quickly get the current sheet's index for use with `[[I:index]]`.
- **Interactivity:** Links work in both the main application and static HTML exports.
- **Cleanup:** Strips markers automatically during search, copy, and plaintext export.

## Navigation & Sidebar
- **Tree View Sidebar:** Collapsible category folders with CSS-based tree lines.
- **Toggle:** Hamburger button (☰) in top-left.
- **Click-Outside-to-Close:** Context menus automatically close on outside clicks.

# Problems & Fixes Log

## [2026-12-23] - Wrong F3 Preview Highlight in Standard Markdown Cells (e.g. `Ctrl+L`)

**Problem:** Pressing `Ctrl+L` in outside-edit F3 mode inside a Standard Markdown cell highlighted the wrong lines/text in `.markdown-preview` (for example, starting from earlier list items instead of the selected `Q90` line).

**Root Cause:**
1. `getPreviewRangeForRawSelection()` relied on `calculateVisibleToRawMap()`, which strips custom app syntax but does **not** strip Standard Markdown syntax rendered by `marked.js` (such as `* ` bullet markers, single `*italic*` markers, `# ` headings, or `> ` blockquotes).
2. KaTeX math elements include hidden `.katex-mathml` DOM nodes whose text was counted alongside `.katex-html` when measuring preview offsets.

Together these shifted the computed visible offset significantly (by ~626 characters before `Q90` in `Oct 2026` `R4C0`), causing `expectedText` matching to miss and fall back to the wrong range.

**Solution:**
1. Added `shouldSkipPreviewNode()` (skipping `.katex-mathml`) and `getPreviewVisibleTextFromRoot()` in `static/script.js`, and reused them across `getRenderedTextOffset()`, `getRenderedWordOccurrenceIndex()`, `createRangeFromVisibleOffsets()`, `findRenderedTextRange()`, and `findRenderedTextRangeByOccurrence()`.
2. Added `getStandardMarkdownExpectedText()` using `marked.parse()` / `marked.parseInline()` plus `applyCustomColorSyntaxesForStandardMarkdown()` so expected text matches what `.standard-markdown-preview` actually renders.
3. Updated `getPreviewRangeForRawSelection()` to match `.standard-markdown-preview` selections directly against the rendered preview text (using occurrence count when duplicated) before falling back to raw-to-visible mapping.

**Files Modified:**
- `static/script.js` — visible text traversal helpers, Standard Markdown expected-text matching, and `Ctrl+L` cleanup.
- `md/F3_SELECTION_HIGHLIGHT.md` and `md/RECENT.md` — updated documentation.

---

## [2026-12-22 18:32] - Refreshing Immediately After Save Breaks `data.json`

**Problem:** Saving and refreshing the page immediately could leave the app blank or break `data.json`, requiring the JSON changes to be reverted.

**Root Cause:** `data.json` (~11 MB, symlinked to `/c/@delta/db/5018_cell/data.json`) and `sheet_active.json` were opened directly with `open(..., 'w')` and without locking. Opening with `'w'` truncates the file before `json.dump()` finishes, so a concurrent refresh could hit `JSONDecodeError` and overlapping saves could interleave and corrupt the file. In addition, the `Ctrl+S` handler displayed a `"Data saved"` toast before `saveData()` completed, and `saveData({ beacon: true })` ignored `navigator.sendBeacon()` returning `false` on large payloads (>64 KB).

**Solution:**
1. Added `atomic_write_json()` in `app.py` to resolve symlinks via `os.path.realpath()`, write to a same-directory temp file, flush and `fsync()`, and swap it into place with `os.replace()` (with short `PermissionError` retries on Windows), cleaning up the temp file on failure.
2. Added `DATA_LOCK` (`threading.RLock`) around `load_data()`, `save_data()`, and `save_active_sheet()`, keeping `export_static.py` outside the lock so refreshes are not blocked by static export.
3. Validated that `POST /api/data` receives a JSON dict with a `sheets` list before writing, and switched the other JSON write routes (`custom_syntaxes`, `quick_texts`, `syntax_replace_pins`, `settings`) to `atomic_write_json()`.
4. Removed the premature `showToast('Data saved', 'success')` from the `Ctrl+S` handler in `static/script.js` and fell back to `fetch` when `navigator.sendBeacon()` returns `false`.

**Files Modified:**
- `app.py` — `atomic_write_json()`, `DATA_LOCK`, payload validation, and atomic JSON writes across routes
- `static/script.js` — wait for `saveData()` toast on `Ctrl+S` and fallback when `sendBeacon()` fails

---

## [2026-11-21 21:12] - Proposal Review Preview Dialog Shrinks

**Problem:** Switching the cell proposal review dialog to rendered preview made the window shorter, leaving unused space even when the viewport had room. The Reject and Approve change buttons also lacked icons.

**Root Cause:** Preview mode overrode the dialog's fixed available height with `height: auto`, while the preview panes used intrinsic sizing and a `45vh` maximum height. This let the dialog shrink around its content instead of filling its available space.

**Solution:** Kept the dialog's available height in preview mode, made the body and preview columns flex to fill it, and allowed rendered/source panes to grow within their sections. Added SVG icons to both footer actions and removed text replacement that could overwrite the preview toggle's SVG.

**Files Modified:**
- `static/style.css` — preview-mode flex sizing and action icon styles
- `static/script.js` — preserved the toggle SVG when changing modes
- `templates/index.html` — added footer action SVGs

**Related Issues:** The review dialog's preview and approval workflow is documented in [AI Cell Instructions](AI_CELL_INSTRUCTIONS.md).

---

## [2026-11-20 13:00] - Cell Enter Handling and Trailing Blank Line

**Problem:** Pressing Enter in a cell could fail to create a line break or disrupt further typing. Markdown edited cells could also gain an unwanted blank line at the end.

**Root Cause:** Single-line `<input>` elements cannot store newlines, while custom Enter handling in textareas moved focus into the Markdown preview and risked disrupting the caret. Separately, `extractRawText()` added a structural newline after every nonempty block, including the final block; its cleanup intentionally kept one trailing newline, allowing that layout separator to be saved as cell content.

**Solution:**
1. Let textareas use native Enter behavior and keep focus in the textarea.
2. Convert a plain text cell input to a textarea when Enter is pressed, insert the newline at the current selection, and save the value.
3. Render values containing newlines as textareas even when wrapping is disabled.
4. Add a structural newline after a block only when later content follows it. Explicit trailing `<br>` elements continue to represent user-entered line breaks.

**Files Modified:**
- `static/script.js` — cell Enter handling, multiline cell rendering, and `extractRawText()` block separators

**Related Issues:** The trailing-line behavior is related to the earlier [Trailing Newlines Accumulation and List Inline Display](#2026-03-02-1854---trailing-newlines-accumulation-and-list-inline-display) fix, which capped repeated trailing newlines but still retained a single structural newline at the end.

---

## [2026-08-23 12:14] - F3 Outside-Edit Shortcut and F10 Conflict

**Problem:** F3 opened the Quick Formatter while editing a cell, but outside edit mode users had to use F10 to mark rendered text before returning to F3. Replacing F10 directly with F3 would make it difficult to open the formatter outside edit mode.

**Root Cause:** F3 and F10 had separate context-specific responsibilities, and the outside-edit selection flow had no press-duration distinction.

**Solution:** Made F3 context-sensitive:
1. While editing a cell, F3 opens the Quick Formatter as before.
2. Outside edit mode, a quick F3 press uses the hover word/span selection flow.
3. Holding F3 for 400 ms opens the Quick Formatter for that selection.
4. Removed the standalone F10 keyboard handler to prevent the old shortcut from remaining active.

**Files Modified:**
- `static/script.js` — added hold detection and removed the F10 handler
- `md/KEYBOARD_SHORTCUTS.md` — documented the new F3 behavior

**Related Issues:** This keeps one shortcut available for both editing and outside-edit formatting without making a short outside-edit press open the formatter immediately.

---

## [2026-08-15 20:00] - Pasted Multi-Line Content Becomes Single Line

**Problem:** When pasting multi-line text content into a cell, all newlines were being collapsed into a single line with spaces. This forced users to manually re-enter newlines after pasting.

**Root Cause:** Cells without markdown or with wrap disabled were rendered as `<input>` elements instead of `<textarea>` elements. HTML `<input>` elements are single-line by design and cannot contain newlines — when multi-line text is pasted, browsers automatically convert `\n` characters to spaces.

The cell creation logic was:
```javascript
if ((wrapEnabled || hasMarkdown) && isTextType) {
    // Create textarea (supports multi-line)
} else {
    // Create input (single-line only) ← PROBLEM
}
```

**Solution:** Added a `paste` event handler to `<input>` elements that:
1. Detects when pasted content contains newlines (`\n`)
2. Prevents the default single-line paste behavior
3. Updates the cell value with the multi-line text via `updateCell()`
4. Triggers `renderTable()` to re-render the cell
5. The re-render detects newlines and creates a `<textarea>` instead
6. Refocuses the new textarea with cursor positioned after the pasted content

Also added a paste handler to contentEditable preview elements for markdown edit mode to ensure consistent newline preservation across all editing contexts.

**Files Modified:**
- `static/script.js` — added `input.onpaste` handler in `renderTable()` and `preview.addEventListener('paste')` in `applyMarkdownFormatting()`

**Related Issues:** This is separate from the contentEditable paste issue — both needed fixes.

---

## [2026-07-04 12:00] - Cell Overlap/Bleed When Entering Edit Mode

**Problem:** When clicking a cell to enter edit mode in Visual Mode, the cell would occasionally (1-in-10) shrink to a size smaller than its content, causing the `.markdown-preview` div (which is `position: absolute`) to overflow and visually bleed into adjacent rows — making it look like two cells were merged.

**Root Cause:** `adjustCellHeightForMarkdown` was setting `cell.style.height = maxHeight + 'px'` (hard fixed pixel height) on the `<td>`. Since `.markdown-preview` is `position: absolute`, the `td` cannot auto-grow to contain it. When the measured `maxHeight` was smaller than the actual rendered content (due to font/layout not fully settled at measurement time), the cell was undersized and content overflowed. Additionally, the initial `scrollHeight` measurement was sometimes taken before fonts had fully rendered, giving an underestimate.

**Solution:**
1. Changed `cell.style.height = maxHeight + 'px'` → `cell.style.height = 'auto'` so the td never gets a restrictive fixed height. Only `minHeight` is set as a floor.
2. Added a second-pass `requestAnimationFrame` inside `adjustCellHeightForMarkdown` that re-measures `preview.scrollHeight` after the next paint. If the actual height is larger than initial estimate, it expands all heights to match.

**Files Modified:** `static/script.js` (`adjustCellHeightForMarkdown`)

---

## [2026-07-04 11:30] - Edit Mode Scroll Jump (Content Shifts on Click-to-Edit)

**Problem:** In Visual Mode, clicking a cell containing tables to enter edit mode caused a large scroll jump. The table collapsed from rendered HTML to raw `|pipe|` syntax, shrinking the cell, and the content the user clicked appeared far from the cursor after the transition. Same issue on exit (blur) when tables re-expanded.

**Root Cause:** Three competing scroll restores were overwriting each other:
1. `adjustCellHeightForMarkdown` saves `scrollTop` before measuring, restores it after (synchronously)
2. `handlePreviewMouseDown` saves `scrollTop` before `preview.focus()`, restores it in a `requestAnimationFrame`
3. Any correction applied in the focus handler was overwritten by #2's rAF

**Solution:**
- Removed `savedScrollTop` restore from `handlePreviewMouseDown`'s rAF. Instead, after `setCaretPosition()` places the cursor in the edit-mode text, `getCaretClientPosition()` measures where the caret actually is on screen. The drift from `e.clientY` (where user clicked) is computed and `scrollTop` is corrected. Fallback uses cell-top anchor if caret position is unavailable.
- Blur handler captures `cell.getBoundingClientRect().top` before re-render, then applies drift correction via `setTimeout(0)` which fires after all synchronous work and pending rAFs complete.
- Added `getCaretClientPosition()` helper (measures caret screen position via Range API / zero-width space insertion fallback).
- Added `preserveScroll` parameter to `adjustCellHeightForMarkdown` (default `true`) for future use.

**Files Modified:** `static/script.js` (`handlePreviewMouseDown`, blur handler, `adjustCellHeightForMarkdown`, new helpers)

---

## [2026-06-13 15:11] - Ctrl+Alt Multi-Cursor Edits Not Persisting in Visual Mode

**Problem:** Typing with `Ctrl+Alt+Up/Down` multi-cursor in Visual Mode appeared to work visually but all changes were lost after page refresh.

**Root Cause:** In `syncMultiCursorValue`, the row index was read from `cell.parentElement.dataset.row` (the `<tr>` element), but `data-row` is only set on the `<td>` element. This made `rowIndex` always `NaN`, causing the guard `!isNaN(rowIndex)` to fail, so `tableData` was never updated in memory. The `saveData({ beacon: true })` call then serialized the old, unmodified data to the server.

**Solution:** Changed `cell.parentElement.dataset.row` to `cell.dataset.row` in `syncMultiCursorValue` — matching the same pattern already used for `colIndex`.

**Files Modified:**
- `static/script.js` — one-line fix in `syncMultiCursorValue`

---

## [2026-06-13 00:10] - Visual Mode Ctrl+Alt Arrows Were Textarea-Only

**Problem:** `Ctrl+Alt+Up` and `Ctrl+Alt+Down` did not work properly in Visual Mode. The shortcuts either fell back to Raw Mode or simply stopped at the visual editor boundary.

**Root Cause:** The multi-line cursor implementation was textarea-only. Visual Mode used `contentEditable`, but the Ctrl+Alt shortcut path had no contentEditable-aware cursor state, selection sync, or edit handler.

**Solution:** Generalized the multi-line cursor engine to support contentEditable previews directly, using the same raw-text line/column model and writing changes back through the visual editor.

**Files Modified:**
- `static/script.js`

**Related Issues:**
- This fix complements the line-move persistence patch.

---

## [2026-06-13 00:10] - Missing Raw-Mode Helper Broke Other Visual-Mode Shortcut Handoffs

**Problem:** `Ctrl+Shift+D` and `Select All Matching` still failed when invoked from Visual Mode.

**Root Cause:** Those handlers were calling `enableRawMode()`, but the codebase only defines `toggleRawMode()` and `setMode()`. The shortcut path failed before the mode switch could complete.

**Solution:** Added a real `ensureRawMode()` helper that switches to raw mode only when needed, then updated the remaining visual-mode shortcut handoff paths to use it.

**Files Modified:**
- `static/script.js`

**Related Issues:**
- This is a separate follow-up from the Ctrl+Alt visual-mode fix above.

---

## [2026-06-13 00:00] - Visual Mode Line-Move Shortcuts Not Persisting

**Problem:** `Alt+Up` / `Alt+Down` appeared to move selected lines in Visual Mode, but the order reverted after refresh.

**Root Cause:** The visual-mode line-move path was only updating the live `contentEditable` preview, while the underlying cell source value was not being committed through the normal input sync path. The Ctrl+Alt arrow handlers also switched to Raw Mode without continuing the multi-cursor action.

**Solution:** Reworked the line-move shortcut handling so Visual Mode and Raw Mode share the same line-reorder logic, then dispatch the normal `input` sync after updating the preview.

**Files Modified:**
- `static/script.js`

**Related Issues:**
- Visual mode now follows the same persistence flow as raw mode for line moves.

---

## [2026-05-17 11:15] - Nested List Sorting Breakage (Beyond List 2)

**Problem:** When sorting lines alphabetically or by date, sub-items in nested lists beyond level 2 (those starting with `---`, `----`, etc.) would jump to the top of the cell instead of staying under their parent item.

**Root Cause:** The sorting logic specifically checked for single dashes (`- `) and double dashes (`-- `). Any line starting with three or more dashes was not recognized as a "child" line. Consequently, the parser treated these as independent parent blocks, which were then sorted to the top because they lacked the expected date or alphabetical priority of the actual parents.

**Solution:** Updated the child line detection logic in both `sortLines` and `sortLinesBanglaDate` to use a regular expression: `/^--+\s/`. This allows any number of dashes (2 or more) followed by a space to be correctly identified as a child line, preserving the hierarchical structure regardless of nesting depth.

**Files Modified:**
- `static/script.js`

---

## [2026-05-07 11:15] - Sub-Sheet Navigation Efficiency

**Problem:** Navigating sub-sheets was difficult when many children existed under a single parent, as users had to visually scan a potentially long list.

**Solution:** Added a real-time search/filter bar to the top of the sub-sheet dropdown.
- **Filtering**: Filters both the parent sheet (if matching) and all child sub-sheets.
- **Accessibility**: Automatic focus on the search input ensures users can start typing immediately after clicking the menu button.
- **Portability**: Ensured the feature is baked into the static export for offline use.

**Files Modified:**
- `static/script.js`
- `static/style.css`
- `export_static.py`

---

## [2026-05-07 10:45] - Sub-Sheet Window Restricted Height

**Problem:** The sub-sheet dropdown window (and overflow dropdown) was restricted to a fixed height of `400px`. Users with many sub-sheets had to scroll within a small window, and the window did not utilize available screen space.

**Root Cause:** The CSS for `.subsheet-dropdown-menu` and `.subsheet-more-dropdown` had a hardcoded `max-height: 400px`.

**Solution:** 
1. **Dynamic JS Calculation**: Updated `toggleSubSheetDropdown` in `static/script.js` to calculate the distance from the dropdown trigger to the bottom of the window and set that as the `max-height` (with a `20px` buffer).
2. **CSS Update**: Replaced fixed `400px` in `static/style.css` with flexible `vh` units (`90vh` and `80vh` respectively) as fallback defaults.
3. **Static Export Parity**: Applied the same logic and CSS updates to `export_static.py` to ensure consistent behavior in generated standalone files.

**Files Modified:**
- `static/script.js`
- `static/style.css`
- `export_static.py`

---

## [2026-04-18 23:49] - Image Regex Over-Escaped in Static Export

**Problem:** Images (`![alt](url)`) rendered as blank in static export HTML.

**Root Cause:** `export_static.py` used `!\\\[...\\\]` in the Python string, which produced `!\\[...\\]` in the JS output — matching a literal backslash, not `![`.

**Solution:** Changed to `!\[([^\]]+)\]\(([^)]+)\)` in both `parseMarkdownInline` and `oldParseMarkdownBody`, matching `script.js`.

**Files Modified:** `export_static.py`

---

## [2026-04-18 23:49] - Image Gap After Inline Images in Preview

**Problem:** Text following an image had an unwanted vertical gap in the markdown preview.

**Root Cause:** `.markdown-preview img` had `display: block` and `margin: 5px 0`.

**Solution:** Changed to `display: inline; vertical-align: middle;`.

**Files Modified:** `static/style.css`

---

## [2026-04-05 10:50] - Scrollbar Drag Lag in Visual Mode

**Problem:**
Intermittent lag/stuttering when manually dragging the scrollbar in Visual Mode. Mouse wheel scrolling was unaffected.

**Root Cause:**
Three compounding issues:
1. `position: sticky` on `th` elements forced layout recalculation on every scroll event (main thread).
2. No GPU layer promotion — sticky headers were repainted from scratch each frame during drag.
3. The scroll listener lacked `{ passive: true }`, forcing the browser to wait for the main thread before compositing each scroll frame.

**Solution:**
1. Added `will-change: scroll-position` and `contain: strict` to `.table-container` — promotes the container to its own GPU layer and isolates its layout/paint from the rest of the page.
2. Added `transform: translateZ(0)` and `will-change: transform` to `th` — promotes each sticky header to its own compositor layer, eliminating the sticky-scroll repaint bottleneck.
3. Added `{ passive: true }` to the `tableContainer` scroll event listener — allows the browser to process scroll events on the compositor thread without waiting for the main thread.

**Files Modified:**
- `static/style.css` - Added GPU promotion hints to `.table-container` and `th`
- `static/script.js` - Added `{ passive: true }` to scroll listener

---

## [2026-03-10 14:15] - Title Spacing & Table Merging Issues

**Problem:** 
1. Title syntax `:::K_5px_1em_f-K:::text:::` was creating an extra empty line after it.
2. Attempting to fix the gap often caused tables to merge with the preceding line incorrectly.

**Root Cause:** 
The Markdown renderer's joiner logic was adding redundant `\n` characters between block-level elements (like titles and tables). Since these elements are rendered as DIVs (block elements), they already force a new line. Adding an extra newline in a `white-space: pre-wrap` container resulted in a visible empty gap. Conversely, removing newlines indiscriminately caused tables to merge with normal text lines.

**Solution:** 
1. **md-title Class**: Added the `md-title` class to title `div`s to allow for reliable identification.
2. **Smart Block Joiner**: Replaced the simple `\n` joiner with a block-aware reducer in `oldParseMarkdownBody` and `parseMarkdown`. 
3. **Logic**:
   - Skips adding a newline if the current line or the previous line is a block element (Title, Table, Separator, Timeline, or List).
   - Only skips the newline if both lines have content; explicit empty lines (user-intended spacing) are preserved.
4. **Table Parser Refinement**: Updated `parseMarkdown` recursive logic for `Table*N` to use the same block-aware spacing rules.

**Files Modified:**
- `static/script.js` - Updated `highlightSyntax`, `oldParseMarkdownBody`, and `parseMarkdown`.

**Related Issues:**
- Supersedes the initial `extractRawText` fix attempt which had side effects on list recognition.
- Fixes the "Extra gap after titles" reported in early March 2026.

---

## [2026-03-10 00:31] - Title Syntax Extra Line Gap (Superseded)

## [2026-03-02 18:54] - Trailing Newlines Accumulation and List Inline Display

**Problem:** 
1. **Accumulating Empty Lines**: When editing cells, unnecessary empty lines kept accumulating at the end, eventually becoming huge and annoying.
2. **List Items Breaking to New Line**: When typing multiple list items on the same line (e.g., `- item1 -- item2`), the second list would jump to a new line, requiring manual editing to bring it back.

**Root Cause:** 
1. **Newline Accumulation**: The `extractRawText()` function was adding newlines after DIV/P elements during the tree walk. It added a newline before processing children AND after processing children if they existed. This caused trailing newlines to accumulate with each edit cycle.
2. **Block Display**: The `highlightSyntax()` function wrapped list items in `<div>` tags with `display: block`, which forced them to be block-level elements on separate lines.

**Solution:** 
1. **Trim Trailing Newlines**: Added logic at the end of `extractRawText()` to trim excessive trailing newlines using regex, keeping at most one trailing newline: `result.replace(/\n+$/, match => match.length > 1 ? '\n' : match)`
2. **Inline-Block Display**: Changed list item wrapper from `display: block` to `display: inline-block` in `highlightSyntax()`, allowing multiple list items to stay on the same line while maintaining hanging indent styling.

**Files Modified:**
- `static/script.js` - Updated `extractRawText()` (added trailing newline trim) and `highlightSyntax()` (changed display property)

**Related Issues:**
- Fixes the contentEditable edit mode text extraction and display issues
- Maintains proper list formatting while allowing inline composition

---

## [2026-02-28 10:30] - Bengali Search Inconsistency and Cursor Navigation Fixes

**Problem:** 
1. **Bengali Search**: Search sometimes failed to find Bengali text even when clearly visible in the sheet.
2. **Arrow Key Jump**: Pressing ArrowUp or ArrowDown often caused the cursor to jump to the very top or bottom of the cell.
3. **Jump to Top on Delete**: Selecting multiple lines and pressing backspace caused the cursor to jump to the top of the cell.
4. **Cursor Drift**: Editing multi-line content caused the cursor to drift or move in the "wrong direction".

**Root Cause:** 
1. **Unicode Variance**: Bengali characters have multiple Unicode representations (combining vs. precomposed). If the search query uses one form and the cell data uses another, they won't match.
2. **Navigation Barriers**: `display: inline-block` elements used for syntax lines blocked the browser's native line-by-line caret navigation.
3. **Recursive Mismatch**: Offsets for multi-line selections were incorrectly calculated when starting at element nodes.

**Solution:** 
1. **Unicode Normalization**: Added `.normalize('NFC')` to both the search term and the cell content in `searchTable()`. This forces all Bengali characters into a consistent canonical form before comparison.
2. **Block Architecture**: Converted syntax lines from `inline-block` `<span>` to block-level `<div>`.
3. **Caret Cleanup**: Removed redundant `<br>` tags following `<div>` blocks in `highlightSyntax()`.
4. **Recursive Calculation**: Updated `extractRawTextBeforeCaret` and `setCaretPosition` to correctly traverse child nodes.

**Files Modified:**
- `static/script.js` - Updated `searchTable`, `highlightSyntax`, `extractRawTextBeforeCaret`, and `setCaretPosition`.
- `static/style.css` - Updated `.syntax-table-line` to `display: block`.
- `export_static.py` - Updated `searchTable` in embedded JS for consistency.

**Related Issues:**
- Fixes the "Bengali search failure" and "wrong direction" behaviors.

---

## [2026-02-25 16:13] - Cursor Jumps to Top on Multi-line Delete in Visual Mode

**Problem:** 
When selecting multiple lines in visual mode (contentEditable) and pressing backspace, the cursor would jump to the top of the cell, forcing the user to scroll back down to continue editing.

**Root Cause:** 
The `beforeinput` event handler that prevents scroll jumps only checked for `TEXTAREA` elements, not `contentEditable` divs used in visual/markdown mode. Additionally, cursor position wasn't being preserved during delete operations in contentEditable elements.

**Solution:** 
1. Extended the element type check to include both `TEXTAREA` and `contentEditable` elements
2. Added cursor position preservation:
   - Save cursor offset using `getCaretCharacterOffset()` before the operation
   - Restore cursor position using `setCaretPosition()` after the operation in a `setTimeout`
3. Applied the existing scroll lock mechanism (triple `requestAnimationFrame`) to contentEditable elements

**Files Modified:**
- `static/script.js` - Updated `beforeinput` event handler (~10 lines)

**Related Issues:**
- Scroll prevention already existed for textareas, just needed extension to contentEditable
- Works for backspace, delete, and cut operations

---

## [2026-02-15 13:10] - Table Markdown Spanning Missing in Static Export

**Problem:** 
The "Table Markdown Spanning" feature (e.g., `==Cell1 | Cell2==`) worked in the main application but was missing in the static HTML export. Additionally, custom color syntaxes were not being detected in exported cells.

**Root Cause:** 
1. `export_static.py` used an outdated `splitTableLine` function that didn't track delimiter state across cells.
2. The `hasMarkdown` detection in the export script lacked the `customColorSyntaxes` check.
3. Embedded JavaScript regex patterns in the Python script had incorrect backslash escaping, causing `SyntaxWarning: invalid escape sequence`.

**Solution:** 
1. **Synchronized Logic**: Replaced `splitTableLine` with the full spanning-aware logic from `static/script.js` within `export_static.py`.
2. **Fixed Escaping**: Corrected backslash escaping in the Python string (using `\\\\` for a single backslash in the final JS) to ensure regex like `new RegExp(delim.replace(/[.*+?^${}()|[\]\\\\]/g, '\\\\$&'), 'g')` works correctly.
3. **Enhanced Detection**: Added `customColorSyntaxes.some()` check to the `hasMarkdown` detection loop in the export's `renderTable` equivalent.

**Files Modified:**
- `export_static.py`

**Related Issues:**
- Synced with [2026-02-15 12:20] main application update.

---

## [2026-02-15 12:20] - Nerd Font Icons Not Displaying & Table Markdown Not Spanning Cells

**Problem:** 
1. Nerd Font icons (, , etc.) were displaying as square boxes instead of proper glyphs
2. Markdown syntax spanning multiple table cells (e.g., `==Cell1 | Cell2 | Cell3==`) was not applying formatting to all cells - only the last cell would get the effect
3. Custom color syntax had the same issue - only worked on single cells, not across multiple cells

**Root Cause:** 
1. **Nerd Font Issue**: Google Fonts version of JetBrains Mono does not include Nerd Font icon glyphs (Unicode Private Use Area U+E000-U+F8FF). The font fallback chain did not include the locally installed Nerd Font variant.
2. **Table Spanning Issue**: The `parseGridTable()` function was splitting cells by pipe (`|`) without tracking markdown delimiter state across cells. When syntax like `==Cell1 | Cell2==` was encountered, it would split into `==Cell1` and `Cell2==`, treating them as independent cells without recognizing the spanning syntax.

**Solution:** 
1. **Nerd Font Fix**:
   - Added `'JetBrainsMono Nerd Font'` to the font fallback chain in both `static/script.js` and `export_static.py`
   - Fallback order: `'JetBrains Mono'` (Google Fonts) → `'JetBrainsMono Nerd Font'` (local) → `Vrinda` → `monospace`
   - Icons now display if Nerd Font is installed locally
   - Added note in documentation: users should add space after icons to prevent text overlap

2. **Table Spanning Fix**:
   - Updated `parseGridTable()` to track open/close state of markdown delimiters across cells
   - Added logic that:
     - Tracks which delimiters are currently open (`**`, `==`, `!!`, `??`, `@@`, `##`, `~~`, `<<`, `>>`, and custom syntax markers)
     - Prepends open delimiters to the next cell
     - Counts delimiter occurrences to determine if still open
     - Closes delimiter in current cell and marks as open for next cell if odd count
   - Result: `==Cell1 | Cell2 | Cell3==` becomes `==Cell1== | ==Cell2== | ==Cell3==`
   - Works with all built-in markdown syntax and dynamically loaded custom color syntax markers

**Files Modified:**
- `static/script.js` - Added Nerd Font fallback (lines 8365, 8463, 8497), table spanning logic in `parseGridTable()` (~40 lines)
- `export_static.py` - Added Nerd Font fallback (line 1731)
- `static/style.css` - Added letter-spacing for icon spacing
- `templates/index.html` - Restored Google Fonts link
- `md/CORE_SYSTEMS.md` - Documented Nerd Font support
- `md/TABLE_ADVANCED.md` - Documented markdown spanning feature
- `md/CUSTOM_SYNTAX.md` - Added table support section

**Related Issues:**
- None

---


---

## [2026-02-12 16:30] - List Formatting Not Updating in Edit Mode

**Problem:** 
When editing markdown cells with list items (e.g., `- item1`, `- item2`, `- item3`) and using backspace or delete to join multiple list lines into a single line, the visual display (list indentation styling) would not update immediately. The formatting only updated after exiting edit mode (blur event).

**Root Cause:** 
The `input` event handler in `applyMarkdownFormatting()` was intentionally not re-rendering content on every keystroke to avoid cursor jumping issues. The comment stated "DON'T re-render on every keystroke - the browser already updated the DOM." However, this prevented the `highlightSyntax()` function from being called when structural changes occurred (like line breaks being deleted), so line-based formatting like list indentation wouldn't update until blur.

**Solution:** 
1. Added smart re-rendering logic that detects when the line count changes (lines are joined or split).
2. Uses regex pattern `/^(\-{1,5})\s/m` with multiline flag to detect list formatting anywhere in the content.
3. Only triggers re-render when BOTH conditions are met:
   - Line count has changed (detected by counting `\n` characters)
   - Content contains special formatting (lists, pipe tables, or comma tables)
4. Preserves cursor position during re-render using `getCaretCharacterOffset()` before and `setCaretPosition()` after the `highlightSyntax()` call.
5. This ensures list indentation, table styling, and other line-based formatting updates immediately during editing without causing cursor jumping.

**Files Modified:**
- `static/script.js` - Updated `preview.addEventListener('input')` handler in `applyMarkdownFormatting()` function (around line 2610-2645)

**Related Issues:**
- This fix maintains the performance benefit of not re-rendering on every keystroke while solving the visual update issue for structural changes.
- The regex check is more robust than the previous string includes check.

---

## [2026-02-12 15:00] - Intelligent Scroll Memory in Single Row Mode

**Problem:** 
Moving between cells or rows in "Single Row View" would cause the scroll position to jump to previous positions or reset to 0, even with per-row state maps implemented. Focusing a cell at the bottom of a tall row would often "snap" the view back to the top.

**Root Cause:** 
1. **Wrapper Interference**: The global `renderTable` wrapper (which manages post-render height adjustments) was using global sheet scroll positions. In Single Row Mode, it would override the precise row restoration with a stale sheet-level position after a 350ms delay.
2. **Transition Overwrites**: Navigation functions were triggering state saves at moments where the browser hadn't yet updated the DOM, causing one row to "inherit" the scroll of the previous row.
3. **Natural Reflow Reset**: `adjustCellHeightForMarkdown()` temporarily cleared element heights to measure them. This caused the container height to shrink, forcing the browser to reset `scrollTop` to 0.

**Solution:** 
1. **Aware Wrapper**: Refactored the `renderTable` wrapper to be "Single Row Mode Aware." It now checks for the specific row's scroll position in the state map and uses it as the priority target for final restoration after all cells are adjusted.
2. **Atomic Navigation**: Standardized `nextSingleRow`/`prevSingleRow` to perform atomic updates: save outgoing scroll -> update index -> render with explicit flags to prevent stale data capture.
3. **Reflow Guard**: Updated `adjustCellHeightForMarkdown()` to save and restore the container scroll position around its height measurement logic, protecting the viewport from layout-induced jumps.
4. **Real-time Sync**: The global scroll listener now updates the per-row state map continuously, ensuring that any re-render always has the absolute latest coordinates.

**Files Modified:**
- `static/script.js`

---

## [2026-02-12 14:45] - Reliable Scroll Preservation in Single Row Mode (Initial Attempt)

**Problem:** 
Initial attempt to fix Single Row scroll issues.

**Solution:** Refactored `saveSingleRowState` and navigation functions. Superseded by 15:00 fix.

---

## [2026-02-12 14:30] - Scroll Position Resets in Cells and Single Row Mode (Initial Logic)

**Problem 1: Cell Internal Scroll Reset**
When editing a large cell in Visual Mode, clicking another cell (blur) caused the first cell to re-render its preview. This process reset the element's `scrollTop` to 0.

**Problem 2: Row Scroll Loss in Single Row Mode**
Navigating between rows lost the vertical place.

**Solution:** Initial implementation of `rowScrolls` map and blur scroll cache. (Superseded by 15:00 fix).

---

## [2026-02-12 14:00] - List Support in Table Cells

**Feature:** Added ability to use markdown lists (bullet and numbered) inside table cells.

**Solution:** Updated `parseMarkdownInline` (the specialized parser for cells) to detect `<br>` or `\n` and process lines individually. It now recognizes list markers like `- ` and `1. ` and applies the same rich formatting (hanging indents, icons) used in the main sheet.

**Files Modified:**
- `static/script.js`
- `export_static.py`
- `templates/index.html`

---

## [2026-02-12 13:30] - Syntax Corruption in Visual Mode

**Problem:** 
Occasionally, while editing a cell in Visual Mode (ContentEditable), all markdown syntax (like `**`, `__`) would be stripped, leaving only rendered icons like bullets (`•`) in the raw data.

**Root Cause:** 
A race condition in the `focus` event listener for the markdown preview.

**Solution:** Synchronous transition and fail-safe recovery logic in `extractRawText`.

**Files Modified:**
- `static/script.js`

---

## [2026-02-12 12:00] - Script Crash and Hiding Sheet Content

**Problem:** 
Application unresponsive after Syntax Inspector implementation.

**Solution:** Code cleanup and rendering safeguards in `renderTable`.

---

## [2026-02-12 11:30] - Syntax Reordering and Single Row Mode Scroll Fix

**Problem:** Formatting nesting control and scroll jump on untoggle.

**Solution:** Syntax Inspector feature and precise scroll restoration on untoggle.

---

## [2026-02-11 10:30] - Single Row Mode State Leaking Between Sheets

**Problem:** 
Global Single Row state affected all sheets.

**Solution:** Per-Sheet Persistence using `sheetSingleRowStates`.

---

## [2026-02-08 16:05] - Multi-line #R# Border Box Styling Refinement

**Problem:** 
Visual artifacts in multi-line border boxes.

**Solution:** Switched from `border` to `outline` with offset.

---

## [2026-02-06 16:45] - Text Overflow in #R# Border Boxes

**Problem:** 
Long unbroken text overflowing border boxes.

**Solution:** Changed style to `word-break: break-word`.

---

## [2026-02-06 16:15] - Sub-sheet Colors Not Working and Duplicate Context Menus

**Problem:** 
Custom colors and context menu options missing for sub-sheets.

**Solution:** Code consolidation and robust styling.

---

## [2026-02-06 15:45] - Sort Rank Gaps and Duplicate Numbers in Old Sheets

**Problem:** 
Stale sort rank data causing logic failures.

**Solution:** Global normalization on load and action.

---

## [2026-02-06 16:15] - Extra Stars and Detection Failures in Table Formatting

**Problem:** 
Table rendering artifacts with complex nested tags.

**Solution:** distribution logic refinement and punctuation support.

---

## [2026-02-06 14:55] - Sort Rank Gaps and Non-Contiguous Numbers

**Problem:** 
Missing numbers in sort rank sequences.

**Solution:** Normalization strategy.

---

## [2026-02-06 14:30] - Popup Management and Click-Outside Behavior

**Problem:** 
Overlapping popups and no click-outside dismissal.

**Solution:** Exclusive toggling and global click listeners.

---

## [2026-01-29 11:30] - F3 Formatter Link Removal Issue

**Problem:** 
Link stripping discarding URLs.

**Solution:** Preserved URL and text for all link syntaxes.

---

## [2026-01-26 17:15] - Recent Edits Popup Out-of-Sync and Layout Issues

**Problem:** 
Stale data and uncontrollable layout shifts in bookmarks.

**Solution:** Live fetching and height capping.

---

## [2026-01-26 16:15] - Scroll Position Lost After Clearing Search

**Problem:** 
Clearing search resetting scroll to top.

**Solution:** Visual offset capture and precision restoration.

---

## [2026-01-26 15:30] - Sheet Scroll Position Not Preserved After Reordering

**Problem:** 
Reordering sheets caused scroll positions to mismatch.

**Solution:** Switched storage key from index to name.

---

## [2026-01-23 13:30] - Excessive Spacing Below Tables (Smart Joiner)

**Problem:** 
Redundant vertical space after markdown tables.

**Solution:** "Smart Joiner" logic in parser.

---

## [2026-01-23 13:20] - Export Script Blank Page (JS Syntax Error)

**Problem:** 
Static export displaying blank page.

**Solution:** Escaped newlines in Python template.

---

## [2026-01-23 13:15] - Empty Lines Before/After Tables Not Showing

**Problem:** 
Empty lines disappearing around tables.

**Solution:** Simplified block-joining logic.

---

## [2026-01-23 12:25] - Custom Color Syntax Not Showing in Edit Mode

**Problem:** 
Styles lost when editing cells with custom colors.

**Solution:** Property mapping fix in highlightSyntax.

---

## [2026-01-23 12:10] - Markdown Preview Line Height Ignoring Tables

**Problem:** 
Settings not applying to table cells.

**Solution:** Variable-based line height in CSS.

---

## [2026-01-23 11:45] - F2 Popup Nickname Search Missing

**Problem:** 
Could not search by nickname in F2.

**Solution:** Added data-nickname attribute and search logic.

---

## [2026-01-23 11:27] - Table Shrinkage in Edit Mode

**Problem:** 
Table rows shrinking in WYSIWYG mode.

**Solution:** Span wrapping and line-height matching.

---

## [2026-01-18 01:25] - Table Border Color Defaulting to Faint Grey

**Problem:** 
Borders hard to see.

**Solution:** Defaulted to black borders.

---

## [2026-01-18 01:07] - Bold/Italic Not Rendering When KaTeX Present

**Problem:** 
Parsing conflict between KaTeX and markers.

**Solution:** Reordered parsing sequence.

---

## [2026-01-18 01:00] - List Detection Failed with KaTeX Math

**Problem:** 
List check failing after KaTeX transformation.

**Solution:** Used original line for detection.

---

## [2026-01-18 00:40] - Cursor Offset Mismatch in List Items

**Problem:** 
Inaccurate click-to-edit mapping in lists.

**Solution:** Preserved first character of list marker in map.

---

## [2026-01-18 00:30] - Cell Height Overflow in Edit Mode

**Problem:** 
Height not adjusting for raw syntax.

**Solution:** td height adjustment and focus/blur integration.

---

## [2026-01-17 23:55] - Bangla Text Overflow and Border Box Fixes

**Problem:** 
Glyphs cutting off in complex scripts.

**Solution:** Unified font (Vrinda) and increased preview padding.

---

## [2026-01-17 22:45] - Math Category Refinement and Git Workflow Setup

**Problem:** 
Cluttered F3 math section.

**Solution:** Simplified to 4 essential buttons.

---

## [2026-01-17 22:50] - Project Template Creation and Math Category Optimization

**Problem:** 
Inconsistent project setup.

**Solution:** Standardized guide and reordered buttons.

---

## [2026-01-17 22:55] - Header Z-Index Fix for Edit Mode Scrolling

**Problem:** 
Edit box covering headers.

**Solution:** Increased th z-index.

---

## [2026-01-17 23:00] - Code Formatting Bug Fix in Edit Mode

**Problem:** 
Malformed HTML breaking syntax highlighting.

**Solution:** Fixed closing tag in regex.

---

## [2026-01-17 23:10] - Superscript Mode Toggle Implementation

**Problem:** 
Conflict between math notation and markers.

**Solution:** Per-cell mode toggle.

---

## [2026-01-17 23:12] - Set Superscript Mode Default to Enabled

**Problem:** 
Manual configuration required for every cell.

**Solution:** Enabled by default for new styles.

---

## [2026-01-17 23:20] - LaTeX Math Syntax Support Implementation

**Problem:** 
AI-generated math not rendering.

**Solution:** LaTeX to KaTeX conversion across all parsers.

---

## [2026-01-17 23:35] - Superscript Toggle Fixed in Static Export (RESOLVED)

**Problem:** 
Toggle setting ignored in HTML files.

**Solution:** Synced cellStyle parameter to export parsers.

---

## [2026-01-17 22:15] - Square Root and Fraction Buttons Not Working in ContentEditable

**Problem:** 
F3 math buttons failed in Visual Mode.

**Solution:** Dual-mode support using Range API.

---

## [2026-01-17 21:30] - Double-Click Word Selection Includes Trailing Space

**Problem:** 
Messy word selection.

**Solution:** Custom double-click handler with range adjustment.

---

## [2026-01-17 21:00] - F3 Multi-Format Selection Issues

**Problem:** 
Multiple formats not applying correctly in Visual Mode.

**Solution:** Dual-mode applyMultipleFormats.

---

## [2026-01-17 20:30] - Link Syntax and Clear Format Behavior

**Problem:** 
Links using old syntax or being stripped entirely.

**Solution:** Updated Link format and stripMarkdown consistency.

---

## [2026-01-17 20:00] - Auto-Switch to Raw Mode for Multi-Cursor Features

**Problem:** 
Multi-cursor directing users to switch modes manually.

**Solution:** Automatic mode switching logic.

---

## [2026-01-17 19:00] - F3 Formatter Functions Not Working in ContentEditable

**Problem:** 
H+, Border Box, Sort, Lines/Comma failed in Visual Mode.

**Solution:** Dual-mode implementation for all 5 functions.

---

## [2026-01-17 18:30] - Alt+Up/Down Exits Edit Mode

**Problem:** 
Line movement triggering focus loss.

**Solution:** Silent tableData update and manual highlights.

---

## [2026-01-16 20:00] - Click-to-Edit Cursor Positioning Incorrect (RESOLVED)

**Problem:** 
Markers making visible offsets inaccurate.

**Solution:** Robust mapping via calculateVisibleToRawMap.

---

## [2026-01-16 18:15] - Multi-Line Cursor Selection Support

**Problem:** 
Cursors could only insert/delete, no selection.

**Solution:** Selection tracking and Shift+arrow support.

---

## [2026-01-16 18:00] - Multi-Line Cursor Visual Markers Not Updating

**Problem:** 
No visual feedback for multi-cursors.

**Solution:** Re-enabled markers and added arrow handling.

---

## [2026-01-16 17:45] - Multi-Cursor Home/End Not Consolidating Cursors Per Line

**Problem:** 
Duplicate cursors on same line.

**Solution:** Set-based consolidation.

---

## [2026-01-16 17:30] - Keyboard Shortcuts Not Working (F9, Ctrl+Shift+D, Ctrl+Alt+Arrows)

**Problem:** 
Conflict with browser defaults.

**Solution:** Capture phase listeners and preventDefault.

---

## [2026-01-16 17:00] - F3 Formatting Not Persisting After Refresh

**Problem:** 
Visual changes not saving to database.

**Solution:** Simplified sync to underlying hidden inputs.

---

## [2026-01-16 16:45] - F3 Quick Formatter Additional Functions Not Working

**Problem:** 
Case conversion and scroll jumping.

**Solution:** Dual-mode case change and scroll position caching.

---

## [2026-01-16 16:30] - Markdown Links Not Opening in Browser

**Problem:** 
Clicking links entered edit mode.

**Solution:** Intercepted mousedown/click on links.

---

## [2026-01-16 16:15] - F3 Quick Formatter Functions Not Working with ContentEditable

**Problem:** 
Table formatter and Clear buttons failed.

**Solution:** Dual-mode implementation and Range API integration.

---

## [2026-01-16 15:30] - Multiple Shortcut and Feature Fixes

**Problem:** 
Persistence and shortcut interference issues.

**Solution:** saveData in clear, prevented bookmark/rotation defaults.

---

## [2026-01-16 01:20] - F3 Quick Formatter Blur Handler Fix

**Problem:** 
Formatting disappearing briefly.

**Solution:** Added visibility check in blur listener.

---

## [2026-01-16 01:00] - F3 Quick Formatter Duplicate Functions Removed

**Problem:** 
Duplicate code overwriting fixes.

**Solution:** Deleted 785 redundant lines.

---

## [2026-01-16 00:45] - F3 Quick Formatter Contenteditable Support

**Problem:** 
F3 didn't open in Visual Mode.

**Solution:** Updated detection and selection logic.

---

## [2026-01-16 00:40] - WYSIWYG Enter Key Cell Expansion Fix

**Problem:** 
Cursor becoming invisible on Enter.

**Solution:** scrollIntoView and padding adjustments.

---

## [2026-01-16 00:30] - WYSIWYG Backspace/Delete Double-Press Fix

**Problem:** 
Invisible ZWS requiring double backspace.

**Solution:** Manual ZWS skip in keydown.

---

## [2026-01-16 00:25] - WYSIWYG Focus Scroll Prevention

**Problem:** 
Jumping to top on cell focus.

**Solution:** preventScroll and scroll-margin CSS.

---

## [2026-01-16 00:20] - WYSIWYG Data Save and Cell Height Fix

**Problem:** 
Data not saving and overflow in edit mode.

**Solution:** Direct tableData sync and maxHeight TD logic.

---

## [2026-01-16 00:15] - WYSIWYG Cursor Jump on Input

**Problem:** 
Re-rendering on every key jumpy.

**Solution:** Restricted re-render to focus/blur.

---

## [2026-01-15 23:45] - WYSIWYG Markdown Editing Implementation

**Problem:** 
Edit experience disconnected from preview.

**Solution:** contentEditable architecture with dual-rendering.

---

## [2026-01-15 23:30] - Reverted Forced Sheet Scrolling to Top

**Problem:** 
Disorienting jumping behavior.

**Solution:** Reverted to natural browser behavior.

---

## [2026-01-12 23:45] - PENDING: Markdown Edit to Raw Mode Scroll Jump

**Problem:** 
Switching modes while editing jumps to end.

**Status:** PENDING

---

## [2026-01-12 23:30] - F8 Word Pick Now Copies to Clipboard

**Problem:** 
User convenience.

**Solution:** Added clipboard copy to pick handler.

---

## [2026-01-12 23:00] - Click-to-Edit Cursor Visibility and Scroll Restore

**Problem:** 
Loss of vertical place after editing.

**Solution:** Scroll position caching around edit sessions.

---

## [2026-01-12 22:30] - Raw Mode Visual Indicator

**Problem:** 
Hard to tell active mode.

**Solution:** Color-coded toggle label.

---

## [2026-01-12 22:00] - Scroll Position Lost on Refresh and Raw Mode Toggle

**Problem:** 
Scroll jumps to top on mode changes.

**Solution:** 1s initialization delay and safe-adjust logic.

---

## [2026-01-12 21:30] - List Item Tab Alignment & Hanging Indent Issues

**Problem:** 
Misaligned lists.

**Solution:** inline-block lists with text-indent CSS.

---

## [2026-01-12 21:00] - Raw Mode Showing Text Twice

**Problem:** 
Visual artifacts in raw mode.

**Solution:** Restricted formatting to markdown-enabled state.

---

## [2026-01-12 20:30] - Raw Mode Cell Height Not Adjusting

**Problem:** 
Cut-off text in raw mode.

**Solution:** Direct scrollHeight measurement for textareas.

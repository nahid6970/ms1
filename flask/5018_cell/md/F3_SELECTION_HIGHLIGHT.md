# F3 Selection and Preview Highlight

Outside edit mode, F3 stores the selected span as raw Markdown offsets. Formatting actions use those offsets, so the source span remains authoritative even if the preview overlay is drawn incorrectly.

The blue highlight is a separate DOM `Range` over `.markdown-preview`. A direct raw-to-visible offset can drift because the rendered preview may add list markers, split text across formatting elements, insert hidden KaTeX MathML nodes (`.katex-mathml`), or omit Markdown syntax. For **Standard Markdown** cells (`.standard-markdown-preview`), the expected visible text is rendered through `marked.js` (`marked.parse` / `marked.parseInline` plus `applyCustomColorSyntaxesForStandardMarkdown`) and matched directly against the visible preview text (using occurrence count when duplicated). For custom Markdown cells, the highlight range is resolved from the selected visible text and its occurrence order in the raw and rendered cell text. The direct offset mapping remains a fallback when the selected text cannot be located exactly in the preview.

This keeps the overlay focused on the text that F3 will format, including text split across inline formatting spans and Standard Markdown cells with KaTeX math. To check a selection, compare the highlighted text with the F3 source-range indicator; formatting applies to the source range shown by that indicator.

## Applying Formats from Outside Edit Mode

The outside-edit F3 flow stores the hovered or highlighted selection as raw offsets in the cell's input value. Formatter actions update that input and dispatch its normal input event so the cell data and rendered preview refresh. They do not move focus into the hidden cell input or reset its caret; this keeps the interaction anchored to the rendered cell while the formatter closes.

The cell input is resolved as a direct child of its `td`, so nested controls such as a Markdown preview are not mistaken for the editable source. Rendered table cells carry `data-row` and `data-col` attributes, including merged cells, and formatting uses those coordinates to update the correct source cell. Legacy row and column lookup remains as a fallback for cells without those attributes.

## Indicator and Cell Highlight

- The top F3 source-range indicator (`.f10-active-indicator`) is horizontally centered (`left: 50%; transform: translateX(-50%)`) with `width: max-content` and `max-width: min(calc(100vw - 96px), 85vw)` so short selections stay compact and long selections wrap with generous left/right margins.
- The active cell receives `td.f10-active-cell` while an outside-edit selection is highlighted.

## Keyboard Expansion Around Hidden Syntax

When expanding an outside-edit F3 selection with **Ctrl+Left** or **Ctrl+Right** across hidden Markdown markers (such as `**`), the boundary steps through the visible character, the hidden syntax, and the adjacent visible character separately instead of jumping over them in one press:

- **Ctrl+Left**: stops at the start of immediately preceding hidden syntax before stepping onto the visible character before it (e.g., `'` → `**` → space).
- **Ctrl+Right**: stops right after the visible character before hidden syntax, then selects the hidden syntax on the next press without grabbing the following visible character (e.g., `'` → `**` → space).

## Implementation

- `shouldSkipPreviewNode()` and `getPreviewVisibleTextFromRoot()` traverse visible preview text consistently while ignoring hidden `.katex-mathml` nodes and `\u200B` characters.
- `getStandardMarkdownExpectedText()` renders the raw selection slice with `marked.parse()` / `marked.parseInline()` and `applyCustomColorSyntaxesForStandardMarkdown()` for `.standard-markdown-preview` cells.
- `getHoverFormatterSelection()` maps a clicked rendered word to its raw source occurrence.
- F3 formatting actions pass the live input to `updateCell()` where needed, preserving the source value and refreshing Markdown previews.
- Outside-edit formatter actions honor `quickFormatterSelection.noRefocus`; the formatter can close without focusing the underlying input or changing its selection.
- `getPreviewRangeForRawSelection()` resolves the visible selection range used by the overlay (matching Standard Markdown rendered text directly before falling back to raw-to-visible mapping).
- `findRenderedTextRangeByOccurrence()` locates the selected visible text across text nodes in the preview.
- `moveF10Selection()` handles arrow contraction and **Ctrl+Left/Right** expansion, including stopping at hidden Markdown marker boundaries.
- `showF10SelectionHighlight()` draws the non-interactive overlay from the preview range and toggles `td.f10-active-cell` (cleared by `clearF10SelectionHighlight()`). The legacy `F10` names remain in the implementation for the outside-edit F3 flow.
- `updateF10ActiveIndicator()` renders the centered F3 source-range indicator pill with bounded width and side margins.

# F3 Selection and Preview Highlight

Outside edit mode, F3 stores the selected span as raw Markdown offsets. Formatting actions use those offsets, so the source span remains authoritative even if the preview overlay is drawn incorrectly.

The blue highlight is a separate DOM `Range` over `.markdown-preview`. A direct raw-to-visible offset can drift because the rendered preview may add list markers, split text across formatting elements, or omit Markdown syntax. When that happens, the highlight range is resolved from the selected visible text and its occurrence order in the raw and rendered cell text. The direct offset mapping remains a fallback when the selected text cannot be located exactly in the preview.

This keeps the overlay focused on the text that F3 will format, including text split across inline formatting spans. To check a selection, compare the highlighted text with the F3 source-range indicator; formatting applies to the source range shown by that indicator.

## Keyboard Expansion Around Hidden Syntax

When expanding an outside-edit F3 selection with **Ctrl+Left** or **Ctrl+Right** across hidden Markdown markers (such as `**`), the boundary steps through the visible character, the hidden syntax, and the adjacent visible character separately instead of jumping over them in one press:

- **Ctrl+Left**: stops at the start of immediately preceding hidden syntax before stepping onto the visible character before it (e.g., `'` → `**` → space).
- **Ctrl+Right**: stops right after the visible character before hidden syntax, then selects the hidden syntax on the next press without grabbing the following visible character (e.g., `'` → `**` → space).

## Implementation

- `getHoverFormatterSelection()` maps a clicked rendered word to its raw source occurrence.
- `getPreviewRangeForRawSelection()` resolves the visible selection range used by the overlay.
- `findRenderedTextRangeByOccurrence()` locates the selected visible text across text nodes in the preview.
- `moveF10Selection()` handles arrow contraction and **Ctrl+Left/Right** expansion, including stopping at hidden Markdown marker boundaries.
- `showF10SelectionHighlight()` draws the non-interactive overlay from the preview range. The legacy `F10` names remain in the implementation for the outside-edit F3 flow.
- `updateF10ActiveIndicator()` renders the blue F3 source-range indicator pill with improved styling and layout.

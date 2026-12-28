# Shared Markdown Parser

Markdown rendering logic is shared by the live spreadsheet and standalone HTML exports through `static/markdown_parser.js`. Keep syntax parsing in this file so the app and exported pages use the same implementation.

## Where It Is Loaded

- `templates/index.html` loads `static/markdown_parser.js` before `static/script.js`.
- `static/script.js` uses the shared functions for inline formatting, full cell rendering, Markdown detection, and stripping syntax for plain-text operations.
- `export_static.py` reads the parser source and embeds it into the generated HTML. The exported page therefore does not need a separate parser file.

## Shared Functions

- `applyInlineMarkdownFormatting()` applies inline syntax and cell styles.
- `parseMarkdownInline()` renders cell content, including comma and grid tables.
- `parseMarkdown()` and `oldParseMarkdownBody()` render full Markdown content.
- `checkHasMarkdown()` detects content that needs Markdown rendering.
- `stripMarkdown()` removes formatting syntax for operations that need plain text.
- Custom syntax helpers read the configured syntax list and support both marker-pair and prefix/suffix forms.

## Static Export Escaping

The export template is assembled inside Python source strings. JavaScript regex literals written directly in that template need Python-level escaping as well as JavaScript regex escaping; verify the generated HTML contains the intended regex (for example, the `file://` link check and inline/display math tokenizers). Shared parser code is embedded from its own file, so keep its JavaScript source intact when embedding it.

## Adding or Changing Syntax

1. Update the relevant parsing, detection, and stripping logic in `static/markdown_parser.js`.
2. If the syntax needs new styling, update `static/style.css` and the CSS emitted by `export_static.py` where applicable.
3. Add user-facing examples to the Markdown Formatting Guide in `templates/index.html`.
4. Confirm the behavior is represented in both the live app and an exported standalone page.

Avoid reintroducing separate copies of the parser in `static/script.js` or `export_static.py`; export generation should embed the shared source.

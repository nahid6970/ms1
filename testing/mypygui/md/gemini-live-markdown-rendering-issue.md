# Gemini Live Markdown rendering issue

## Symptoms

- Assistant responses sometimes display literal `<br>` text inside table cells and list items. Gemini may wrap the tag in backticks, for example `` `<br>` ``.
- There is too much vertical space between headings and the following content, and between list items.
- The first heading before a table looked correct in the latest screenshot; spacing elsewhere still looked too large.

## Context

The conversation UI renders assistant messages through `gemini-live-app/src/Markdown.jsx` using `react-markdown`, `remark-gfm`, `remark-math`, and `rehype-katex`. Markdown styling is in `gemini-live-app/src/style.css`.

Raw HTML is not enabled in `react-markdown`, so HTML-like text such as `<br>` can appear literally. A previous remark-tree conversion did not resolve the displayed case, likely because the model formatted the tag as inline code and/or because the table cell parsing path differed. CSS margin overrides were also tried, but the reported spacing did not improve.

## Next investigation

1. Reproduce with the exact response text, including the table, headings, list, and literal/backtick-wrapped `<br>` tags.
2. Inspect the Markdown AST for the response to see how each `<br>` is tokenized, especially in GFM table cells and list items.
3. Decide how to handle the formatting tags consistently. A preprocessing step can strip or normalize them before Markdown parsing; avoid enabling arbitrary raw HTML unless it is sanitized.
4. Inspect the rendered DOM and computed margins for headings, lists, list paragraphs, and tables. Check that later CSS rules do not override the intended compact spacing.
5. Rebuild and reopen the packaged Windows app after a verified fix.

## Screenshot reference

The report showed a study-note table about gerunds and participles. Literal `<br>` text appeared in table cells and after list text. The 10-second summary heading and list had large vertical gaps.

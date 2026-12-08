# Image Markdown Feature

## Feature Overview
Added support for standard markdown image syntax with extended options for custom dimensions. This allows users to embed images directly into table cells with optional resizing.

## Syntax
- **Standard:** `![alt text](url)`; alt text may be empty: `![](url)`.
- **With Width:** `![alt;width](url)` (e.g., `![My Image;200px](https://example.com/img.jpg)`)
- **With Width & Height:** `![alt;width;height](url)` (e.g., `![My Image;100%;150px](https://example.com/img.jpg)`)
- **Height Only:** `![alt;;height](url)` (e.g., `![My Image;;150px](https://example.com/img.jpg)`)

## Features
- **Responsive by Default:** Images without specified width use `max-width: 100%` and `height: auto` to fit cell boundaries.
- **Custom Sizing:** Width and height support common CSS units (`px`, `%`, `em`, etc.) via the alt-text parameter splitting logic. Static exports constrain images to the cell width and a 320px maximum height so large photos stay inside the grid.
- **Alt Text:** Preserves standard accessibility by mapping the first part of the brackets to the `alt` attribute.
- **F3 Formatter:** Select a URL and use the image button next to Link to open a separate popup with Alt text, Width, and Height fields. For example, `![Product photo;300px;200px](url)`. Leave fields blank for `![](url)`.
- **Clear Syntax:** The F3 clear formatting action removes image alt text and dimensions while keeping the image URL.
- **Convex uploader:** The image toolbar button uploads files and immediately shows previews and copyable links. Older uploads appear only after opening **History**. See [Convex Image Uploads](CONVEX_IMAGE_UPLOADS.md).
- **Static Export Support:** Full compatibility with `export_static.py` for offline viewing.

## Implementation Details

### 1. Detection (`static/script.js`)
- Updated `checkHasMarkdown(value)` to include `str.includes('![')`.
- This ensures the "Markdown" badge appears and the preview overlay is triggered.

### 2. Parsing Logic (`static/script.js`)
- Integrated into `parseMarkdownInline()` and `oldParseMarkdownBody()`.
- Regex: `/!\[([^\]]*)\]\(([^)]+)\)/g` (allows empty alt text)
- Logic splits the bracket content by `;` to extract dimensions.

### 3. Stripping (`static/script.js`)
- General plain-text conversion retains image alt text; F3's clear formatting action specially keeps the image URL and removes alt text and dimensions.

### 4. Static Rendering (`export_static.py`)
- Synced `hasMarkdown` detection and parsing logic into the Python export script.
- Uses identical regex and dimension handling for visual consistency.

### 5. Styling (`static/style.css`)
- Added `.markdown-preview img` styles:
  ```css
  max-width: 100%;
  height: auto;
  display: block;
  margin: 5px 0;
  ```

### 6. User Documentation (`templates/index.html`)
- Added a dedicated "Images" section to the Markdown Formatting Guide modal.

## Examples

| Syntax | Description |
|--------|-------------|
| `![Logo](https://example.com/logo.png)` | Default fit (max-width 100%) |
| `![](https://example.com/logo.png)` | No alt text or explicit dimensions |
| `![Banner;100%](https://example.com/b.jpg)` | Full cell width |
| `![Icon;32px;32px](https://example.com/i.png)` | Specific thumbnail size |

When setting only a height, leave the width position empty, for example `![Photo;;200px](https://example.com/photo.jpg)`.

## Uploading Images

Use the image toolbar button beside Settings to select or drag in image files. Each newly uploaded image appears immediately with a preview and a copyable link. The **History** button loads older uploads on demand; each history item can be copied or deleted from Convex storage.

## Date Completed
2026-04-18

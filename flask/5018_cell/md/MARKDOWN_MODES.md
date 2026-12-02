# Markdown View Modes

The application supports three distinct view modes for markdown-enabled cells, managed by two dedicated buttons in the toolbar.

## Mode Overview

| Button | Mode | ID | Behavior |
| :--- | :--- | :--- | :--- |
| **📝 (Raw)** | **Raw Mode** | 0 | Shows the raw markdown text inside a standard `<textarea>` or `<input>`. No formatting is applied. |
| **👁️ (Standard)** | **Standard Mode** | 1 | **Blur:** Shows clean rendered HTML.<br>**Focus:** Shows rendered HTML with dimmed syntax markers (`.syn-marker`). |
| **✨ (Clean)** | **Clean Mode** | 2 | **Blur:** Shows clean rendered HTML.<br>**Focus:** Shows rendered HTML with **completely hidden** syntax markers. |

## Controls

### 1. Raw Mode Toggle (📝)
- **Click:** Switches between **Raw Mode** and your last used **Visual Mode**.
- **Visual:** Active when 📝 icon is fully opaque.

### 2. Visual Mode Toggle (👁️ / ✨)
- **Click / Right-Click:** Cycles between **Standard Mode** and **Clean Mode**.
- **Visual:** Active when icon is fully opaque.
- **Icon Change:** Icon changes to **👁️** for Standard and **✨** for Clean mode.
- **Indicator:** In **Clean Mode**, the ✨ icon also has a **Magenta Glow**.

## Mode Persistence

The current mode is persisted in `localStorage` under `markdownPreviewMode`.
- `0`: Raw Mode
- `1`: Standard Markdown Mode
- `2`: Clean Markdown Mode

## Per-Cell Standard Markdown Mode

Independent of the global view mode, individual cells can be switched to **Standard Markdown** rendering via the right-click context menu → **Standard Markdown**.

| Property | Detail |
| :--- | :--- |
| **Parser** | `marked.js` (CommonMark + GFM) loaded from CDN |
| **Math** | `$...$` inline and `$$...$$` display via KaTeX (same library as the rest of the app) |
| **Storage** | `standardMarkdown: true` in that cell's `cellStyles` entry |
| **Override** | Renders even when the global mode is Raw |
| **Styling** | `.standard-markdown-preview` CSS class — `white-space: normal`, heading sizes, list indentation, blockquote border, code fence dark background, GFM table borders |
| **Export** | `export_static.py` includes the same `marked.js` CDN + KaTeX extension and applies custom color syntaxes enabled with **In MD** |
| **Limitation** | App-specific custom syntax does not apply unless that custom color syntax is enabled with **In MD** |

This mode is for cells containing content pasted from websites, documentation, or any source that uses standard markdown rather than the app's custom syntax.

## Technical Implementation

### CSS Classes
The active mode is applied as a class to the `#dataTable` element:
- **Raw Mode:** `.hide-markdown-preview` (Standard inputs are shown, previews are hidden).
- **Clean Mode:** `.clean-markdown-mode`.

### Syntax Hiding (Clean Mode)
In Clean Mode, syntax markers are hidden via CSS while the parent styled elements remain visible:
```css
.clean-markdown-mode .syn-marker {
    display: none !important;
}
```

### Toggle Logic (`static/script.js`)
The `setMode(mode)` function manages the transitions:
1. Updates CSS classes on the table.
2. Updates UI indicators (checkboxes, active label classes).
3. Updates `localStorage`.
4. Calls `renderTable()` to refresh the view.

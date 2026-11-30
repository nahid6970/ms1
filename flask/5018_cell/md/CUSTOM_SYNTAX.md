# Custom Color Syntax

Users can define their own custom highlighting rules through the Settings menu. This allows for personalized styling of text using unique markers.

## Usage
**Syntax:** `{marker}text{marker}`

### Table Support
Custom color syntax works across multiple table cells:
- **Example:** `¿¿Cell1 | Cell2 | Cell3¿¿` applies the custom syntax to all three cells
- Each cell gets properly closed syntax: `¿¿Cell1¿¿ | ¿¿Cell2¿¿ | ¿¿Cell3¿¿`
- Works in both pipe tables (`|`) and comma tables (`Table*N`)
**Example:** If marker is `++`, syntax is `++text++`.

## Settings Interface
The Custom Syntax settings have been completely redesigned for better usability:

### Management Table
- **Marker**: The characters used to wrap your text (max 4 chars).
- **Colors**: Set distinct Background (BG) and Foreground (FG) colors.
- **Format**: Toggle **Bold**, *Italic*, or <u>Underline</u> styles.
- **Preview**: See exactly how your syntax will look in real-time.

### Color Picker
The integrated color picker features a split-pane design:
1.  **Preset Grid**: A quick-select grid of standard harmonious colors on the left.
2.  **Advanced Controls**: A right-side panel containing:
    - **🎲 Random**: Instantly generates a harmonious pair of random colors.
    - **Custom Hex**: Input any hex code (e.g., `#FF0055`) for precise styling.

## Storage
Custom syntaxes are saved to the server (`/api/custom-syntaxes`) and persist across sessions.

## F3 Selection
When F3 selects rendered text wrapped in a configured custom syntax, the syntax markers appear as clickable controls beside the in-cell selection. Their positions are aligned to the matching rendered text when raw syntax offsets do not line up with the preview. Click either marker to include the complete wrapped text and both markers in the selection; click either marker again to return to the original text-only selection. This also works when custom syntax is nested with built-in Markdown formats. Nested marker controls are stacked so each pair can be selected independently.

Hold **Shift** and left-click either custom marker to open the F3 Quick Formatter for its content. Choosing another format replaces the existing marker pair. Hold **Alt** and left-click either custom marker to remove that marker pair while keeping its content. A normal click continues to include or exclude the wrapped text from the F3 selection.

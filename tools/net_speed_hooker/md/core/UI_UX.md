# UI/UX Specifications & Design System — NetSpeed Hooker

## 1. Visual Design Themes & Palette

The application implements a multi-theme architecture designed for high-density telemetry visualization without cognitive overload.

### Cyberpunk Dark Theme (Desktop Core / High-Contrast Mode)
Optimized for visibility during high-frequency monitoring.
- Background: `#050505` (Deep Carbon)
- Panel Surface: `#111111` (Matte Charcoal)
- Primary Accent (Cyan): `#00F0FF` (Download vectors & active borders)
- Secondary Accent (Yellow): `#FCEE0A` (Headings & total summary)
- Operational Colors: `#00ff21` (Green/Success), `#FF003C` (Red/Danger), `#ff934b` (Orange/Upload).
- Dim Borders: `#3a3a3a`

### GlassWire Dark Purple Theme (Web Dashboard Default)
- Background Top: `#403b7e` | Background Main: `#35306a`
- Download Wave: `#5aa8ff` (Soft fill `#54aeff` to `#5e46d6`)
- Upload Wave: `#d45cb0` (Soft fill `#da5cb2` to `#9a3ab8`)

### Clean Light Theme
- Background: `#f3f4ff` | Cards: `#ffffff`
- Borders: `#cbd4e4` | Text: `#1f2937`

## 2. Canvas Spline Graphing & Scrubber Navigation

The primary monitor view renders velvety, anti-aliased spline waves representing continuous bandwidth throughput over time.

Wave layers are cached in an offscreen canvas when supported, with a regular canvas fallback. Graph redraw requests are coalesced through `requestAnimationFrame`; changing data, dimensions, or display settings invalidates the cached layer, while hover and selection overlays can redraw separately. This reduces repeated spline work during dashboard updates.

### Mathematical Smoothing Modes (`smoothSelect`)
Calculated via moving average interpolation across temporal buckets:
1. **Raw**: Unsmoothed step-function rendering exact byte deltas per polling interval.
2. **Balanced**: 3-point weighted rolling average to eliminate jitter while preserving abrupt spikes.
3. **Smooth**: Multi-pass Gaussian-style smoothing for organic, continuous wave generation.

### Scrubber Interaction (`scrubber-wrap`)
- Dual-handle range slider allowing temporal trimming of the visualized dataset.
- Real-time zoom-to-selection (`gsZoomBtn`) filtering secondary breakdown sidebars to the exact timestamps selected in the mini-graph.

## 3. Custom Frosted Glass Dropdown Components (`upgradeSelect`)

Standard HTML `<select>` elements are intercepted and transformed into custom accessible components (`cselect`).

### Architectural Behavior
- Replaces native dropdowns with a floating absolute container (`cselect-menu`) featuring `backdrop-filter: blur(12px)`.
- Includes real-time client-side filtering (`cselect-search`) for dropdowns exceeding 10 items.
- Dynamic positioning calculation ensures menus flip upwards (`class="up"`) when viewport space is constrained.
- Keyboard accessible (`Esc` to close, arrow key navigation).

## 4. Typography & Dynamic Font Injection

System typography is managed via a centralized font registry (`DEFAULT_FONTS`). The settings panel allows users to reassign font families across functional targets without recompilation.

### Functional Typography Targets
- **Body & UI Text**: Interfaces, buttons, general descriptions.
- **Headings & Titles**: Card titles, brand identifiers, major headers.
- **Numbers & Speeds**: KPI callouts, telemetry values, gauges.
- **Tables & Lists**: Executable rows, hostnames, connection tables.
- **Nav & Toolbar**: Top navigation buttons, pill selectors.
- **Graph & Tooltip**: Axis labels, timestamp tooltips, hover cards.

### System Font enumeration
The monitoring service queries the Windows Registry (`HKLM` and `HKCU` Fonts hives) to build an authorized list of installed typefaces, filtering out symbol fonts (`@`) and stripping style suffixes (Bold/Italic) to ensure clean CSS injection.

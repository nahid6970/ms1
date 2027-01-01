# UI/UX Patterns & Component Reference

Visual design system, interaction patterns, and reusable component documentation.

---

## Design Philosophy

**Core Principles**:
1. **Dark-First**: Entire UI designed for dark mode (no light theme)
2. **Minimalist**: Clean, uncluttered interfaces with ample whitespace
3. **Motion-Rich**: Smooth transitions and micro-interactions
4. **Content-First**: UI chrome fades into background, video cards take center stage
5. **No Framework**: Vanilla JavaScript + Tailwind utility classes

---

## Color Palette

### Brand Colors
- **Primary (Red)**: `#dc2626` (red-600) — YouTube red, used for primary actions
- **Accent (Amber)**: `#f59e0b` (amber-500) — Shorts feed, playlist badges
- **Accent (Sky)**: `#0ea5e9` (sky-500) — Watch Later, playlist pills
- **Accent (Violet)**: `#8b5cf6` (violet-500) — Long Videos feed

### Background Layers
- **Base**: `#090d16` (custom dark-950) — Body background
- **Elevated**: `#0f172a` (slate-900) — Cards, panels, modals
- **Interactive**: `#1e293b` (slate-800) — Hover states, secondary buttons
- **Borders**: `#334155` (slate-700) — Card borders, dividers

### Text Colors
- **Primary**: `#f1f5f9` (slate-100) — Body text
- **Secondary**: `#94a3b8` (slate-400) — Metadata, captions
- **Tertiary**: `#64748b` (slate-500) — Placeholders, disabled
- **Inverted**: `#000000` (black) — White pill badge text

### Semantic Colors
- **Success**: `#10b981` (emerald-500) — Positive actions, checkmarks
- **Danger**: `#f43f5e` (rose-500) — Delete, errors
- **Warning**: `#f59e0b` (amber-500) — Cautions, alerts
- **Info**: `#3b82f6` (blue-500) — Informational messages

---

## Typography

### Font Stack
```css
font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, 
             "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
```

### Type Scale
| Name | Size | Weight | Usage |
|------|------|--------|-------|
| **Display** | 3rem (48px) | Bold 700 | Page hero titles |
| **H1** | 1.875rem (30px) | Bold 700 | Page titles |
| **H2** | 1.5rem (24px) | SemiBold 600 | Section headers |
| **H3** | 1.25rem (20px) | SemiBold 600 | Card titles |
| **Body** | 0.875rem (14px) | Regular 400 | Body text, video titles |
| **Small** | 0.75rem (12px) | Medium 500 | Metadata, captions |
| **Tiny** | 0.625rem (10px) | Bold 700 | Badges, counts |

### Line Height
- **Tight**: 1.25 — Headings, single-line text
- **Snug**: 1.375 — Video titles, multi-line headings
- **Normal**: 1.5 — Body text (default)
- **Relaxed**: 1.625 — Long-form content (not used currently)

---

## Spacing System

Tailwind's default 4px base unit scale:
- `0.5` = 2px
- `1` = 4px
- `2` = 8px
- `3` = 12px
- `4` = 16px
- `6` = 24px
- `8` = 32px
- `12` = 48px
- `16` = 64px
- `20` = 80px

**Common Patterns**:
- Card padding: `p-6` (24px)
- Section gaps: `gap-6` (24px)
- Modal margins: `px-4 sm:px-6 lg:px-8` (responsive)
- Button padding: `px-4 py-2` (16px × 8px)

---

## Elevation (Shadows)

### Shadow Levels
```css
/* Soft Panel (cards, modals) */
box-shadow: 0 18px 48px rgba(2, 6, 23, 0.35);

/* Nav Bar (sticky header) */
box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);

/* Video Card Hover */
box-shadow: 0 8px 24px rgba(0, 0, 0, 0.5);

/* Toast Messages */
box-shadow: 0 12px 32px rgba(127, 29, 29, 0.35);
```

### Usage Guidelines
- **None**: Flat buttons, inline text
- **Soft**: Cards, panels (default elevation)
- **Medium**: Hover states, interactive elements
- **Heavy**: Modals, toasts (top z-index)

---

## Border Radius

| Size | Value | Usage |
|------|-------|-------|
| **sm** | 4px | Badges, pills |
| **md** | 6px | Buttons, inputs |
| **lg** | 8px | Cards, panels |
| **xl** | 12px | Modals, large cards |
| **2xl** | 16px | Video thumbnails |
| **full** | 9999px | Circles (avatars, toggles) |

---

## Animations

### Keyframes (CSS)

#### Page Enter
```css
@keyframes page-enter {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}
/* Applied to: <main class="page-shell"> */
```

#### Card Enter
```css
@keyframes card-enter {
  from { opacity: 0; transform: translateY(16px) scale(0.98); }
  to { opacity: 1; transform: translateY(0) scale(1); }
}
/* Applied to: video cards with staggered delay */
```

#### Toast In/Out
```css
@keyframes toast-in {
  from { opacity: 0; transform: translateY(1rem) scale(0.95); }
  to { opacity: 1; transform: translateY(0) scale(1); }
}
@keyframes toast-out {
  from { opacity: 1; transform: translateY(0) scale(1); }
  to { opacity: 0; transform: translateY(0.5rem) scale(0.95); }
}
```

#### Sync Pulse (Refresh Button)
```css
@keyframes sync-pulse {
  0%, 100% { transform: translateY(0) scale(1); }
  50% { transform: translateY(-1px) scale(1.05); }
}
@keyframes sync-spin {
  to { transform: rotate(360deg); }
}
/* Applied to: #refreshButton.is-syncing */
```

### Transition Durations
- **Fast**: 150ms — Hover states, button clicks
- **Normal**: 300ms — Default (Tailwind), card animations
- **Slow**: 500ms — Page transitions, large modals

### Easing Functions
- **Ease Out**: `cubic-bezier(0.16, 1, 0.3, 1)` — Toasts, page enter
- **Ease In-Out**: `ease-in-out` — Sync pulse, smooth loops
- **Linear**: `linear` — Spin animations (refresh icon)

---

## Component Patterns

### Video Card

**Structure**:
```html
<article id="video-{videoId}" class="motion-card group relative">
  <a href="{videoLink}" target="_blank" onclick="markVideoSeen('{videoId}')">
    <!-- Thumbnail -->
    <div class="relative overflow-hidden rounded-2xl">
      <img src="{thumbnail}" class="aspect-video object-cover" />
      <span class="duration-badge">{duration}</span>
      {#if isPlaylist}
        <span class="playlist-badge">Playlist</span>
      {/if}
    </div>
    <!-- Title + Metadata -->
    <div class="mt-3 space-y-1.5">
      <h3 class="line-clamp-2 text-sm font-semibold">{title}</h3>
      <div class="flex items-center gap-2 text-xs text-slate-400">
        <img src="{channelThumbnail}" class="h-6 w-6 rounded-full" />
        <span>{channelName}</span> · <span>{timeAgo}</span>
        <button onclick="toggleRead('{id}', '{videoId}')" class="eye-icon">
          {#if isNew}👁{:else}👁‍🗨{/if}
        </button>
      </div>
    </div>
  </a>
  <!-- Hover Actions -->
  <div class="hover-actions">
    <button onclick="toggleFavorite('{id}')" title="Save to Favorites">⭐</button>
    <button onclick="toggleWatchLater('{id}')" title="Watch Later">🕐</button>
    <button onclick="toggleLong('{id}')" title="Long Video">⏳</button>
    <button onclick="deleteVideo('{id}', '{title}')" title="Delete">🗑</button>
  </div>
</article>
```

**States**:
- **Default**: White border, semi-transparent bg
- **Hover**: Scale 1.02, elevated shadow, hover actions visible
- **Active (clicked)**: Brief scale 0.98 (via CSS `:active`)

**Variants**:
- **Unseen**: Eye icon filled (white)
- **Seen**: Eye-slash icon (grey)
- **Favorite**: Gold star icon (solid)
- **Watch Later**: Sky-blue clock icon (solid)
- **Long**: Violet hourglass icon (solid)
- **Playlist**: Amber badge (top-left, "Playlist" label)

---

### Channel Card

**Structure**:
```html
<article id="channel-{channelId}" class="soft-panel">
  <!-- Header: Avatar + Name -->
  <div class="flex items-start gap-4">
    <img src="{thumbnail}" class="h-16 w-16 rounded-full" />
    <div class="flex-1">
      <h3 class="text-lg font-bold">{channelName}</h3>
      <p class="text-xs text-slate-400">Updated {timeAgo} · {videoCount} videos</p>
      {#if folder}
        <span class="folder-badge">{folder}</span>
      {/if}
      {#if folderOnly}
        <span class="badge-icon">📁</span>
      {/if}
      {#if shortsThresholdSeconds !== 180}
        <span class="badge-icon">⏱ ≤ {shortsThresholdSeconds}s</span>
      {/if}
    </div>
  </div>
  <!-- Actions -->
  <div class="mt-4 flex flex-wrap gap-2">
    <button onclick="refreshChannel('{channelId}')" class="icon-button">🔄</button>
    <button onclick="openRulesModal('{channelId}')" class="icon-button">🎚</button>
    <button onclick="openPlaylistsPanel('{channelId}')" class="icon-button">📋</button>
    <button onclick="openChannelSettings('{channelId}')" class="icon-button">⚙</button>
    <button onclick="toggleChannel('{channelId}')" class="icon-button">⚡</button>
    <button onclick="removeChannel('{channelId}', '{channelName}')" class="icon-button">🗑</button>
  </div>
</article>
```

**States**:
- **Enabled**: Full opacity, all actions clickable
- **Disabled**: 50% opacity, greyed out, "Disabled" badge

**Badges**:
- **Folder**: Slate-blue pill with folder name
- **Folder Only**: Folder icon badge (orange border)
- **Shorts Cutoff**: Stopwatch icon + "≤ Xs" (if ≠ 180s)

---

### Button Variants

#### Primary Button
```html
<button class="bg-red-600 hover:bg-red-500 text-white px-6 py-2 rounded-lg font-semibold transition">
  Add Channel
</button>
```

#### Secondary Button
```html
<button class="bg-slate-800 hover:bg-slate-700 text-slate-200 px-4 py-2 rounded-lg text-sm transition">
  Cancel
</button>
```

#### Icon Button
```html
<button class="icon-button h-10 w-10 flex items-center justify-center rounded-lg hover:bg-slate-800 transition">
  <i class="fa-solid fa-sync text-lg"></i>
</button>
```

#### Navbar Icon (with badge)
```html
<a href="index.html" class="nav-link relative flex h-10 w-10 items-center justify-center rounded-lg hover:bg-slate-800 transition" title="Main Feed">
  <i class="fa-brands fa-youtube text-lg"></i>
  {#if unseenCount > 0}
    <span class="badge-count">{unseenCount}</span>
  {/if}
</a>
```

---

### Modal/Popup

**Structure**:
```html
<!-- Backdrop -->
<div class="fixed inset-0 bg-black/60 backdrop-blur-sm z-50" onclick="closeModal()"></div>

<!-- Modal Panel -->
<div class="fixed inset-0 z-50 flex items-center justify-center p-4">
  <div class="popup-panel bg-slate-900 border border-slate-800 rounded-xl shadow-2xl max-w-2xl w-full max-h-[90vh] overflow-hidden">
    <!-- Header -->
    <div class="flex items-center justify-between p-6 border-b border-slate-800">
      <h2 class="text-lg font-bold text-white">Modal Title</h2>
      <button onclick="closeModal()" class="text-slate-400 hover:text-white transition">
        <i class="fa-solid fa-xmark"></i>
      </button>
    </div>
    <!-- Body (scrollable) -->
    <div class="popup-scrollbar p-6 overflow-y-auto max-h-[calc(90vh-10rem)]">
      <!-- Content here -->
    </div>
    <!-- Footer (optional) -->
    <div class="flex items-center justify-end gap-3 p-6 border-t border-slate-800">
      <button onclick="closeModal()" class="secondary-button">Cancel</button>
      <button onclick="confirmAction()" class="primary-button">Confirm</button>
    </div>
  </div>
</div>
```

**Scrollbar Styling** (`.popup-scrollbar`):
```css
.popup-scrollbar {
  scrollbar-color: #475569 #0f172a; /* thumb track */
  scrollbar-width: thin;
}
.popup-scrollbar::-webkit-scrollbar {
  width: 10px;
}
.popup-scrollbar::-webkit-scrollbar-track {
  background: #0f172a;
  border-left: 1px solid rgba(51, 65, 85, 0.55);
}
.popup-scrollbar::-webkit-scrollbar-thumb {
  background: #475569;
  border: 2px solid #0f172a;
  border-radius: 9999px;
}
```

---

### Toast Notification

**Structure**:
```html
<div class="toast-enter p-3.5 px-4 rounded-xl border backdrop-blur-md flex items-center justify-between gap-3 shadow-2xl {colorClass}">
  <div class="flex items-center space-x-3 min-w-0">
    <i class="fa-solid {iconClass} text-base"></i>
    <span class="text-xs font-medium text-slate-200">{message}</span>
  </div>
  <button onclick="dismissToast(this.parentElement)" class="text-slate-400 hover:text-white transition">
    <i class="fa-solid fa-xmark text-sm"></i>
  </button>
</div>
```

**Color Classes**:
- **Success**: `bg-slate-900/95 border-emerald-500/40 text-emerald-300`
- **Error**: `bg-slate-900/95 border-rose-500/40 text-rose-300`
- **Info**: `bg-slate-900/95 border-amber-500/40 text-amber-300`

**Container** (`#flashMessages`):
```css
#flashMessages {
  position: fixed;
  bottom: 1.5rem;
  right: 1.5rem;
  z-index: 100;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
  max-width: 26rem;
}
```

---

### Channel Avatar Strip

**Structure**:
```html
<div class="sticky top-[calc(var(--navbar-height,0px)+1rem)] z-20 bg-slate-900/95 border-b border-slate-800 px-4 py-2">
  <div class="avatar-stack">
    {#each channels as channel}
      <a href="index.html?channelId={channel.channelId}&folder={folder}" class="avatar-item" style="z-index: {30 - index}">
        <img src="{channel.thumbnail}" class="h-9 w-9 rounded-full {isSelected ? 'ring-2 ring-white' : ''}" title="{channel.name}" />
      </a>
    {/each}
  </div>
  {#if playlistId}
    <button onclick="clearPlaylistView()" class="sticky-pill bg-sky-600/20 border-sky-500/40 text-sky-300">
      × Playlist
    </button>
  {/if}
</div>
```

**Avatar Hover Animation** (see `styles.css`):
- Hover scale 1.22 + translateY(-2px)
- Adjacent avatars push away (translateX + scale)
- Z-index dynamic stacking
- Box-shadow elevation

---

### Form Elements

#### Text Input
```html
<input type="text" 
       placeholder="Search channels or paste YouTube URL to add..." 
       class="bg-slate-950 border border-slate-700 rounded-lg px-3.5 py-2 text-sm text-white focus:outline-none focus:border-red-500 transition" 
       autocomplete="off" 
       spellcheck="false" />
```

#### Select Dropdown
```html
<select class="bg-slate-950 border border-slate-700 rounded-lg px-4 py-2.5 text-sm text-white focus:outline-none focus:border-red-500 transition">
  <option value="all">All Videos</option>
  <option value="unseen">Unseen Videos</option>
  <option value="seen">Seen Videos</option>
</select>
```

#### Toggle Switch
```html
<label class="relative inline-flex items-center cursor-pointer">
  <input type="checkbox" id="hideShorts" class="sr-only peer" />
  <div class="relative h-7 w-12 rounded-full bg-slate-700 transition 
              peer-checked:bg-red-600 peer-focus-visible:ring-2 peer-focus-visible:ring-red-400 
              after:absolute after:left-1 after:top-1 after:h-5 after:w-5 
              after:rounded-full after:bg-white after:shadow after:transition 
              peer-checked:after:translate-x-5"></div>
</label>
```

#### Textarea
```html
<textarea class="bg-slate-950 border border-slate-700 rounded-lg px-4 py-3 text-sm text-white focus:outline-none focus:border-red-500 transition resize-y min-h-[10rem]" 
          placeholder=":Allow-Rules:&#10;keyword1&#10;keyword2&#10;&#10;:Block-Rules:&#10;spam&#10;&#10;:Playlists:&#10;https://youtube.com/playlist?list=PL..."></textarea>
```

---

### Badges & Pills

#### Count Badge (Navbar)
```html
<span class="absolute -top-1.5 -right-1.5 text-[10px] font-extrabold text-red-400 leading-none">
  {count}
</span>
```

#### Pill Badge (Header)
```html
<span class="inline-flex items-center px-2.5 py-1 rounded-full bg-white text-xs font-bold text-black shadow-md">
  {count}
</span>
```

#### Folder Badge (Channel Card)
```html
<span class="inline-flex items-center px-2 py-0.5 rounded bg-slate-700 text-[10px] font-semibold text-slate-300">
  📁 {folderName}
</span>
```

#### Icon Badge (Custom Threshold)
```html
<span class="inline-flex items-center px-1.5 py-0.5 rounded border-2 border-orange-500/50 text-[9px] font-bold text-orange-300">
  ⏱ ≤ 180s
</span>
```

---

### Scrollbar Customization

**Problem**: Default scrollbars are light-colored on dark backgrounds (jarring contrast)

**Solution**: Custom dark scrollbar via `::-webkit-scrollbar` pseudo-elements

```css
.popup-scrollbar {
  scrollbar-color: #475569 #0f172a; /* Firefox */
  scrollbar-width: thin;
  color-scheme: dark; /* Ensures native form controls use dark theme */
}

.popup-scrollbar::-webkit-scrollbar {
  width: 10px;
}

.popup-scrollbar::-webkit-scrollbar-track {
  background: #0f172a;
  border-left: 1px solid rgba(51, 65, 85, 0.55);
}

.popup-scrollbar::-webkit-scrollbar-thumb {
  background: #475569;
  border: 2px solid #0f172a;
  border-radius: 9999px;
}

.popup-scrollbar::-webkit-scrollbar-thumb:hover {
  background: #64748b;
}

.popup-scrollbar::-webkit-scrollbar-corner {
  background: transparent; /* Prevents white corner box */
}

.popup-scrollbar::-webkit-resizer {
  background-color: #0f172a; /* Prevents white resizer grip on textareas */
}
```

**Critical**: Always set `color-scheme: dark` on dark modals/textareas to prevent white corners/resizers in Chromium.

---

## Responsive Breakpoints

| Name | Min Width | Usage |
|------|-----------|-------|
| **sm** | 640px | Mobile → Tablet transition |
| **md** | 768px | Tablet → Desktop (video grid 2→3 cols) |
| **lg** | 1024px | Desktop → Wide desktop (max-width container) |

**Common Patterns**:
```html
<!-- Single column mobile, 2 cols tablet, 3 cols desktop -->
<div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">

<!-- Responsive padding -->
<main class="px-4 sm:px-6 lg:px-8">

<!-- Hide on mobile, show on desktop -->
<div class="hidden lg:block">

<!-- Stack on mobile, row on desktop -->
<div class="flex flex-col sm:flex-row gap-4">
```

---

## Z-Index Layers

| Layer | Z-Index | Elements |
|-------|---------|----------|
| **Base** | 0 | Video cards, channel cards |
| **Elevated** | 10 | Hover states, dropdowns |
| **Sticky** | 20 | Channel avatar strip |
| **Navbar** | 70 | Fixed top navigation |
| **Modal Backdrop** | 50 | Semi-transparent overlay |
| **Modal Panel** | 50 | Modal content (same as backdrop, but rendered after) |
| **Toast** | 100 | Flash messages (always on top) |

**Rule**: Never use arbitrary z-index values. Use predefined layers.

---

## Loading States

### Skeleton Loader (Future)
**Current**: Shows "Loading..." text  
**Future**: Animated skeleton cards (grey boxes pulsing)

### Spinner
**Current**: FontAwesome `fa-circle-notch fa-spin` icon  
**Usage**: Page load, empty states

### Progress Bar (Not Implemented)
**Future**: Linear progress bar at top of page during refresh

---

## Empty States

### No Videos
```html
<div class="col-span-full py-20 text-center text-slate-600">
  <i class="fa-solid fa-inbox text-5xl mb-4 opacity-30"></i>
  <p class="text-lg">No videos found</p>
  <p class="text-sm mt-2">Try adjusting your filters or refreshing channels</p>
</div>
```

### No Channels
```html
<div class="text-center py-20 text-slate-600">
  <i class="fa-solid fa-tv text-5xl mb-4 opacity-30"></i>
  <p class="text-lg">No channels yet</p>
  <p class="text-sm mt-2">Paste a YouTube URL above to get started</p>
</div>
```

---

## Error States

### Convex Not Configured
```html
<div class="fixed inset-0 flex items-center justify-center bg-slate-950 p-4">
  <div class="max-w-md text-center">
    <i class="fa-solid fa-triangle-exclamation text-6xl text-rose-500 mb-6"></i>
    <h1 class="text-2xl font-bold text-white mb-3">Convex URL Not Configured</h1>
    <p class="text-slate-400 mb-6">Paste your deployment URL into <code class="text-red-400">public/js/config.js</code></p>
    <a href="README.md" class="text-red-400 hover:underline">View Setup Instructions</a>
  </div>
</div>
```

### Network Error (Toast)
```javascript
flash("Failed to refresh channel. Check your internet connection.", "danger");
```

---

## Accessibility Patterns

### Focus Visible
```css
/* Tailwind default applies to all interactive elements */
:focus-visible {
  outline: 2px solid #dc2626; /* red-600 */
  outline-offset: 2px;
}
```

### ARIA Labels
```html
<button onclick="refreshChannel('{channelId}')" aria-label="Refresh {channelName}">
  <i class="fa-solid fa-sync"></i>
</button>
```

### Screen Reader Only Text
```html
<span class="sr-only">Unseen videos:</span>
<span class="badge-count">5</span>
```

---

## Print Styles (Not Implemented)

**Future**: Print-optimized layouts for channel lists, video archives

---

## Dark Mode (Active by Default)

**No light mode toggle** — Entire UI assumes dark background.

**System Preference**: Does NOT respect `prefers-color-scheme` (always dark).

**Future**: Optional light theme toggle in Settings.

---

## Icon Library (Font Awesome 6.4.0)

### Common Icons
| Icon | Class | Usage |
|------|-------|-------|
| YouTube | `fa-brands fa-youtube` | Main feed nav |
| TV | `fa-solid fa-tv` | Channels nav |
| Clock | `fa-solid fa-clock` | Watch Later |
| Hourglass | `fa-solid fa-hourglass` | Long Videos |
| Star | `fa-solid fa-star` | Favorites |
| Eye | `fa-solid fa-eye` | Mark seen |
| Eye-Slash | `fa-solid fa-eye-slash` | Mark unseen |
| Sync | `fa-solid fa-sync` | Refresh |
| Trash | `fa-solid fa-trash` | Delete |
| Gear | `fa-solid fa-gear` | Settings |
| Sliders | `fa-solid fa-sliders` | Rules/filters |
| List | `fa-solid fa-list` | Playlists |
| Ban | `fa-solid fa-ban` | Blocked items |
| Chart-Pie | `fa-solid fa-chart-pie` | Stats |
| Mobile | `fa-solid fa-mobile-screen-button` | Shorts |
| Xmark | `fa-solid fa-xmark` | Close/dismiss |
| Check | `fa-solid fa-check` | Success |
| Triangle-Exclamation | `fa-solid fa-triangle-exclamation` | Error |
| Circle-Info | `fa-solid fa-circle-info` | Info |

---

## Background Gradient

```css
body {
  background:
    radial-gradient(circle at top left, rgba(239, 68, 68, 0.14), transparent 28rem),
    linear-gradient(135deg, #090d16 0%, #111827 48%, #0f172a 100%);
  background-attachment: fixed;
  background-size: cover;
  background-color: #090d16;
}
```

**Effect**: Subtle red glow in top-left corner fading into dark blue-grey gradient.

---

## CSS Variables (Custom Properties)

```css
:root {
  --navbar-height: 64px; /* sm:h-16 */
}

body {
  padding-top: var(--navbar-height, 0px);
}
```

**Usage**: Ensures content doesn't hide under fixed navbar.

---

## Future UI Enhancements

1. **Virtual Scrolling**: Infinite scroll for 1000+ video feeds
2. **Keyboard Navigation**: Vim-style shortcuts (`j`/`k`, `gg`/`G`, `x`, `f`)
3. **Drag & Drop**: Reorder folders, bulk-select videos
4. **Contextual Menus**: Right-click video cards for actions
5. **Video Previews**: Hover over thumbnail → GIF/video preview
6. **Dark/Light Toggle**: Optional light theme
7. **Compact View**: Smaller video cards (list view)
8. **Grid Density**: 2/3/4/5 columns selector
9. **Collapsible Sidebar**: Channel tree navigation
10. **Command Palette**: `Cmd+K` quick actions

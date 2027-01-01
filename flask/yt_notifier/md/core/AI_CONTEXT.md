# YT Notifier — Complete AI Context

> **Upload this ONE file to understand the entire project architecture, features, file locations, and diagnostic commands without reading anything else.**

---

## Project Identity

**YT Notifier** — YouTube channel RSS/API notification feed rebuilt on modern serverless infrastructure:
- **Backend**: Convex (database + backend functions + scheduled jobs)
- **Frontend**: Static HTML/CSS/JS served via Cloudflare Pages
- **Integration**: Frontend talks to Convex via raw HTTP API (`/api/query`, `/api/mutation`, `/api/action`)
- **No SDK, no bundler, no framework** — vanilla JavaScript + Tailwind CSS CDN

---

## Tech Stack

| Layer | Technology | Version | Purpose |
|-------|-----------|---------|---------|
| **Database** | Convex | ^1.17.0 | Document store with reactive queries |
| **Backend** | Convex Functions | TypeScript 5.5+ | Queries, mutations, actions, crons |
| **Frontend** | Static HTML/JS/CSS | Vanilla | No build step, CDN-hosted |
| **Styling** | Tailwind CSS | CDN | Utility-first CSS framework |
| **Icons** | Font Awesome | 6.4.0 | Icon library |
| **XML Parser** | fast-xml-parser | ^4.5.0 | YouTube RSS feed parsing |
| **Hosting** | Cloudflare Pages | - | Static site hosting |
| **Runtime** | Node.js | 18+ | Development environment |
| **Package Manager** | npm | - | Dependency management |

---

## Project Structure

```
yt_notifier/
├── convex/                    # Backend (Convex functions + schema)
│   ├── _generated/           # Auto-generated API types (do not edit)
│   ├── schema.ts             # Database schema (channels, videos, settings, apiQuota)
│   ├── youtube.ts            # YouTube API/RSS helpers (resolve, fetch, parse)
│   ├── channels.ts           # Channel CRUD (add, remove, list, toggle, filters, rules)
│   ├── videos.ts             # Video queries (list, counts, toggle read/fav/watchlater/long)
│   ├── refresh.ts            # Channel/playlist refresh actions (single, all, cron, backfill)
│   ├── stats.ts              # Upload heatmap query
│   ├── settings.ts           # Settings CRUD (show_seen, hide_shorts, feed_limit, api_key)
│   ├── crons.ts              # Scheduled jobs (auto-refresh every 6h)
│   └── tsconfig.json         # TypeScript config for Convex functions
├── public/                    # Static frontend (Cloudflare Pages)
│   ├── css/
│   │   └── styles.css        # Custom CSS (animations, scrollbars, gradients)
│   ├── js/
│   │   ├── config.js         # Convex deployment URL configuration
│   │   └── app.js            # Main frontend logic (HTTP API calls, UI rendering)
│   ├── index.html            # Feed page (main/shorts/watchlater/long/blocked)
│   ├── channels.html         # Manage channels page
│   ├── stats.html            # Stats & heatmap page
│   ├── settings.html         # Settings page
│   └── favicon.svg           # Site favicon
├── scripts/
│   └── run-after-changes.js  # Watch script for auto-deploy (development)
├── md/                        # Documentation
│   ├── core/                 # Current truth
│   │   ├── AI_CONTEXT.md     # This file — complete project context
│   │   ├── ARCHITECTURE.md   # System design & data flow
│   │   ├── FEATURES.md       # Feature catalog with implementation details
│   │   └── UI_UX.md          # UI/UX patterns & component reference
│   ├── changelog/            # History
│   │   ├── RECENT.md         # Latest changes (last 30 days)
│   │   └── DEV.md            # Development log (all changes)
│   └── incidents/
│       └── PROBLEMS_AND_FIXES.md  # Known issues & their solutions
├── .env.local                # Environment variables (CONVEX_URL, git-ignored)
├── .gitignore                # Git ignore rules
├── convex.json               # Convex project config
├── package.json              # Node.js dependencies & scripts
├── wrangler.toml             # Cloudflare Pages config
└── README.md                 # Project overview & setup instructions
```

---

## Feature → File Mapping

| Feature | Backend (Convex) | Frontend (JS/HTML) |
|---------|------------------|-------------------|
| **Add/Remove Channels** | `channels.ts`: `add`, `remove` actions | `app.js`: `addChannel()`, `removeChannel()` + `channels.html` |
| **Enable/Disable Channels** | `channels.ts`: `toggleDisabled` mutation | `app.js`: `toggleChannel()` |
| **Channel Categories/Folders** | `channels.ts`: `updateCategory`, `categories` queries | `app.js`: folder pills, filter dropdowns |
| **Folder Only Mode** | `channels.ts`: `toggleFolderOnly` mutation | `app.js`: channel card folder-only toggle |
| **Channel Rules (Allow/Block/Playlists)** | `channels.ts`: `updateRules` mutation, `youtube.ts`: `parseRulesText()` | `app.js`: rules textarea modal |
| **Playlist Loading** | `refresh.ts`: `loadPlaylistVideos` action, `youtube.ts`: `fetchPlaylistFeedWithApiKey()` | `app.js`: playlists panel, load modal |
| **Playlist Views** | `videos.ts`: `list` query with `playlistId` arg | `app.js`: `?playlistId=` URL param, banner |
| **Video Feed (Main/Shorts/Blocked/Watch Later/Long)** | `videos.ts`: `list` query with `category`/`subCategory` | `index.html` + `app.js`: grid rendering |
| **Unseen/Seen/Favorites Filters** | `videos.ts`: `list` query filters | `app.js`: filter dropdown links |
| **Mark Seen/Unseen** | `videos.ts`: `toggleRead`, `markSeenByVideoId` mutations | `app.js`: eye icon button |
| **Save to Favorites** | `videos.ts`: `toggleFavorite` mutation | `app.js`: star icon button |
| **Watch Later** | `videos.ts`: `toggleWatchLater` mutation | `app.js`: clock icon button |
| **Long Videos** | `videos.ts`: `toggleLong` mutation | `app.js`: hourglass icon button |
| **Shorts Detection** | `channels.ts`: `shortsThresholdSeconds` field, `videos.ts`: `isShortVideo()` helper | `app.js`: per-channel gear modal |
| **Delete Video** | `videos.ts`: `remove` mutation | `app.js`: trash icon button, confirmation |
| **Unread Counts** | `videos.ts`: `unreadCount`, `counts` queries | `app.js`: nav badges |
| **Refresh Channels** | `refresh.ts`: `refreshChannel`, `refreshAll` actions | `app.js`: `refreshAllChannels()`, refresh button |
| **Auto-Refresh Cron** | `crons.ts`: 6-hour interval, `refresh.ts`: `refreshAllCron` | N/A (server-side) |
| **Backfill Durations** | `refresh.ts`: `backfillDurations` action | `app.js`: Check Updates button runs backfill |
| **Upload Heatmap** | `stats.ts`: `heatmap` query | `stats.html` + `app.js`: grid rendering |
| **Settings (show_seen, hide_shorts, feed_limit, api_key)** | `settings.ts`: `updateConfig` mutation | `settings.html` + `app.js`: form submit |
| **Sort Videos (Date/Title)** | Client-side only | `app.js`: `sortVideosByParam()` |
| **YouTube Data API v3 Integration** | `youtube.ts`: API fetching when `apiKey` present, `settings.ts`: key storage | `settings.html`: API key input |
| **Playlist Management Panel** | `youtube.ts`: `listChannelPlaylists` action | `app.js`: playlists modal |
| **Channel Search (Local)** | Client-side filter | `app.js`: `handleChannelSearchInput()` |

---

## Entry Points (Where Major Flows Start)

### Backend Entry Points

| Flow | Entry Function | File | Trigger |
|------|---------------|------|---------|
| **Page Load (Feed)** | `videos:list` query | `convex/videos.ts` | Frontend calls on page load |
| **Page Load (Channels)** | `channels:list` query | `convex/channels.ts` | Frontend calls on page load |
| **Page Load (Stats)** | `stats:heatmap` query | `convex/stats.ts` | Frontend calls on page load |
| **Add Channel** | `channels:add` action | `convex/channels.ts` | User submits channel URL form |
| **Refresh Single Channel** | `refresh:refreshChannel` action | `convex/refresh.ts` | User clicks channel refresh icon |
| **Refresh All Channels** | `refresh:refreshAll` action | `convex/refresh.ts` | User clicks global refresh button |
| **Auto-Refresh (Cron)** | `refresh:refreshAllCron` internal action | `convex/refresh.ts` | Cron schedule (every 6h in prod) |
| **Load Playlist** | `refresh:loadPlaylistVideos` action | `convex/refresh.ts` | User clicks Load button in playlists panel |
| **Mark Video Seen** | `videos:markSeenByVideoId` mutation | `convex/videos.ts` | User clicks video card (opens YouTube) |
| **Toggle Favorite** | `videos:toggleFavorite` mutation | `convex/videos.ts` | User clicks star icon |
| **Delete Video** | `videos:remove` mutation | `convex/videos.ts` | User clicks trash icon + confirms |
| **Save Settings** | `settings:updateConfig` mutation | `convex/settings.ts` | User submits settings form |

### Frontend Entry Points

| Flow | Entry Function | File | Trigger |
|------|---------------|------|---------|
| **Page Initialization** | `window.addEventListener("DOMContentLoaded", init)` | `public/js/app.js` | Browser loads page |
| **Feed Page Init** | `initFeed()` | `public/js/app.js` | `index.html` loads |
| **Channels Page Init** | `initChannels()` | `public/js/app.js` | `channels.html` loads |
| **Stats Page Init** | `initStats()` | `public/js/app.js` | `stats.html` loads |
| **Settings Page Init** | `initSettings()` | `public/js/app.js` | `settings.html` loads |
| **Convex API Call** | `callConvex(endpoint, path, args)` | `public/js/app.js` | All backend communication |
| **Flash Message** | `flash(message, type, duration)` | `public/js/app.js` | User feedback system |

---

## Diagnostic Commands (Understanding Each Subsystem)

### Development & Deployment

```bash
# Start Convex backend dev server (watches for changes, auto-deploys)
npx convex dev

# Start local Cloudflare Pages dev server (serves public/ folder)
npm run dev:pages
# or: npx wrangler pages dev public

# Watch for file changes and auto-deploy (custom script)
npm run watch:deploy

# Type-check Convex functions (no code generation)
npm run typecheck

# Deploy backend to production
npm run deploy:convex
# or: npx convex deploy

# Deploy frontend to Cloudflare Pages
npm run deploy:pages
# or: npx wrangler pages deploy public --project-name yt-notifier

# Install dependencies
npm install
```

### Database Inspection (Convex Dashboard)

1. Open Convex dashboard: https://dashboard.convex.dev
2. Navigate to your project → Data tab
3. Tables to inspect:
   - **channels**: All subscribed YouTube channels
   - **videos**: All fetched videos (with `isNew`, `isFavorite`, `isWatchLater`, `isLong` flags)
   - **settings**: Key-value store for user preferences
   - **apiQuota**: Daily YouTube API quota usage tracking

### Debugging Frontend Issues

```bash
# Check Convex URL is configured
cat public/js/config.js

# View browser console for errors (F12 in most browsers)
# Look for:
# - "Convex URL is not configured yet" → Edit config.js
# - "Convex returned an invalid response" → Check backend deployment
# - "Could not resolve channel" → YouTube scraping pattern changed

# Check network tab for failed API calls
# All Convex calls go to: https://YOUR-DEPLOYMENT.convex.cloud/api/query|mutation|action
```

### Debugging Backend Issues

```bash
# View Convex function logs (live tail in dashboard)
# Or via CLI:
npx convex logs --watch

# Test a specific Convex function manually:
npx convex run channels:list

# Check cron job status (dashboard → Crons tab)
# Verify "auto-refresh-channels" is enabled and last ran successfully
```

### YouTube API Troubleshooting

```bash
# Set YouTube Data API v3 Key (for reliable fetching)
npx convex env set YT_DATA_API_KEY your-api-key

# For production deployment:
npx convex env set --prod YT_DATA_API_KEY your-api-key

# Check current API quota usage (Stats page in UI or dashboard)
# Quota limit: 10,000 units/day (free tier)
# Each refresh uses ~2 units per channel
```

---

## 'Where Is?' Quick Reference

| What | File Path | Notes |
|------|-----------|-------|
| **Convex deployment URL** | `public/js/config.js` | Must be set after `npx convex dev` |
| **Database schema** | `convex/schema.ts` | All table definitions + indexes |
| **YouTube API key** | Convex env var `YT_DATA_API_KEY` | Set via `npx convex env set` |
| **Channel RSS parsing** | `convex/youtube.ts` | `parseFeed()` function |
| **Channel resolution logic** | `convex/youtube.ts` | `resolveChannelInfo()` function |
| **Rules parsing (Allow/Block/Playlists)** | `convex/youtube.ts` | `parseRulesText()` function |
| **Video filtering logic** | `convex/videos.ts` | `list` query, `titleMatchesRules()` helper |
| **Shorts detection** | `convex/videos.ts` | `isShortVideo()` helper |
| **Private/Deleted video filter** | `convex/videos.ts` | `isPrivateVideo()` helper |
| **Cron schedule** | `convex/crons.ts` | 6-hour interval for auto-refresh |
| **Video card HTML** | `public/js/app.js` | `videoCard()` function |
| **Channel card HTML** | `public/js/app.js` | `channelCard()` function |
| **Navigation rendering** | `public/js/app.js` | `renderNav()` function |
| **Stats heatmap rendering** | `public/js/app.js` | `renderStats()` function |
| **CSS animations** | `public/css/styles.css` | Card enter, toast, sync pulse |
| **Tailwind config** | Inline in each HTML `<head>` | Custom dark theme colors |
| **Environment variables** | `.env.local` | Git-ignored, auto-created by `npx convex dev` |
| **Cloudflare Pages config** | `wrangler.toml` | Project name, compatibility date |

---

## Critical Invariants (Rules That Must Never Be Violated)

### Database

1. **Video IDs are globally unique** — `videoId` field in `videos` table has a unique index (`by_videoId`)
2. **Channel IDs are globally unique** — `channelId` field in `channels` table has a unique index (`by_channelId`)
3. **Published dates MUST be ISO-8601 UTC strings** — Lexicographic ordering equals chronological ordering
4. **Indexes are essential for performance** — Never bypass indexes with full table scans (use `take(N)` or index filters)
5. **Settings keys are case-sensitive** — Always use constants defined in `settings.ts`

### Backend Logic

1. **Rules parsing respects section headers starting with `:`** — Lines starting with `:` are headers, not content
2. **Playlist OR logic** — Video passes if it matches EITHER playlist filter OR allow-rules
3. **Block-rules always win** — If title matches block-rule, video goes to Blocked Items regardless of other rules
4. **Shorts cutoff applies to detection only** — Manual `isShort` override persists across refreshes
5. **`hideShorts` scoped to main feeds only** — Shorts still appear in Shorts feed, Blocked, Watch Later, Long Videos
6. **`hidePrivate` applies everywhere** — Private/Deleted videos hidden from all feeds and counts
7. **Folder Only channels hidden from main feed** — Only shown when their assigned folder is selected
8. **`feedLimit` bypassed for uncapped feeds** — Blocked Items, Watch Later, Long Videos ignore limit
9. **Canonical titles from YouTube API** — Always fetch titles by video ID to prevent mismatches

### Frontend

1. **All backend calls go through `callConvex()`** — Tracks execution counts, handles errors uniformly
2. **URL params control active state** — `?category=`, `?playlistId=`, `?folder=`, `?sortBy=` determine rendered view
3. **Navbar counts scoped to active filter** — Active feed badge shows total matching videos before page limit
4. **Folder navigation preserved** — Switching between Main/Shorts/Watch Later/Long/Blocked keeps `?folder=` param
5. **Sort is client-side only** — `sortBy` URL param applied after backend returns videos
6. **Playlist banner title sources (in order)** — URL param → `sourcePlaylistTitle` field → `playlistMeta` cache → fallback
7. **Video cards require stable IDs** — Every interactive element has a unique ID for Element_Copy browser extension
8. **Flash messages auto-dismiss** — Toasts disappear after 3 seconds unless `duration=0` (permanent)
9. **Convex URL validation on load** — If `CONVEX_URL` contains "YOUR-DEPLOYMENT", show config banner and disable all features

---

## Common Gotchas (Things That Commonly Break or Confuse)

### 1. "Could not resolve YouTube Channel ID"
**Cause**: YouTube changed page HTML structure  
**Fix**: Update regex patterns in `convex/youtube.ts` → `resolveViaScrape()`  
**Workaround**: Use YouTube Data API v3 (set API key in Settings)

### 2. "Convex URL is not configured yet"
**Cause**: `public/js/config.js` still has placeholder URL  
**Fix**: Copy deployment URL from `.env.local` or Convex dashboard into `window.CONVEX_URL`

### 3. Crons not running in development
**Cause**: Crons only execute in deployed production environment  
**Fix**: Deploy with `npx convex deploy` and verify in dashboard → Crons tab

### 4. RSS feed returns 0 videos
**Cause**: YouTube RSS endpoint (`feeds/videos.xml`) intermittently returns 404/empty  
**Fix**: Set YouTube Data API key in Settings (automatic fallback to API)  
**Status**: Known YouTube issue since late 2025

### 5. New videos not appearing after refresh
**Check**:
- Are they blocked by title rules? (Check Blocked Items feed)
- Is channel disabled? (Channels page shows disabled state)
- Is Folder Only enabled and wrong folder selected? (Check channel card badges)
- Is `hideShorts` on and videos are shorts? (Check duration/title)
- Is `hidePrivate` on and videos are private/deleted? (Check video titles)

### 6. Playlist videos not loading
**Cause**: Playlist URL not in channel rules OR no API key set  
**Fix**:
1. Open channel rules modal
2. Add playlist URL to `:Playlists:` section
3. Click "Load" button in Playlists panel
4. Ensure YouTube Data API key is set in Settings

### 7. Stats page shows 0 uploads for active channels
**Cause**: `hideShorts` is ON and channel only posts shorts  
**Fix**: Disable `hideShorts` in Settings OR check raw video count in Convex dashboard

### 8. Feed page shows fewer videos than expected
**Cause**: Feed limit applied (default 50)  
**Fix**: Change "Videos Per Feed Page" in Settings OR use dropdown in navbar (20/50/100/200/500/1000/All)

### 9. Counts in navbar don't match visible videos
**Cause**: Navbar shows total matching videos before page limit, grid shows limited subset  
**Fix**: This is intentional — select "All Limit" to see all matches

### 10. "Database I/O limit reached" error
**Cause**: Full table scans (`.collect()`) on large tables  
**Fix**: Use indexes + `take(N)` instead of `.collect()` (see `videos.ts` counts/unreadCount queries)

### 11. Duplicate videos after refresh
**Cause**: Video ID collision OR same video in multiple playlists  
**Fix**: Videos are deduplicated by `videoId` — duplicates shouldn't occur. If they do, check DB directly.

### 12. Shorts appearing in main feed despite `hideShorts` ON
**Cause**: Custom per-channel shorts cutoff is lower than video duration  
**Fix**: Adjust shorts cutoff in channel card gear menu (default 180s)

### 13. Playlist title shows "Playlist" instead of real name
**Cause**: `playlistTitle` URL param missing AND `playlistMeta` cache not populated  
**Fix**: Re-run "Check Updates" on channel to cache playlist metadata

### 14. Flash message stuck on screen
**Cause**: `dismissToast()` not triggered OR animation blocked by CSS  
**Fix**: Click X button OR refresh page. Check browser console for JS errors.

### 15. Video card hover actions (star/clock/hourglass/trash) not working
**Cause**: JavaScript error breaking event handlers  
**Fix**: Open browser console (F12), look for errors, check `app.js` function names match HTML `onclick` attributes

---

## Data Flow Examples

### Example 1: User Adds a New Channel

```
User: Pastes YouTube URL → frontend form submit
  ↓
Frontend: addChannel() → callConvex("action", "channels:add", { url })
  ↓
Backend: channels.ts → add action
  ├─ Resolves channel ID + metadata (API or scraping)
  ├─ Checks if channel already exists
  ├─ Inserts into channels table
  └─ Calls refresh.ts → refreshChannel action
      ├─ Fetches latest videos from RSS/API
      ├─ Applies title filters
      ├─ Inserts new videos into videos table (with isNew=true)
      └─ Returns { newVideos, channelName, thumbnail }
  ↓
Frontend: Receives response → flash("Channel added!") → reloads channel list
```

### Example 2: Cron Auto-Refresh (Every 6 Hours in Production)

```
Cron Scheduler: Triggers "auto-refresh-channels" job
  ↓
Backend: crons.ts → calls refresh.ts → refreshAllCron internal action
  ↓
Backend: refresh.ts → refreshAll action
  ├─ Queries all enabled channels
  ├─ Runs refreshChannel for each in parallel
  │   ├─ Fetches latest videos from RSS/API
  │   ├─ Applies rules (allow/block/playlist)
  │   ├─ Inserts only NEW videos (skips existing videoIds)
  │   └─ Updates video metadata if changed
  └─ Returns { totalNew, durationsUpdated }
  ↓
No frontend notification (server-side only)
Next page load shows new videos with isNew=true badges
```

### Example 3: User Clicks Video Card (Marks Seen)

```
User: Clicks video card link (<a> tag)
  ↓
Browser: onclick="markVideoSeen('videoId123')" executes BEFORE navigation
  ↓
Frontend: markVideoSeen() → callConvex("mutation", "videos:markSeenByVideoId", { videoId })
  ↓
Backend: videos.ts → markSeenByVideoId mutation
  ├─ Finds video by videoId
  ├─ Checks if isNew=true
  └─ Updates isNew=false
  ↓
Browser: Opens YouTube video in new tab
  ↓
Frontend: Next page load shows updated unseen count (one less)
```

### Example 4: User Loads Playlist Videos

```
User: Opens Playlists panel → clicks channel → clicks Load button
  ↓
Frontend: addPlaylistToChannelRules() + loadPlaylistVideos()
  ├─ Step 1: Adds playlist URL to channel rulesText (mutation)
  └─ Step 2: Triggers refresh.ts → loadPlaylistVideos action
      ├─ Fetches all videos from playlist (YouTube Data API)
      ├─ Inserts with sourcePlaylistId + sourcePlaylistTitle
      ├─ Caches playlist metadata in channel.playlistMeta
      └─ Returns { newVideos }
  ↓
Frontend: Shows success toast → closes modal OR auto-opens Load modal for next playlist
```

---

## API Reference (Convex Functions)

### Queries (Read-Only, Reactive)

| Function | Args | Returns | Purpose |
|----------|------|---------|---------|
| `channels:list` | `{}` | `Channel[]` | All channels with metadata |
| `channels:categories` | `{}` | `string[]` | Unique folder names |
| `videos:list` | `{ category, subCategory?, folder?, channelId?, playlistId? }` | `Video[]` | Filtered video feed |
| `videos:counts` | `{ folder?, channelId?, playlistId?, category?, subCategory? }` | `{ main, shorts, watchLater, longVideos, blocked, feedTotal }` | Count badges for nav |
| `videos:unreadCount` | `{ folder?, channelId? }` | `number` | Unseen video count for main feed |
| `videos:listPlaylists` | `{ channelId? }` | `Playlist[]` | Playlists with video counts per channel |
| `stats:heatmap` | `{ period: "week" \| "month" }` | `HeatmapData` | Upload activity heatmap |
| `settings:config` | `{}` | `ConfigObject` | All user settings |

### Mutations (Write, Immediate)

| Function | Args | Returns | Purpose |
|----------|------|---------|---------|
| `channels:remove` | `{ channelId }` | `void` | Delete channel + all its videos |
| `channels:toggleDisabled` | `{ channelId }` | `void` | Enable/disable channel |
| `channels:updateCategory` | `{ channelId, category? }` | `void` | Set channel folder |
| `channels:toggleFolderOnly` | `{ channelId }` | `{ folderOnly }` | Toggle folder-only mode |
| `channels:updateShortsThreshold` | `{ channelId, seconds }` | `{ seconds }` | Set per-channel shorts cutoff |
| `channels:updateRules` | `{ channelId, rulesText }` | `void` | Save allow/block/playlist rules |
| `channels:savePlaylistMeta` | `{ channelId, playlists }` | `void` | Cache playlist titles |
| `channels:removePlaylistRule` | `{ channelId, playlistId }` | `void` | Remove playlist from rules |
| `videos:toggleRead` | `{ id }` | `void` | Toggle isNew flag |
| `videos:markSeenByVideoId` | `{ videoId }` | `void` | Mark specific video seen |
| `videos:markAllSeen` | `{ folder? }` | `{ marked }` | Mark all unseen → seen |
| `videos:toggleFavorite` | `{ id }` | `void` | Toggle isFavorite flag |
| `videos:toggleWatchLater` | `{ id }` | `void` | Toggle isWatchLater flag |
| `videos:toggleLong` | `{ id }` | `void` | Toggle isLong flag |
| `videos:toggleShort` | `{ id }` | `void` | Toggle isShort override |
| `videos:remove` | `{ id }` | `void` | Permanently delete video |
| `settings:updateConfig` | `{ showSeen, hideShorts?, hidePrivate?, unseenFirst?, defaultFeedFilter?, defaultShortsFilter?, feedLimit?, youtubeDataApiKey?, clearYoutubeDataApiKey? }` | `void` | Save all settings |
| `settings:updateFeedLimit` | `{ feedLimit }` | `void` | Quick feed limit update |

### Actions (Async, External I/O)

| Function | Args | Returns | Purpose |
|----------|------|---------|---------|
| `channels:add` | `{ url }` | `RefreshChannelResult` | Add channel + fetch initial videos |
| `refresh:refreshChannel` | `{ channelId }` | `RefreshChannelResult` | Refresh single channel |
| `refresh:refreshAll` | `{}` | `{ totalNew, durationsUpdated, channels }` | Refresh all enabled channels |
| `refresh:fetchMoreChannelVideos` | `{ channelId }` | `FetchMoreResult` | Load older videos (paginated API) |
| `refresh:backfillDurations` | `{ limit? }` | `{ updated, checked, reason? }` | Backfill missing video durations |
| `refresh:loadPlaylistVideos` | `{ channelId, playlistId, maxItems? }` | `{ newVideos, channelName }` | Load all videos from playlist |
| `youtube:listChannelPlaylists` | `{ channelId }` | `Playlist[]` | Fetch all playlists from channel (YouTube API) |

---

## Configuration Files

### `.env.local` (Auto-Generated, Git-Ignored)

```bash
CONVEX_URL=https://your-deployment.convex.cloud
```

### `wrangler.toml` (Cloudflare Pages)

```toml
name = "yt-notifier"
compatibility_date = "2025-01-01"
pages_build_output_dir = "public"
```

### `convex.json` (Convex Project)

```json
{
  "$schema": "node_modules/convex/schemas/convex.schema.json",
  "aiFiles": {
    "enabled": false
  }
}
```

### `public/js/config.js` (Deployment URL)

```javascript
window.CONVEX_URL = "https://your-deployment.convex.cloud";
```

---

## Known Limitations

1. **YouTube RSS feed unreliable** — Intermittent 404s since late 2025; use YouTube Data API v3 as primary
2. **Convex free tier limits**:
   - 1GB database storage
   - 1M function calls/month
   - 10k YouTube API quota units/day
3. **No real-time updates** — Frontend polls on page load; no WebSocket/reactive subscriptions
4. **No user authentication** — Single-user deployment; no multi-tenant support
5. **No video recommendations** — No ML-based suggestions; purely chronological + rule-based filtering
6. **No offline mode** — Requires internet connection for all operations
7. **No mobile app** — Web-only (responsive design, but not native)
8. **No export/import** — Channels/videos cannot be bulk exported or imported
9. **No comments/analytics** — No YouTube comment reading or video analytics integration
10. **No notifications** — No push notifications or email alerts for new videos

---

## Performance Characteristics

| Operation | Latency | Bottleneck | Optimization |
|-----------|---------|------------|--------------|
| **Page Load (Feed)** | ~200-500ms | Convex query + network | Indexed queries, `take(N)` limits |
| **Refresh Single Channel** | ~1-3s | YouTube API/RSS fetch | Parallel playlist fetches |
| **Refresh All Channels** | ~5-30s | YouTube rate limits | Parallel actions, cached metadata |
| **Add Channel** | ~2-5s | YouTube scraping + initial fetch | API-first resolution |
| **Load Playlist (500 videos)** | ~10-20s | YouTube API pagination | Batched requests (50/page) |
| **Stats Heatmap** | ~300-800ms | Database scan (1000 videos) | Indexed `by_published`, 30-day window |
| **Delete Video** | ~100-200ms | Convex mutation | Single-document operation |
| **Mark All Seen** | ~2-10s | Batch mutations | Indexed `by_isNew`, parallel patches |

---

## Security Considerations

1. **API keys stored in Convex env vars** — Not exposed to frontend
2. **No authentication layer** — Single-user deployment; anyone with URL has full access
3. **No input sanitization on display** — HTML entities escaped via `esc()` function
4. **YouTube URLs trusted** — No validation of URL safety before fetch
5. **Cloudflare Pages serves static files** — No server-side code execution
6. **Convex enforces HTTPS** — All API calls over encrypted connection
7. **No rate limiting** — Convex handles backend rate limits; frontend can spam refresh
8. **No CSRF protection** — Not needed for single-user static site
9. **No SQL injection risk** — Convex is NoSQL document store
10. **API key visible in dashboard** — Convex admin users can see all env vars

---

## Testing Strategy

**Current State**: No automated tests

**Manual Testing Checklist**:
- [ ] Add channel via URL (paste)
- [ ] Add channel via handle (@username)
- [ ] Refresh single channel
- [ ] Refresh all channels
- [ ] Mark video seen/unseen
- [ ] Save/unsave to favorites
- [ ] Add to Watch Later
- [ ] Mark as Long Video
- [ ] Delete video (with confirmation)
- [ ] Enable/disable channel
- [ ] Set channel folder
- [ ] Toggle Folder Only mode
- [ ] Update channel rules (allow/block/playlist)
- [ ] Load playlist videos
- [ ] Remove playlist rule
- [ ] Filter by category (all/unseen/seen/favorites/shorts/watchlater/long/blocked)
- [ ] Filter by folder
- [ ] Filter by playlist
- [ ] Sort by date (newest/oldest)
- [ ] Sort by title (A-Z/Z-A)
- [ ] Change feed limit (20/50/100/200/500/1000/All)
- [ ] Mark all seen
- [ ] Change settings (toggle each + save)
- [ ] View stats heatmap (week/month)
- [ ] Backfill durations (Check Updates)

---

## Future Enhancement Ideas

1. **Multi-user support** — User authentication + per-user channel lists
2. **Real-time updates** — WebSocket subscription for new video notifications
3. **Mobile app** — React Native or Flutter wrapper
4. **Export/Import** — OPML/JSON backup/restore
5. **Video search** — Full-text search across titles/descriptions
6. **Recommendation engine** — ML-based "You might like" suggestions
7. **Playlist creation** — Custom user-created playlists
8. **Watch history tracking** — Track watched duration, completion %
9. **Notifications** — Push/email alerts for new videos from favorited channels
10. **Comments integration** — Show YouTube comments in feed
11. **Analytics** — Channel growth charts, view trends
12. **Dark/Light theme toggle** — User-selectable theme
13. **Keyboard shortcuts** — Vim-style navigation
14. **Bulk operations** — Multi-select videos for batch actions
15. **Tag system** — Custom tags beyond folders

---

## Support & Resources

- **Convex Docs**: https://docs.convex.dev
- **Cloudflare Pages Docs**: https://developers.cloudflare.com/pages
- **YouTube Data API Docs**: https://developers.google.com/youtube/v3
- **Tailwind CSS Docs**: https://tailwindcss.com/docs
- **Font Awesome Icons**: https://fontawesome.com/icons

---

## Version History

| Version | Date | Description |
|---------|------|-------------|
| **2.0.0** | 2026-08-18 | Complete rewrite on Convex + Cloudflare Pages |
| **1.0.0** | Pre-2026 | Original Flask + SQLite implementation (see `legacy_flask/`) |

---

**Last Updated**: 2027-01-01  
**Maintained By**: Project owner (single-user deployment)

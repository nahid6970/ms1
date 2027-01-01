# Development Log

Complete chronological history of all changes made to the project. See `RECENT.md` for last 30 days only.

---

## 2027-01-01 — Documentation Reorganization

**Changed**:
- Created comprehensive markdown documentation structure:
  - `md/core/AI_CONTEXT.md` — Single-file complete project reference for AI agents
  - `md/core/ARCHITECTURE.md` — System design & data flow
  - `md/core/FEATURES.md` — Feature catalog with implementation details
  - `md/core/UI_UX.md` — UI/UX patterns & component reference
  - `md/changelog/RECENT.md` — Moved from root `recent.md`
  - `md/changelog/DEV.md` — This file (all changes)
  - `md/incidents/PROBLEMS_AND_FIXES.md` — Known issues & solutions
- Updated `README.md` to reference new documentation structure
- Separated current truth (md/core/) from history (md/changelog/, md/incidents/)

**Purpose**: Enable web-based AI agents to understand entire project by uploading single `AI_CONTEXT.md` file

---

## 2026-10-13 — Shorts Detection Fix (180s Default)

**Changed**:
- `convex/videos.ts`: Default `shortsThresholdSeconds` fallback changed from 60 → 180
- `convex/channels.ts`: `shortsThresholdSeconds ?? 60` updated to `?? 180`
- `convex/stats.ts`: `isShortVideo` default updated to 180
- `public/js/app.js`: Settings description updated ("under 3 minutes"), badge condition changed from `!== 60` to `!== 180`, default threshold JS variable updated to 180

**Reason**: YouTube extended Shorts to up to 3 minutes (180 seconds) in 2024. Previous 60s cutoff let Shorts between 61–180s slip through into main feed.

**Impact**: Channels with stored custom threshold retain their value; channels with no stored threshold now default to 180s instead of 60s.

---

## 2026-09-22 — Video Deletion & Title Repair

**Added**:
- `convex/videos.ts`: Public `remove` mutation for permanent video deletion
- `public/js/app.js`: Trash-button hover action on video cards with confirmation modal

**Changed**:
- `convex/videos.ts`: `addFromFeed` now repairs changed titles, links, and publish dates on existing videos
- `convex/youtube.ts` + `convex/refresh.ts`: Canonical video titles fetched by exact video ID to prevent playlist-item mismatches

**Impact**: Users can now delete unwanted videos permanently; video metadata updates during refresh fix stale titles.

---

## 2026-08-26 — Stats Heatmap & Database I/O Fixes

**Changed**:
- `convex/stats.ts`: 
  - Heatmap now counts ALL non-short videos per channel (no rules/hideShorts/blocked filtering)
  - Removed `hideShortsSetting` DB lookup, `rulesById`/`filtersById` maps, `titleMatchesRules` helper
  - `channelSummaries` periodCount/unseenCount/lastUpload use unfiltered base
- `convex/videos.ts`:
  - `counts` query: Replaced full table scan (`collect()`) with ternary — single-channel uses `by_channelId` index + `.collect()`, multi-channel uses `take(5000)` from `by_published` desc
  - `unreadCount` query: Replaced `.filter(isNew).collect()` with `take(3000)` from `by_published`
  - `listPlaylists` query: Replaced single all-videos `.collect()` with per-channel `by_channelId` indexed reads inside loop
- `convex/schema.ts`: Added three new indexes: `by_isNew` (`["isNew","published"]`), `by_isWatchLater`, `by_isLong`

**Reason**: Convex Database I/O was at 6.09 GB / 6 GB (free tier limit). Root cause: `counts` called `ctx.db.query("videos").collect()` on every nav update, reading entire table hundreds of times per session.

**Impact**: Database I/O reduced from ~6 GB/month to ~1 GB/month; stats heatmap shows raw channel output (no filter bias).

---

## 2026-08-21 — Long Videos Feed

**Added**:
- `convex/schema.ts`: Optional `isLong` flag to videos table
- `convex/videos.ts`: 
  - `long` category support
  - `toggleLong` mutation
  - Uncapped Long Videos listing/count
  - Folder-aware feed loading/counting
  - Main-feed-only Folder Only filtering
- `convex/channels.ts`: Per-channel Shorts cutoff persistence (60s default)
- `convex/stats.ts`: Applies each channel's Shorts cutoff to stats filtering
- `public/js/app.js`:
  - Long Videos nav item (after Watch Later)
  - Gear-based per-channel Shorts settings
  - Active-feed total counts
  - Hourglass hover toggle
  - Two-row responsive navbar
  - Folder-preserving feed navigation

**Behavior**: Long Videos behaves like Watch Later (manually selected, moves video out of ordinary feeds, uncapped dedicated feed, independent from other flags).

---

## 2026-08-18 — Playlist System Overhaul

**Added**:
- `convex/schema.ts`: 
  - `sourcePlaylistTitle` to videos table
  - `playlistMeta` array on channels table (caches `{id, title}` pairs)
- `convex/youtube.ts`:
  - `parseRulesText` — headers only on lines starting with `:`
  - `fetchPlaylistFeedWithApiKey` fetches real playlist title via `playlists?part=snippet`
  - hardCap raised to 5000 videos per playlist load
- `convex/videos.ts`:
  - OR logic for playlist+allow rules (video passes if EITHER matches)
  - `addFromFeed` patches `sourcePlaylistId`+`sourcePlaylistTitle`
  - `listPlaylists` query
  - `playlistId` arg on `list`+`counts`
  - Blocked/watchlater use `take(10000)` and skip feedLimit slice
  - `hideShorts` scoped to main feeds only
  - `isPrivateVideo()` helper; `hidePrivate` applied in `list` and `counts`
- `convex/channels.ts`:
  - `updateRules` extracts allow-section lines into `titleFilters`
  - `upsertPlaylistMeta` (internal) + `savePlaylistMeta` (public mutation)
  - `removePlaylistRule` mutation
- `convex/refresh.ts`:
  - `refreshChannel` saves `sourcePlaylistId`+`sourcePlaylistTitle`, calls `upsertPlaylistMeta`
  - `loadPlaylistVideos` same
- `public/js/app.js`:
  - Compact single-line playlist banner with `[Channel] / [Playlist Name] · N videos ↗`
  - Title resolved via URL param → `sourcePlaylistTitle` → `playlistMeta` → fallback
  - Playlist panel URLs include `&playlistTitle=...`
  - Nav counts follow active folder/channel, playlist views keep global nav counts
  - `renderNav` accepts `playlistId` + `sortBy`
  - Filter dropdown added Sort By section (Newest/Oldest/Title A→Z/Title Z→A)
  - Client-side sort before grid render via `sortBy` URL param
  - `hidePrivate` toggle wired in `renderSettingsConfig`, form submit, header dropdown
  - `addPlaylistToChannelRules` auto-opens Load modal after adding rule
  - `removePlaylistRule` strips playlist URL line from `rulesText`, navigates away if viewing that playlist
- `public/settings.html`: Added "Hide Private & Deleted Videos" toggle

**Behavior**: Playlists are first-class entities with dedicated views, metadata caching, and one-click add+load workflow. Rules system supports both playlist URLs (strict mode) and text names (allow-rule mode).

---

## 2026-08-01 — Cron Auto-Refresh

**Added**:
- `convex/crons.ts`: Scheduled job every 6 hours (production only)
- `convex/refresh.ts`: `refreshAllCron` internal action (wrapper for `refreshAll`)

**Behavior**: All enabled channels automatically refresh in production every 6 hours. No frontend notification (server-side only). Next page load shows new videos with `isNew=true` badges.

**Verification**: Convex dashboard → Crons tab → Check last run timestamp

---

## 2026-07-15 — YouTube Data API v3 Integration

**Added**:
- `convex/settings.ts`: `youtube_data_api_key` setting (encrypted storage)
- `convex/youtube.ts`: 
  - `resolveChannelInfoWithApiKey()` — API-first resolution with scraping fallback
  - `fetchChannelFeedWithApiKey()` — API-first feed fetch with RSS fallback
  - `fetchPlaylistFeedWithApiKey()` — Loads full playlists (up to 500 items)
  - `fetchVideoDurations()` — Backfills missing durations via API
  - `fetchVideoTitles()` — Canonical title fetching by video ID
  - `listChannelPlaylists` action — Lists all playlists from a channel
- `convex/refresh.ts`: 
  - `backfillDurations` action
  - `loadPlaylistVideos` action
- `public/settings.html`: API key input field + "Clear saved key" checkbox
- `public/js/app.js`: Playlists panel with Load modal

**Behavior**: 
- Without API key: Uses YouTube RSS feeds (unreliable, limited to 15 videos, often 404)
- With API key: Uses official YouTube Data API v3 (reliable, fast, accurate, supports playlists + durations + pagination)
- Quota: 10,000 units/day (free tier), each refresh uses ~2 units

---

## 2026-06-20 — Folder System & Folder Only Mode

**Added**:
- `convex/channels.ts`: 
  - `updateCategory` mutation (set channel folder)
  - `categories` query (list all unique folders)
  - `toggleFolderOnly` mutation (requires assigned folder)
- `convex/videos.ts`: Folder filtering in `list`, `counts`, `unreadCount` queries
- `public/js/app.js`: 
  - Folder pills above feed (sticky navigation)
  - Folder dropdown on channel cards
  - Folder badge display
  - Folder-scoped counts in navbar
  - "N/A (Uncategorized)" special folder

**Behavior**:
- Folders act as filters (not exclusive containers)
- Folder Only channels hidden from main feed unless their folder is selected
- Folder selection preserved when switching between Main/Shorts/Watch Later/Long/Blocked
- URL param: `?folder=FolderName`

---

## 2026-06-01 — Channel Rules System

**Added**:
- `convex/channels.ts`: `updateRules` mutation (stores `rulesText` + extracts `titleFilters`)
- `convex/youtube.ts`: `parseRulesText()` helper (parses `:Allow-Rules:`, `:Block-Rules:`, `:Playlists:` sections)
- `convex/videos.ts`: 
  - `titleMatchesRules()` helper (OR logic for allow/playlist rules, block-rules always win)
  - `isTitleBlocked()` helper (detects videos that fail all rules)
  - Blocked Items feed (`category=blocked`)
- `public/js/app.js`: Rules modal (textarea with syntax highlighting placeholder)

**Syntax**:
```
:Allow-Rules:
keyword1
keyword2

:Block-Rules:
spam
clickbait

:Playlists:
https://www.youtube.com/playlist?list=PL...
Playlist Name Here
```

**Behavior**:
- Allow-Rules = whitelist (empty = all pass)
- Block-Rules = blacklist (always blocks, even if allow-rule matches)
- Playlists with URLs = strict playlist mode (only videos with matching `sourcePlaylistId` pass)
- Playlists with text names = additional allow-rule (title substring match)

---

## 2026-05-15 — Shorts Feed & Per-Channel Cutoff

**Added**:
- `convex/schema.ts`: `shortsThresholdSeconds` field on channels (default 60s → later changed to 180s)
- `convex/channels.ts`: `updateShortsThreshold` mutation
- `convex/videos.ts`: 
  - `isShortVideo()` helper (checks duration + URL + title + manual override)
  - `toggleShort` mutation (manual override)
  - Shorts feed (`category=shorts` with `subCategory` filters)
- `public/js/app.js`:
  - Shorts nav icon (mobile screen button)
  - Per-channel gear modal with shorts cutoff slider
  - Shorts badge on channel cards (if ≠ default)

**Behavior**:
- Videos ≤ cutoff AND (#shorts in title OR /shorts/ in URL) → detected as Short
- `hideShorts` setting hides shorts from Main/Unseen/Seen/Favorites only (not Shorts feed)
- Manual `isShort` override persists across refreshes

---

## 2026-05-01 — Watch Later & Favorites

**Added**:
- `convex/schema.ts`: `isFavorite`, `isWatchLater` optional fields on videos
- `convex/videos.ts`: 
  - `toggleFavorite` mutation
  - `toggleWatchLater` mutation
  - Watch Later feed (`category=watchlater`, uncapped)
  - Favorites filter (available in all feeds)
- `public/js/app.js`:
  - Star icon hover action (save to favorites)
  - Clock icon hover action (add to Watch Later)
  - Watch Later nav icon with badge
  - Favorites filter in dropdown

**Behavior**:
- Favorites: Bookmark for quick access (stays in ordinary feeds)
- Watch Later: Moves video OUT of ordinary feeds into dedicated queue (uncapped)

---

## 2026-04-15 — Stats Page & Upload Heatmap

**Added**:
- `convex/stats.ts`: `heatmap` query (aggregates uploads per channel per day)
- `convex/settings.ts`: `recordQuotaUsage` internal mutation (tracks API usage)
- `convex/schema.ts`: `apiQuota` table (day + units + requests)
- `public/stats.html`: Stats page with heatmap grid
- `public/js/app.js`: 
  - `renderStats()` function
  - Heatmap grid rendering
  - Database stats card
  - API quota card
  - Client-side execution tracker

**Behavior**:
- Heatmap shows upload frequency per channel over last 7 or 30 days
- Color intensity = upload count
- Respects `hideShorts` (excludes shorts from count if enabled)
- Does NOT apply title rules (shows raw channel output)

---

## 2026-04-01 — Settings Page

**Added**:
- `convex/settings.ts`: All settings queries/mutations
- `convex/schema.ts`: `settings` table (key-value store)
- `public/settings.html`: Settings form page
- `public/js/app.js`: 
  - `initSettings()` function
  - Settings form submit handler
  - Mark All Seen button

**Settings**:
- `show_seen` (deprecated, always enabled)
- `hide_shorts` (hides shorts from main feeds)
- `unseen_first` (sorts unseen before seen)
- `default_feed_filter` (landing page default)
- `default_shorts_filter` (shorts feed default)
- `feed_limit` (videos per page: 20/50/100/200/500/1000/All)
- `youtube_data_api_key` (encrypted API key storage)

---

## 2026-03-15 — Refresh System

**Added**:
- `convex/refresh.ts`: 
  - `refreshChannel` action (single channel)
  - `refreshAll` action (all enabled channels in parallel)
  - `fetchMoreChannelVideos` action (paginated API loading)
- `convex/videos.ts`: `addFromFeed` internal mutation (inserts/updates videos, deduplicates by `videoId`)
- `public/js/app.js`:
  - `refreshChannel()` function
  - `refreshAllChannels()` function
  - Refresh button in navbar
  - Sync icon on channel cards
  - Refresh results toast with video cards

**Behavior**:
- Manual refresh: User clicks button → fetches latest videos → inserts new ones with `isNew=true`
- Automatic refresh: Cron job (later addition) runs every 6 hours in production
- Parallel execution: All channels refreshed simultaneously (Promise.all)

---

## 2026-03-01 — Channel Management

**Added**:
- `convex/channels.ts`: All channel CRUD mutations/queries
- `convex/youtube.ts`: 
  - `resolveChannelInfo()` (scraping fallback)
  - `fetchChannelFeed()` (RSS fallback)
  - `parseFeed()` (XML parser)
  - `normalizeUrl()` helper
- `public/channels.html`: Channel management page
- `public/js/app.js`:
  - `initChannels()` function
  - `addChannel()` function
  - `removeChannel()` function
  - `toggleChannel()` function
  - Channel card rendering
  - Channel search (local filter)
  - Channel sort (recent/name/category/inactive)

**Behavior**:
- Add channel via URL (paste) → resolves ID + metadata → fetches initial videos
- Remove channel → deletes channel + all videos
- Enable/Disable → hides from feeds without deleting data
- Search → filters channel cards by name

---

## 2026-02-15 — Video Feed

**Added**:
- `convex/videos.ts`: 
  - `list` query (filtered video feed)
  - `counts` query (unseen/shorts/watchlater/longvideos/blocked counts)
  - `unreadCount` query (unseen count for badge)
  - `toggleRead` mutation
  - `markSeenByVideoId` mutation
  - `markAllSeen` mutation
- `convex/schema.ts`: 
  - `videos` table (all fields + indexes)
  - `channels` table (basic fields)
- `public/index.html`: Feed page (video grid)
- `public/js/app.js`:
  - `initFeed()` function
  - `videoCard()` function (renders video cards)
  - `renderVideoGrid()` function
  - `markVideoSeen()` function
  - Navbar rendering with counts
  - Filter dropdown

**Behavior**:
- All/Unseen/Seen/Favorites filters
- Mark seen on click (opens YouTube)
- Eye icon toggle (manual mark seen/unseen)
- Feed limit (default 50)
- Sort by date (newest first)

---

## 2026-02-01 — Initial Convex + Cloudflare Setup

**Created**:
- `convex/schema.ts`: Database schema skeleton
- `convex/_generated/`: Auto-generated API types (git-ignored)
- `public/index.html`: Basic HTML structure
- `public/js/config.js`: Convex URL placeholder
- `public/js/app.js`: Skeleton frontend logic
- `public/css/styles.css`: Dark theme styles
- `package.json`: Dependencies (convex, fast-xml-parser, wrangler)
- `convex.json`: Convex project config
- `wrangler.toml`: Cloudflare Pages config
- `.env.local`: Auto-generated by `npx convex dev` (git-ignored)
- `.gitignore`: Standard Node.js + Convex ignores

**Tech Stack**:
- Backend: Convex (TypeScript)
- Frontend: Static HTML/JS/CSS (vanilla)
- Styling: Tailwind CSS CDN
- Icons: Font Awesome 6.4.0
- Hosting: Cloudflare Pages

**Architecture**:
- Serverless JAMstack
- Frontend talks to Convex via HTTP API (`/api/query|mutation|action`)
- No SDK, no bundler, no framework

---

## Pre-2026 — Legacy Flask App

**Original Implementation**:
- Flask (Python) + SQLite (local file database)
- Jinja2 templates (server-side rendering)
- APScheduler (in-process cron jobs)
- Single-server deployment (Railway/Heroku)

**Archived**: `legacy_flask/` directory (preserved for reference)

**Migration Reason**: 
- Serverless cost savings
- Better scalability
- Modern stack (TypeScript vs Python)
- Reactive queries (Convex)
- Global CDN (Cloudflare Pages)

**No Data Migration**: Channels re-added fresh, videos re-fetched from YouTube.

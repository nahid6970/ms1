# Features

Complete feature catalog with implementation details, user-facing behavior, and technical notes.

---

## Channel Management

### Add Channel
- **Files**: `convex/channels.ts` (`add` action), `public/js/app.js` (`addChannel()`)
- **UI**: Channels page → Paste YouTube URL → "Add Channel" button
- **Accepts**:
  - Channel URL: `https://www.youtube.com/@username`
  - Channel ID URL: `https://www.youtube.com/channel/UC...`
  - Legacy user URL: `https://www.youtube.com/user/username`
  - Handle only: `@username` (auto-prefixes with `https://`)
- **Flow**:
  1. Resolves channel ID + metadata (YouTube Data API v3 OR HTML scraping)
  2. Checks for duplicates (by `channelId`)
  3. Inserts into `channels` table
  4. Immediately fetches latest videos (calls `refreshChannel`)
  5. Shows toast: "Channel added! N new videos" with video cards
- **Error Handling**:
  - Invalid URL → "Could not resolve YouTube Channel ID. Please check the URL."
  - Duplicate → "Channel already exists in your list."
  - Network failure → "Failed to fetch channel metadata."

### Remove Channel
- **Files**: `convex/channels.ts` (`remove` mutation), `public/js/app.js` (`removeChannel()`)
- **UI**: Channels page → Channel card → Trash icon → Confirm modal
- **Behavior**:
  - Deletes channel row from `channels` table
  - Cascades delete to ALL videos from that channel (queries `by_channelId` index)
  - Confirmation required: "Delete '{channelName}'? This will permanently remove all N videos from this channel."
- **Irreversible**: Videos cannot be recovered unless channel is re-added and refreshed

### Enable/Disable Channel
- **Files**: `convex/channels.ts` (`toggleDisabled` mutation), `public/js/app.js` (`toggleChannel()`)
- **UI**: Channels page → Channel card → Power icon toggle
- **Behavior**:
  - Disabled channels:
    - Hidden from all feeds (main/shorts/watchlater/long/blocked)
    - Excluded from refresh operations
    - Greyed out in channel list with "Disabled" badge
  - Enabled channels:
    - Appear in feeds (subject to Folder Only setting)
    - Included in auto-refresh cron
- **Use Case**: Temporarily hide a channel without losing its video history

### Channel Categories (Folders)
- **Files**: `convex/channels.ts` (`updateCategory` mutation, `categories` query), `public/js/app.js` (folder pills, dropdowns)
- **UI**: 
  - Channels page → Channel card → Folder dropdown (create or select)
  - Feed page → Folder pill buttons above feed
- **Behavior**:
  - Freeform text input (no predefined list)
  - Case-insensitive matching
  - Empty category = "N/A (Uncategorized)"
  - Folders act as filters, not exclusive containers (channels without folders still show in "All")
- **Special Folder: "N/A (Uncategorized)"**:
  - Selecting this folder shows ONLY channels with empty/null `category` field
  - Cannot be deleted (system-reserved)
- **Folder Navigation**:
  - Clicking folder pill filters all feeds (main/shorts/watchlater/long/blocked) to that folder
  - Folder preserved when switching between feed types
  - URL param: `?folder=FolderName`

### Folder Only Mode
- **Files**: `convex/channels.ts` (`toggleFolderOnly` mutation), `public/js/app.js` (channel card toggle)
- **UI**: Channels page → Channel card → Folder icon toggle (requires assigned folder)
- **Behavior**:
  - **Enabled**: Channel hidden from ordinary main feed + unread counts UNLESS its folder is selected
  - **Still visible in**: Shorts feed, Watch Later, Long Videos, Blocked Items (folder-agnostic)
  - **Badge**: Folder icon badge appears on channel card when enabled
- **Use Case**: High-volume channels you only want to check occasionally (select their folder to view)
- **Constraint**: Cannot enable without assigning a folder first (throws error)

### Channel Rules (Title Filtering)
- **Files**: `convex/channels.ts` (`updateRules` mutation), `convex/youtube.ts` (`parseRulesText()`), `public/js/app.js` (rules textarea modal)
- **UI**: Channels page → Channel card → Sliders icon → Rules modal (textarea)
- **Syntax**:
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
- **Section Headers**: Must start with `:` (e.g. `:Allow-Rules:`, `:Playlists:`)
- **Logic**:
  - **Allow-Rules**: Whitelist. If ANY allow-rule matches title (case-insensitive substring), video passes. Empty = all pass.
  - **Block-Rules**: Blacklist. If ANY block-rule matches title, video goes to Blocked Items feed (always wins).
  - **Playlists**: Two sub-modes:
    - **URL** (`https://youtube.com/playlist?list=PL...`): Strict playlist mode. Only videos with matching `sourcePlaylistId` appear in main feed.
    - **Text name**: Acts as additional allow-rule (title substring match). Amber-highlighted in feed.
  - **OR Logic**: Playlist URL rules and Allow-Rules are OR conditions. Video passes if EITHER matches.
- **Playlist Loading**:
  - Playlists panel shows all playlists from rules with video counts
  - "Load" button fetches videos from YouTube and stamps them with `sourcePlaylistId`
  - Videos already in DB are matched by `videoId` and get `sourcePlaylistId` retroactively stamped
- **Remove Playlist Rule**:
  - Playlists panel → Playlist row → Hover `×` button → Removes playlist line from `rulesText`
  - Videos remain in DB (not deleted), but will be hidden from main feed if they fail allow-rules

### Per-Channel Shorts Cutoff
- **Files**: `convex/channels.ts` (`updateShortsThreshold` mutation), `convex/videos.ts` (`isShortVideo()`), `public/js/app.js` (gear modal)
- **UI**: Channels page → Channel card → Gear icon → "Shorts cutoff" slider (1-3600 seconds)
- **Default**: 180 seconds (3 minutes, YouTube's official Shorts limit as of 2024)
- **Behavior**:
  - Videos ≤ cutoff AND (#shorts in title OR /shorts/ in URL) → detected as Short
  - Applies to automatic detection only (manual `isShort` toggle overrides)
  - Badge appears on channel card when threshold ≠ 180 (shows stopwatch icon + "≤ Xs")
- **Use Case**: Some creators label 4-minute videos as "#shorts" — adjust cutoff to treat them as shorts
- **Constraint**: Must be 1-3600 seconds (1 second to 1 hour)

---

## Video Feeds

### Main Feed (All/Unseen/Seen/Favorites)
- **Files**: `convex/videos.ts` (`list` query), `public/index.html`, `public/js/app.js` (`initFeed()`)
- **URL**: `index.html?category=all` (default), `?category=unseen`, `?category=seen`, `?category=favorites`
- **Behavior**:
  - **All**: Every video that passes rules (allow/block/playlist filters)
  - **Unseen**: Only videos with `isNew=true` flag
  - **Seen**: Only videos with `isNew=false` flag
  - **Favorites**: Only videos with `isFavorite=true` flag
  - Excludes videos with `isWatchLater=true` or `isLong=true` (dedicated feeds)
  - Applies `hideShorts` setting (if enabled, hides shorts from these feeds only)
  - Applies `hidePrivate` setting (if enabled, hides "Private video" / "Deleted video" titles)
  - Respects `feedLimit` setting (default 50, selectable 20/50/100/200/500/1000/All)
  - Sorted by `published` date DESC (newest first) by default
- **Navbar Badge**: Shows total unseen count BEFORE feed limit (always accurate)
- **Header Count**: Shows total videos in current filter BEFORE limit (so you know how many exist beyond page 1)

### Shorts Feed
- **Files**: `convex/videos.ts` (`list` query with `category=shorts`), `public/js/app.js`
- **URL**: `index.html?category=shorts&subCategory=all` (default)
- **Sub-Filters**: `?subCategory=unseen|seen|favorites|watchlater|blocked`
- **Behavior**:
  - Shows ONLY videos detected as shorts (duration ≤ channel's `shortsThresholdSeconds` OR `#shorts` in title OR `/shorts/` in URL)
  - Ignores `hideShorts` setting (shorts feed always shows shorts regardless)
  - Respects `hidePrivate` setting
  - Respects `feedLimit` setting
  - Navbar badge shows unseen shorts count
- **Use Case**: Dedicated TikTok-style feed for short-form content

### Watch Later Feed
- **Files**: `convex/videos.ts` (`list` query with `category=watchlater`), `public/js/app.js`
- **URL**: `index.html?category=watchlater`
- **Behavior**:
  - Shows ONLY videos with `isWatchLater=true` flag
  - **Uncapped**: Ignores `feedLimit` setting (always shows all Watch Later videos)
  - Respects `hidePrivate` setting
  - Videos can be in BOTH Watch Later AND Long Videos (independent flags)
  - Navbar badge shows total Watch Later count
- **Use Case**: Personal queue of videos to watch soon

### Long Videos Feed
- **Files**: `convex/videos.ts` (`list` query with `category=long`), `public/js/app.js`
- **URL**: `index.html?category=long`
- **Behavior**:
  - Shows ONLY videos with `isLong=true` flag
  - **Uncapped**: Ignores `feedLimit` setting (always shows all Long Videos)
  - Respects `hidePrivate` setting
  - Videos can be in BOTH Long Videos AND Watch Later (independent flags)
  - Navbar badge shows total Long Videos count
- **Use Case**: Long-form content saved for later (podcasts, lectures, documentaries)

### Blocked Items Feed
- **Files**: `convex/videos.ts` (`list` query with `category=blocked`), `public/js/app.js`
- **URL**: `index.html?category=blocked`
- **Behavior**:
  - Shows videos that FAILED both playlist filter AND allow-rules
  - **Uncapped**: Ignores `feedLimit` setting (always shows all blocked videos)
  - Respects `hidePrivate` setting
  - Videos appear here if:
    - Title matches block-rule, OR
    - Channel has playlist URL rules AND video lacks `sourcePlaylistId`, OR
    - Channel has allow-rules AND video title matches none of them
  - Navbar badge shows total blocked count
- **Use Case**: Review auto-filtered videos, catch false positives

### Playlist View
- **Files**: `convex/videos.ts` (`list` query with `playlistId` arg), `public/js/app.js` (playlist banner)
- **URL**: `index.html?playlistId=PLxxxxxxx&playlistTitle=Playlist+Name`
- **Behavior**:
  - Shows ONLY videos with `sourcePlaylistId` matching the URL param
  - Ignores allow/block rules (shows all videos from playlist regardless of title)
  - Respects `feedLimit` setting
  - Respects `hidePrivate` setting
  - Banner shows: `[Channel] / [Playlist Name] · N videos [YouTube link icon]`
  - Navbar counts remain global (not scoped to playlist)
- **Access**: Playlists panel → Playlist row → Click "View" button
- **Clear**: Click `× Playlist` pill in sticky channel avatar bar

### Channel-Scoped View
- **Files**: `convex/videos.ts` (`list` query with `channelId` arg), `public/js/app.js`
- **URL**: `index.html?channelId=UCxxxxxxx`
- **Behavior**:
  - Shows ONLY videos from one channel
  - Applies all filters (rules, shorts, privacy, favorites, etc.)
  - Respects `feedLimit` setting
  - Navbar counts scoped to this channel only
- **Access**: Channels page → Channel card → Title link OR avatar in channel strip

### Folder-Scoped View
- **Files**: `convex/videos.ts` (`list` query with `folder` arg), `public/js/app.js` (folder pills)
- **URL**: `index.html?folder=FolderName`
- **Behavior**:
  - Shows ONLY videos from channels in the selected folder
  - Folder Only channels become visible when their folder is selected
  - Applies all filters (rules, shorts, privacy, favorites, etc.)
  - Respects `feedLimit` setting
  - Navbar counts scoped to this folder only
  - Preserved when switching between Main/Shorts/Watch Later/Long/Blocked
- **Access**: Feed page → Folder pill buttons OR channel card folder link

---

## Video Actions

### Mark Seen/Unseen
- **Files**: `convex/videos.ts` (`toggleRead`, `markSeenByVideoId` mutations), `public/js/app.js`
- **UI**: Video card → Eye icon toggle (top-right)
- **Behavior**:
  - **Automatic**: Clicking video card link (opens YouTube) marks video seen via `onclick="markVideoSeen('videoId')"`
  - **Manual**: Eye icon toggles `isNew` flag without navigating away
  - Seen videos:
    - Eye-slash icon (grey)
    - Removed from Unseen feed
    - Decrement unseen count badge
  - Unseen videos:
    - Eye icon (white)
    - Appear in Unseen feed
    - Increment unseen count badge
- **Mark All Seen**: Settings page → "Mark All Unseen Videos as Seen" button → Confirms → Marks all unseen videos seen (scoped to active folder if selected)

### Save to Favorites
- **Files**: `convex/videos.ts` (`toggleFavorite` mutation), `public/js/app.js` (`toggleFavorite()`)
- **UI**: Video card → Star icon toggle (hover actions)
- **Behavior**:
  - Toggles `isFavorite` flag
  - Starred videos:
    - Solid gold star icon
    - Appear in Favorites feed
  - Unstarred videos:
    - Outline star icon (grey on hover)
    - Hidden from Favorites feed
- **Use Case**: Bookmark videos for later re-watch or reference

### Add to Watch Later
- **Files**: `convex/videos.ts` (`toggleWatchLater` mutation), `public/js/app.js` (`toggleWatchLater()`)
- **UI**: Video card → Clock icon toggle (hover actions)
- **Behavior**:
  - Toggles `isWatchLater` flag
  - Watch Later videos:
    - Solid sky-blue clock icon
    - Hidden from ordinary feeds (main/shorts/unseen/seen/favorites)
    - Appear ONLY in Watch Later feed
  - Regular videos:
    - Outline clock icon (grey on hover)
    - Visible in all feeds
- **Use Case**: Move high-priority videos to dedicated queue

### Mark as Long Video
- **Files**: `convex/videos.ts` (`toggleLong` mutation), `public/js/app.js` (`toggleLong()`)
- **UI**: Video card → Hourglass icon toggle (hover actions)
- **Behavior**:
  - Toggles `isLong` flag
  - Long videos:
    - Solid violet hourglass icon
    - Hidden from ordinary feeds (main/shorts/unseen/seen/favorites)
    - Appear ONLY in Long Videos feed
  - Regular videos:
    - Outline hourglass icon (grey on hover)
    - Visible in all feeds
- **Use Case**: Save long-form content (podcasts, lectures) separately from regular videos

### Manual Short Override
- **Files**: `convex/videos.ts` (`toggleShort` mutation), `public/js/app.js`
- **UI**: Video card → Mobile icon toggle (hover actions, future implementation)
- **Behavior**:
  - Overrides automatic shorts detection
  - `isShort` field persists across refreshes
  - Manual override takes precedence over `shortsThresholdSeconds` check
- **Use Case**: Correct false positives (video labeled #shorts but is 10 minutes long)

### Delete Video
- **Files**: `convex/videos.ts` (`remove` mutation), `public/js/app.js` (`deleteVideo()`)
- **UI**: Video card → Trash icon (hover actions) → Confirm modal
- **Behavior**:
  - Permanently deletes video document from database
  - Confirmation required: "Delete '{videoTitle}'? This action cannot be undone."
  - Video removed from all feeds (main/shorts/watchlater/long/blocked/playlist)
  - Decrement all applicable counts
- **Irreversible**: Video only reappears if channel is refreshed and YouTube still has it
- **Use Case**: Remove spam, duplicate, or irrelevant videos

---

## Refresh & Sync

### Manual Refresh (Single Channel)
- **Files**: `convex/refresh.ts` (`refreshChannel` action), `public/js/app.js` (`refreshChannel()`)
- **UI**: Channels page → Channel card → Sync icon
- **Flow**:
  1. Fetches latest 15 videos from YouTube (Data API v3 OR RSS feed)
  2. For each video:
     - Checks if `videoId` already exists (by_videoId index)
     - If new: Inserts with `isNew=true`
     - If existing: Updates title/link/published/duration if changed
  3. Applies allow/block/playlist rules
  4. Fetches playlist videos if channel has playlist URLs in rules
  5. Backfills missing durations (if API key is set)
  6. Returns `{ newVideos, durationsUpdated }`
- **Toast**: "Refreshed {channelName}! N new videos, M durations updated"
- **Animation**: Sync icon spins during request

### Manual Refresh (All Channels)
- **Files**: `convex/refresh.ts` (`refreshAll` action), `public/js/app.js` (`refreshAllChannels()`)
- **UI**: Navbar → Refresh button (circular arrow icon)
- **Flow**:
  1. Queries all enabled channels
  2. Runs `refreshChannel` for each in parallel (Promise.all)
  3. Aggregates `{ totalNew, durationsUpdated, channels: [...] }`
  4. Shows detailed toast with video cards for new videos
- **Toast**: Special toast with video cards (grouped by channel), dismissable
- **Animation**: Refresh button pulses during request (red glow + icon spin)
- **Error Handling**: Failed channels logged to console, others succeed

### Auto-Refresh (Cron)
- **Files**: `convex/crons.ts`, `convex/refresh.ts` (`refreshAllCron` internal action)
- **Schedule**: Every 6 hours (production only, not in `npx convex dev`)
- **Flow**:
  - Identical to manual "Refresh All"
  - No frontend notification (happens server-side)
  - Next page load shows new videos with `isNew=true` badges
- **Verification**: Convex dashboard → Crons tab → Check last run timestamp
- **Customization**: Edit `convex/crons.ts` interval (hours/minutes)

### Backfill Durations
- **Files**: `convex/refresh.ts` (`backfillDurations` action), `public/js/app.js` ("Check Updates" button)
- **Trigger**: Automatically called during manual refresh if API key is set
- **UI**: Stats page → "Check Updates" button (alternative manual trigger)
- **Flow**:
  1. Queries last 50 videos with missing `duration` field
  2. Fetches durations from YouTube Data API v3 (videos endpoint)
  3. Updates videos with ISO-8601 formatted durations (e.g. "12:34")
  4. Returns `{ updated, checked }`
- **Toast**: "Backfilled N video durations"
- **Use Case**: Older videos added before duration fetching was implemented

### Load Playlist Videos
- **Files**: `convex/refresh.ts` (`loadPlaylistVideos` action), `public/js/app.js` (playlists panel)
- **UI**: Playlists panel → Playlist row → "Load" button → Modal with item count slider → "Load N Videos"
- **Flow**:
  1. Fetches N videos from YouTube playlist (Data API v3, paginated in batches of 50)
  2. Fetches canonical titles by video ID (prevents playlist-item title mismatches)
  3. Inserts with `sourcePlaylistId` + `sourcePlaylistTitle` fields
  4. Skips title filtering (playlist videos bypass allow/block rules)
  5. Caches playlist metadata in channel's `playlistMeta` array
  6. Returns `{ newVideos }`
- **Toast**: "Loaded N new videos from {playlistName}"
- **Item Limit Options**: 50, 100, 200, 500, All (up to 5000 hardcap)
- **Use Case**: Bulk-load entire playlists for binge-watching

---

## Sorting & Filtering

### Sort By
- **Files**: Client-side only (`public/js/app.js` → `sortVideosByParam()`)
- **UI**: Feed page → Filter dropdown → "Sort By" section
- **Options**:
  - **Newest First** (default): `sortBy=date-desc` → Published date descending
  - **Oldest First**: `sortBy=date-asc` → Published date ascending
  - **Title A→Z**: `sortBy=title-asc` → Alphabetical by title
  - **Title Z→A**: `sortBy=title-desc` → Reverse alphabetical by title
- **Behavior**:
  - Applied AFTER backend returns videos (client-side sort)
  - Preserved when switching filters/folders
  - Active sort highlighted in indigo in dropdown
- **Performance**: Sorts only videos on current page (respects feed limit)

### Feed Limit
- **Files**: `convex/settings.ts` (`updateFeedLimit` mutation), `public/js/app.js` (navbar dropdown + settings page)
- **UI**: 
  - Navbar → Dropdown (20/50/100/200/500/1000/All)
  - Settings page → "Videos Per Feed Page" dropdown
- **Options**: 20, 50 (default), 100, 200, 500, 1000, All (0 = unlimited)
- **Behavior**:
  - Applied server-side BEFORE returning videos
  - **Bypassed for**: Blocked Items, Watch Later, Long Videos (always show all)
  - Header count shows total BEFORE limit (so you know how many exist)
  - Active limit shown in navbar badge (white pill)
- **Use Case**: Reduce clutter on slow connections or when browsing casually

### Unseen First
- **Files**: `convex/settings.ts` (`unseenFirst` flag), `convex/videos.ts` (sort logic)
- **UI**: Settings page → "Show Unseen Videos First" toggle
- **Behavior**:
  - When enabled: Unseen videos (`isNew=true`) sorted BEFORE seen videos, THEN by date within each group
  - When disabled: Pure chronological sort (no unseen prioritization)
  - Applies to: Main feed, Shorts feed
  - Does NOT apply to: Favorites, Watch Later, Long Videos, Blocked (already explicitly filtered)
- **Use Case**: Ensure you never miss new videos when scrolling

---

## Playlists

### List Channel Playlists
- **Files**: `convex/youtube.ts` (`listChannelPlaylists` action), `public/js/app.js` (playlists panel)
- **UI**: Channels page → Channel card → "Playlists" button → Modal with playlist list
- **Flow**:
  1. Fetches all playlists from channel (YouTube Data API v3)
  2. Returns `{ id, title, url, count }` for each
  3. Marks playlists already in channel rules with checkmark badge
- **Requires**: YouTube Data API v3 key set in Settings
- **Error**: "A YouTube Data API v3 Key is required in Settings to load channel playlists."

### Add Playlist to Channel Rules
- **Files**: `convex/channels.ts` (`updateRules` mutation), `public/js/app.js` (`addPlaylistToChannelRules()`)
- **UI**: Playlists panel → Playlist row → "+ Rule" button
- **Flow**:
  1. Appends playlist URL to `:Playlists:` section of `rulesText`
  2. Saves updated rules
  3. Re-renders playlists panel (playlist now has checkmark + View button)
  4. Re-opens rules modal (so you see the added line)
  5. **Auto-opens Load modal** (one-click add + load workflow)
- **Behavior**: Playlist URL triggers strict playlist mode (only videos with matching `sourcePlaylistId` appear in main feed)

### Remove Playlist Rule
- **Files**: `convex/channels.ts` (`removePlaylistRule` mutation), `public/js/app.js`
- **UI**: Playlists panel → Playlist row → Hover `×` button → Click
- **Flow**:
  1. Removes playlist URL line from `rulesText`
  2. Videos remain in DB (not deleted)
  3. Videos will be hidden from main feed if they fail allow-rules
  4. Re-renders playlists panel (playlist loses checkmark + View button)
  5. If currently viewing that playlist → navigates back to main feed
- **Confirmation**: None (instant removal, can re-add via "+ Rule" button)

### Playlist Metadata Cache
- **Files**: `convex/channels.ts` (`playlistMeta` field, `upsertPlaylistMeta` mutation)
- **Purpose**: Store playlist titles for banner/UI display without re-fetching from YouTube
- **Populated By**:
  - `refreshChannel` (when fetching playlist videos)
  - `loadPlaylistVideos` (after loading)
  - Playlists panel auto-sync (when fetching playlist list)
- **Used By**: Playlist banner title fallback, playlists panel checkmarks

---

## Stats & Analytics

### Upload Heatmap
- **Files**: `convex/stats.ts` (`heatmap` query), `public/stats.html`, `public/js/app.js` (`renderStats()`)
- **UI**: Stats page → Week/Month toggle → Heatmap grid
- **Behavior**:
  - Shows upload frequency per channel per day
  - Periods: Last 7 days (week) or Last 30 days (month)
  - Color intensity: More uploads = darker red
  - Sorted by total uploads in period (descending)
  - Respects `hideShorts` setting (excludes shorts from count if enabled)
  - **Does NOT apply title rules** (shows raw channel output, not filtered feed)
- **Summary Cards**:
  - Active channels (uploaded in period)
  - Total uploads in period
  - Unseen videos
  - Filtered videos (blocked by rules)
  - Channels with filters enabled
- **Channel Details Panel**:
  - Per-channel stats: Period count, unseen count, total shown, filter count, last upload date
  - Sorted by period activity (descending)

### Convex Database Stats
- **Files**: `convex/stats.ts` (`heatmap` query includes DB stats), `public/js/app.js`
- **UI**: Stats page → "Convex Database" card
- **Metrics**:
  - Total videos in DB
  - Unseen videos
  - Seen videos
  - Favorite videos
  - Total channels (enabled + disabled)
  - Estimated DB size (MB)
  - Free tier limit (1000 MB)
  - Percent storage used
- **Calculation**: Estimated size = (videos × 1.2 KB) + (channels × 0.8 KB)

### YouTube API Quota Stats
- **Files**: `convex/stats.ts` (`heatmap` query includes quota), `convex/settings.ts` (`recordQuotaUsage`), `public/js/app.js`
- **UI**: Stats page → "YouTube API Quota" card
- **Metrics**:
  - Today's units used
  - Today's requests made
  - Percent of daily limit (10,000 units)
  - Remaining units today
  - Total units (all-time)
  - Total requests (all-time)
- **Tracking**: Every action that calls YouTube Data API records usage in `apiQuota` table
- **Cost**: Each refresh = ~2 units (1 for channel feed, 1 for durations)

### Client-Side Execution Tracker
- **Files**: `public/js/app.js` (`trackConvexExecution()`, `getConvexExecutions()`)
- **UI**: Stats page → "Convex Function Executions (This Browser)" card
- **Storage**: LocalStorage (`convexExecutions`)
- **Metrics**:
  - Queries (reads)
  - Mutations (writes)
  - Actions (external I/O)
  - Total executions
  - Percent of free tier limit (1M/month)
- **Reset**: Stats page → "Reset Counters" button
- **Note**: This is CLIENT-SIDE ONLY tracking (one browser, not global)

---

## Settings

### Show Seen Toggle (Legacy)
- **Files**: `convex/settings.ts` (`show_seen` key), `public/settings.html`
- **UI**: Settings page → "Enable Category ALL/SEEN/UNSEEN" toggle
- **Status**: **Deprecated** (feed always shows all three categories now)
- **Preserved**: For backward compatibility, but no functional effect

### Hide Shorts
- **Files**: `convex/settings.ts` (`hide_shorts` key), `convex/videos.ts` (filter logic)
- **UI**: Settings page → "Hide YouTube Shorts" toggle
- **Behavior**:
  - **Enabled**: Hides shorts from Main/Unseen/Seen/Favorites feeds
  - **Disabled**: Shorts appear in all feeds
  - **Does NOT apply to**: Shorts feed, Blocked Items, Watch Later, Long Videos
- **Detection**: Video is short if `duration ≤ channel.shortsThresholdSeconds` (default 180s) OR `#shorts` in title OR `/shorts/` in URL
- **Override**: Manual `isShort` flag takes precedence

### Hide Private & Deleted Videos
- **Files**: `convex/settings.ts` (`hide_private` key), `convex/videos.ts` (`isPrivateVideo()`)
- **UI**: Settings page → "Hide Private & Deleted Videos" toggle
- **Behavior**:
  - **Enabled**: Hides videos with title exactly matching "Private video" or "Deleted video"
  - **Disabled**: Shows all videos
  - **Applies to**: All feeds and counts (global filter)
- **Use Case**: Clean up feed from removed YouTube content

### Unseen First
- See "Sorting & Filtering → Unseen First" section above

### Default Landing Feed View
- **Files**: `convex/settings.ts` (`default_feed_filter` key)
- **UI**: Settings page → "Default Landing Feed View" dropdown
- **Options**: All Videos, Unseen, Seen, Favorites, Watch Later, Blocked Items, Shorts
- **Behavior**: When visiting `index.html` without `?category=` param, redirects to saved default
- **Default**: "All Videos"

### Default Shorts Feed View
- **Files**: `convex/settings.ts` (`default_shorts_filter` key)
- **UI**: Settings page → "Default Shorts Feed View" dropdown
- **Options**: All Shorts, Unseen, Seen, Favorites, Watch Later
- **Behavior**: When visiting `index.html?category=shorts` without `?subCategory=` param, uses saved default
- **Default**: "All Shorts"

### Feed Limit
- See "Sorting & Filtering → Feed Limit" section above

### Mark All Seen
- See "Video Actions → Mark Seen/Unseen" section above

### YouTube Data API v3 Key
- **Files**: `convex/settings.ts` (`youtube_data_api_key` key), `convex/youtube.ts` (all fetch functions)
- **UI**: Settings page → "YouTube Data API v3 Key" input + "Clear saved key" checkbox
- **Behavior**:
  - **Set**: All channel/video fetches use official YouTube Data API v3 (reliable, fast, accurate)
  - **Not set**: Falls back to RSS feeds (unreliable, often 404, limited to 15 videos)
  - Stored in Convex DB (encrypted, never sent to frontend)
  - Can be cleared with checkbox + "Save Settings"
- **Quota**: 10,000 units/day (free tier), each refresh uses ~2 units
- **Obtain**: https://console.cloud.google.com → APIs & Services → Credentials → Create API Key

---

## UI/UX Patterns

### Flash Messages (Toasts)
- **Files**: `public/js/app.js` (`flash()`, `dismissToast()`)
- **Types**:
  - **Success**: Green checkmark icon, emerald border
  - **Error**: Red triangle-exclamation icon, rose border
  - **Info**: Yellow info icon, amber border
- **Duration**: 3 seconds (auto-dismiss) OR permanent (`duration=0`)
- **Dismissal**: Click X button OR wait for auto-dismiss
- **Animation**: Slide up from bottom-right, fade out on dismiss
- **Special**: Refresh results show video cards inside toast (see "Refresh & Sync" section)

### Modals/Popups
- **Types**:
  - **Channels**: Add channel form, search, sort
  - **Stats**: Heatmap, database stats, quota usage
  - **Settings**: All user preferences
  - **Playlists**: Playlist list with actions
  - **Rules**: Textarea for allow/block/playlist rules
  - **Load**: Playlist item count slider + confirmation
- **Backdrop**: Semi-transparent black overlay (click to close)
- **Scrollbar**: Custom dark scrollbar (slate grey on dark background)
- **Escape Key**: Closes top modal
- **Animation**: Fade in (220ms ease-out)

### Channel Avatar Strip
- **Files**: `public/js/app.js` (`channelAvatarsBar`)
- **UI**: Feed page → Sticky bar below navbar with channel avatars
- **Behavior**:
  - Shows channels represented in current feed (not all channels)
  - Selected channel has white ring border
  - Hover scales avatar + tooltip with channel name
  - Click avatar → navigates to channel-scoped feed
  - Active folder/playlist preserved in avatar links
  - If `?playlistId=` active: Shows sticky `× Playlist` pill (sky blue, click to clear)
- **Animation**: Hover scale + translateY + box-shadow + z-index stacking (see `styles.css`)

### Video Cards
- **Files**: `public/js/app.js` (`videoCard()`)
- **Layout**: Thumbnail + title + metadata + hover actions
- **Thumbnail**:
  - YouTube thumbnail (mqdefault.jpg)
  - Duration badge (bottom-right, black/85 bg)
  - Playlist badge (top-left, amber bg, if `isPlaylist=true`)
- **Title**: 2-line clamp, truncates with ellipsis
- **Metadata Row**:
  - Channel name + thumbnail (grey text)
  - Publish date (relative: "5h ago", "3d ago", "Jan 15, 2024")
  - Eye icon (seen/unseen toggle)
- **Hover Actions** (bottom overlay):
  - Star icon (save to favorites)
  - Clock icon (add to Watch Later)
  - Hourglass icon (mark as Long Video)
  - Trash icon (delete video, shows confirm modal)
- **Click Behavior**: Opens YouTube video in new tab + marks seen (via `onclick="markVideoSeen('videoId')"`)
- **IDs**: Every card has `id="video-{videoId}"` for Element_Copy browser extension compatibility

### Channel Cards
- **Files**: `public/js/app.js` (`channelCard()`)
- **Layout**: Avatar + name + metadata + action buttons
- **Avatar**: YouTube channel thumbnail OR 2-letter initials (if no thumbnail)
- **Metadata**:
  - Subscriber count (if available)
  - Last upload date (relative: "Updated 2h ago")
  - Total videos in DB
  - Folder badge (if assigned)
  - Folder Only badge (folder icon, if enabled)
  - Shorts cutoff badge (stopwatch + "≤ Xs", if ≠ 180s)
- **Actions**:
  - Sync icon (refresh single channel)
  - Sliders icon (open rules modal)
  - List icon (open playlists panel)
  - Gear icon (open per-channel settings: shorts cutoff, folder only)
  - Power icon (enable/disable channel)
  - Trash icon (delete channel + all videos, shows confirm modal)
- **IDs**: Every card has `id="channel-{channelId}"`

### Navbar
- **Files**: `public/js/app.js` (`renderNav()`)
- **Layout**: Two rows on mobile (feed controls + action icons), single row on desktop
- **Feed Controls** (left):
  - Feed limit dropdown (20/50/100/200/500/1000/All)
  - Current count badge (white pill, shows videos on current page)
  - Folder pills (active folder + other folders)
- **Navigation Icons** (right):
  - YouTube icon (main feed) + unseen count badge
  - Mobile icon (shorts feed) + unseen shorts count badge
  - Clock icon (Watch Later feed) + saved count badge
  - Hourglass icon (Long Videos feed) + saved count badge
  - List icon (Playlists popup)
  - Ban icon (Blocked Items feed) + blocked count badge
  - Filter icon (opens filter dropdown)
  - TV icon (opens Channels popup)
  - Chart icon (opens Stats popup)
  - Gear icon (opens Settings popup)
  - Refresh icon (Check Updates button)
- **Active State**: Active feed icon highlighted in red/amber/sky/violet (depending on feed type)
- **Sticky**: Fixed to top of viewport (z-index: 70)

---

## Advanced Features

### Search Channels (Local)
- **Files**: `public/js/app.js` (`handleChannelSearchInput()`)
- **UI**: Channels page → Search input (placeholder: "Search channels or paste YouTube URL to add...")
- **Behavior**:
  - Filters channel cards by name (case-insensitive substring match)
  - If input looks like a YouTube URL (contains "youtube.com" or "youtu.be"): Treats as "Add Channel" URL
  - If input is blank: Shows all channels
  - Does NOT search videos or descriptions (channels only)
- **Use Case**: Quickly find a channel in a long list

### Channel Sort
- **Files**: `public/js/app.js` (`changeChannelSort()`)
- **UI**: Channels page → Sort dropdown (top-right)
- **Options**:
  - **Recent**: Last upload date descending (default)
  - **Name (A-Z)**: Alphabetical by channel name
  - **Folder**: Grouped by folder, then alphabetical
  - **Inactive**: Disabled channels first, then by last upload date
- **Storage**: LocalStorage (`channelSort`)
- **Behavior**: Client-side sort, applied after filtering

### Folder Picker (Video Cards)
- **Files**: `public/js/app.js` (`moveVideoToFolder()`)
- **UI**: Video card → Hover actions → Folder icon → Custom dropdown
- **Behavior**:
  - Shows list of all folders + "Uncategorized" option
  - Moves video's channel to selected folder
  - Updates channel card folder badge
  - Re-renders feed (if folder filter was active)
- **Custom Dropdown**: Content-sized menu (not native `<select>`) for readable folder names without width constraints

### Playlist Banner
- **Files**: `public/js/app.js` (rendered in `initFeed()`)
- **UI**: Feed page → Top banner when `?playlistId=` is active
- **Layout**: `[Channel Icon] Channel Name / Playlist Name · N videos [YouTube Link Icon]`
- **Title Resolution** (in order):
  1. `?playlistTitle=` URL param (set by playlists panel nav)
  2. Video's `sourcePlaylistTitle` field (from DB)
  3. Channel's `playlistMeta` cache
  4. Fallback: "Playlist"
- **Count**: Total videos in playlist (scoped by current filters)
- **Link**: Opens YouTube playlist page in new tab
- **Close**: Click `× Playlist` pill in channel avatar strip OR navigate to different feed

### Channel Feed Navigation
- **Files**: `public/js/app.js` (channel card title link + avatar strip)
- **UI**: 
  - Channels page → Channel card → Title link
  - Feed page → Channel avatar strip → Avatar
- **Behavior**:
  - Navigates to `index.html?channelId=UCxxxxxxx`
  - Preserves active folder/playlist/sort params
  - Navbar counts scoped to this channel only
  - Shows only this channel's videos (all filters still apply)
- **Use Case**: Deep-dive into a single channel's uploads

---

## Keyboard Shortcuts

**Current Status**: NONE

**Future Enhancement**: Vim-style navigation (`j`/`k` for up/down, `gg`/`G` for top/bottom, `x` for mark seen, `f` for favorite, etc.)

---

## Browser Compatibility

**Tested & Supported**:
- Chrome/Edge 90+ (Chromium)
- Firefox 88+
- Safari 14+

**Not Supported**:
- Internet Explorer (any version)
- Opera Mini (JavaScript limitations)

**Known Issues**:
- Custom scrollbar styling (`::-webkit-scrollbar`) only works in Chromium browsers
- Dark mode form controls (`color-scheme: dark`) only works in Chromium/Firefox 96+

---

## Accessibility

**Current Level**: Minimal (not WCAG compliant)

**Implemented**:
- Semantic HTML5 elements (`<nav>`, `<main>`, `<article>`)
- ARIA labels on icon-only buttons (`aria-label="Refresh all channels"`)
- Keyboard navigation (tab order follows visual order)
- Focus visible outlines (Tailwind default)

**Missing**:
- Screen reader announcements for toast messages
- Skip to content link
- ARIA live regions for dynamic content updates
- High contrast mode support
- Keyboard shortcuts for all actions
- Focus trap in modals

**Future Enhancement**: Full WCAG 2.1 AA compliance

# Problems & Fixes

Known issues, their root causes, and solutions. This is a living document tracking all incidents and their resolutions.

---

## Database I/O Limit Reached (2026-08-26)

### Symptoms
- Convex dashboard shows "Database I/O: 6.09 GB / 6 GB" (free tier limit)
- Feed page slow to load
- Navbar counts take 2-3 seconds to update
- Convex logs show "Read limit exceeded" warnings

### Root Cause
`convex/videos.ts` → `counts` query called `ctx.db.query("videos").collect()` — reading EVERY video in the database — on EVERY page load, tab switch, and navbar update. With 9 MB of video data read hundreds of times per session, I/O accumulated rapidly.

### Fix
1. **Single-channel queries**: Use `by_channelId` index + `.collect()` (reads only that channel's videos, not the whole table)
2. **Multi-channel queries**: Cap at `take(5000)` most recent videos from `by_published` desc (accurate for all practical use)
3. **Unread count**: Cap at `take(3000)` from `by_published` (unread videos are always recent)
4. **Playlists query**: Loop over channels with `by_channelId` indexed reads (only reads video rows for channels that actually have playlist rules)
5. **New indexes**: Added `by_isNew`, `by_isWatchLater`, `by_isLong` indexes for future O(1) filtered queries

### Impact
Database I/O reduced from ~6 GB/month to ~1 GB/month (83% reduction).

### Prevention
- **Never use `.collect()` on large tables** — always use `.take(N)` with a bounded limit
- **Prefer indexed queries** — use `.withIndex()` whenever possible
- **Monitor I/O usage** — Check Convex dashboard regularly during development

---

## YouTube RSS Feed Intermittent 404s (Late 2025 - Present)

### Symptoms
- Refresh returns 0 new videos despite channel having recent uploads
- Backend logs show "YouTube RSS feed returned 404"
- Manual visit to `https://www.youtube.com/feeds/videos.xml?channel_id=UC...` returns 404 or empty XML

### Root Cause
YouTube's RSS endpoint (`feeds/videos.xml`) has been intermittently unavailable since late 2025. Not a bug in our code — YouTube's infrastructure issue.

### Temporary Workaround
1. Wait 5-10 minutes and retry
2. Use YouTube Data API v3 instead (set API key in Settings)

### Permanent Fix
Use YouTube Data API v3 as primary fetcher (requires API key):
1. Go to https://console.cloud.google.com
2. Create project (or reuse one)
3. Enable "YouTube Data API v3"
4. Create API key
5. Settings page → Paste API key → Save

### API Key Benefits
- Reliable (official API, 99.9% uptime)
- Fast (direct database queries, not RSS generation)
- Feature-rich (playlists, durations, pagination)
- Free tier: 10,000 units/day (each refresh uses ~2 units)

### Fallback Behavior
If API key is NOT set: Falls back to RSS feed (unreliable, often 404, limited to 15 videos)

---

## Shorts Slipping Through (Pre-2026-10-13)

### Symptoms
- Videos labeled "#shorts" appear in main feed despite `hideShorts=true`
- Videos 90-180 seconds long (3 minutes or less) not detected as Shorts

### Root Cause
Default `shortsThresholdSeconds` was 60 seconds, but YouTube extended Shorts to up to **3 minutes (180 seconds)** in 2024. Videos between 61-180s were not caught by the detector.

### Fix (2026-10-13)
Changed default cutoff from 60s → 180s in:
- `convex/videos.ts`: `isShortVideo()` default parameter
- `convex/channels.ts`: Fallback in `list` query
- `convex/stats.ts`: Fallback in heatmap query
- `public/js/app.js`: Badge highlight condition, gear modal default

### Impact
Channels with stored custom threshold retain their value; channels with no stored threshold now use 180s.

### Prevention
Monitor YouTube's Shorts policy changes (currently up to 3 minutes as of 2024).

---

## "Could Not Resolve YouTube Channel ID" (Recurring)

### Symptoms
- Add channel form returns error: "Could not resolve YouTube Channel ID. Please check the URL."
- Occurs sporadically for valid YouTube URLs

### Root Cause
YouTube frequently changes its page HTML structure, breaking the scraping regex patterns in `convex/youtube.ts` → `resolveViaScrape()`.

### Temporary Workaround
Use YouTube Data API v3 (set API key in Settings) — API resolution takes precedence over scraping.

### Manual Fix (If Scraping Fails)
1. Open channel page in browser
2. View page source (Ctrl+U)
3. Search for `"channelId":"UC`
4. Find the actual regex pattern YouTube is currently using
5. Update `resolveViaScrape()` in `convex/youtube.ts` with new pattern

### Current Patterns (as of 2026-08-18)
```typescript
// Most reliable: canonical link
const canonical = html.match(/<link rel="canonical" href="[^"]*\/channel\/(UC[A-Za-z0-9_-]{20,})"/);

// Fallback: meta tag
const metaMatch = html.match(/<meta itemprop="identifier" content="(UC[A-Za-z0-9_-]{20,})"/);

// Fallback: ytInitialData JSON
const jsonMatch = html.match(/"channelId":"(UC[A-Za-z0-9_-]{20,})"/);

// Fallback: RSS alternate link
const rssMatch = html.match(/channel_id=(UC[A-Za-z0-9_-]{20,})/);
```

### Prevention
- **Always use API-first resolution** when API key is set
- Keep multiple fallback patterns (canonical → meta → JSON → RSS)
- Monitor YouTube's HTML changes (subscribe to YouTube Dev mailing list)

---

## Crons Not Running in Development (Expected)

### Symptoms
- Auto-refresh cron job does not execute during `npx convex dev`
- Convex dashboard → Crons tab shows "Last run: Never"

### Root Cause
Crons ONLY run in deployed production environments. The local dev server (`npx convex dev`) does NOT execute scheduled functions.

### Fix
**Not a bug** — this is expected behavior. To test crons:
1. Deploy backend: `npx convex deploy`
2. Wait for next scheduled execution (or trigger manually from dashboard)
3. Check Convex dashboard → Crons tab → Verify last run timestamp

### Manual Testing
To test refresh logic without waiting for cron:
1. Open Feed page
2. Click navbar Refresh button (circular arrow icon)
3. This calls the same `refreshAll` action that the cron uses

---

## Convex URL Not Configured

### Symptoms
- Page loads with error banner: "Convex URL is not configured yet. Paste your deployment URL into public/js/config.js"
- All API calls fail with "invalid response"

### Root Cause
`public/js/config.js` still has placeholder URL: `window.CONVEX_URL = "https://YOUR-DEPLOYMENT-123.convex.cloud";`

### Fix
1. Run `npx convex dev` (generates `.env.local` with real URL)
2. Copy `CONVEX_URL` from `.env.local` OR Convex dashboard → Deployments → Settings → URL
3. Paste into `public/js/config.js`:
   ```javascript
   window.CONVEX_URL = "https://your-actual-deployment-123.convex.cloud";
   ```
4. Refresh browser (hard refresh: Ctrl+Shift+R)

### Prevention
- README.md includes setup instructions
- Config validation on page load shows banner if URL contains "YOUR-DEPLOYMENT"

---

## Feed Shows Fewer Videos Than Expected

### Symptoms
- Feed page shows 50 videos but navbar badge says "245 unseen"
- Scrolling down doesn't load more videos

### Root Cause
**Not a bug** — Feed limit is applied (default 50). This is intentional to prevent browser freeze when rendering 1000+ cards.

### Fix
Change feed limit:
1. **Quick**: Navbar → Dropdown → Select "100 Limit" or "All Limit"
2. **Persistent**: Settings page → "Videos Per Feed Page" → Select limit → Save Settings

### Notes
- Header count shows total BEFORE limit (so you know how many exist)
- Blocked Items, Watch Later, Long Videos feeds are **uncapped** (always show all)

---

## Playlist Videos Not Loading

### Symptoms
- Playlists panel shows "0 videos" for a playlist with 500+ videos
- Clicking "Load" button returns "0 new videos"

### Root Cause 1: No API Key Set
Playlist loading REQUIRES YouTube Data API v3 (RSS feeds don't support playlists).

**Fix**: Settings page → Paste YouTube Data API v3 key → Save Settings

### Root Cause 2: Playlist Not in Channel Rules
Playlists must be added to channel rules before loading.

**Fix**: 
1. Channels page → Channel card → "Playlists" button
2. Click "+ Rule" button next to playlist
3. Click "Load" button (auto-opens after adding rule)

### Root Cause 3: Playlist Is Private/Unlisted
Private playlists cannot be loaded without proper authentication.

**Fix**: Make playlist public OR contact playlist owner to change visibility.

---

## Stats Heatmap Shows 0 Uploads for Active Channels

### Symptoms
- Stats page heatmap shows 0 uploads for channel that posts daily
- Channel summary shows "0 period count" despite recent uploads

### Root Cause
`hideShorts` is enabled AND channel only posts Shorts.

### Fix
Disable `hideShorts` in Settings OR check raw video count in Convex dashboard → Data → videos table → Filter by `channelId`.

### Note
Stats heatmap intentionally excludes shorts when `hideShorts=true` to match feed behavior. This may change in future (always show raw stats regardless of settings).

---

## White Corners/Resizers on Dark Textareas (Chromium)

### Symptoms
- Dark modal with textarea has bright white square in bottom-right corner when scrollbar appears
- Textarea resize grip shows as white square on dark background

### Root Cause
Chromium (Chrome/Edge) renders native scrollbar corners and textarea resizers in light mode by default, even on dark backgrounds, unless `color-scheme: dark` is explicitly set.

### Fix
Always set `color-scheme: dark` on dark modals/textareas AND style `::-webkit-scrollbar-corner` + `::-webkit-resizer`:

```css
.popup-scrollbar {
  color-scheme: dark; /* Critical for native controls */
  scrollbar-color: #475569 #0f172a;
}

.popup-scrollbar::-webkit-scrollbar-corner {
  background: transparent; /* Prevents white corner */
}

.popup-scrollbar::-webkit-resizer {
  background-color: #0f172a; /* Prevents white resizer grip */
}
```

### Prevention
- Always test dark UIs in Chromium (Chrome/Edge)
- Check scrollable textareas after typing enough to trigger scrollbars
- Rule of thumb: `color-scheme: dark` on ANY dark container with scrollbars or form controls

---

## Duplicate Videos After Refresh

### Symptoms
- Same video appears twice in feed
- Video has two different `_id` values in database

### Root Cause
**Should not happen** — `videoId` field has a unique index (`by_videoId`). Convex automatically deduplicates by `videoId` on insert.

### Investigation Steps
1. Check Convex dashboard → Data → videos table
2. Filter by duplicate `videoId`
3. Compare `channelId` fields (different channels can have same video ID if re-uploaded)

### Fix
If duplicates exist (rare edge case):
1. Delete one of the duplicate rows manually in Convex dashboard
2. File bug report with steps to reproduce

### Prevention
- `videoId` index prevents duplicates at database level
- `addFromFeed` mutation checks for existing `videoId` before insert

---

## Flash Message Stuck on Screen

### Symptoms
- Toast notification doesn't auto-dismiss after 3 seconds
- Clicking X button does nothing

### Root Cause 1: JavaScript Error
Check browser console (F12) for errors. If `dismissToast()` throws, animation never completes.

### Root Cause 2: CSS Animation Blocked
Browser tab was backgrounded during animation, causing `animationend` event to never fire.

### Fix
1. Click anywhere outside the toast (backdrop) → should dismiss
2. Refresh page (hard refresh: Ctrl+Shift+R)
3. If recurring: Check browser console for JS errors, file bug report

### Prevention
- Toast dismissal has 350ms timeout fallback (removes element even if event doesn't fire)
- Manual dismiss button always works (onclick handler, not dependent on animation)

---

## Video Card Hover Actions Not Working

### Symptoms
- Clicking star/clock/hourglass/trash icons does nothing
- No visual feedback on hover

### Root Cause
JavaScript error breaking event handlers OR `onclick` attribute name mismatch between HTML and `app.js`.

### Investigation Steps
1. Open browser console (F12)
2. Look for errors like "toggleFavorite is not defined"
3. Check network tab for failed API calls

### Fix
1. Hard refresh page (Ctrl+Shift+R)
2. Clear browser cache
3. If persists: Check `app.js` function names match HTML `onclick` attributes

### Prevention
- All `onclick` functions are globally accessible (`window.toggleFavorite = function ...`)
- ESLint/TypeScript would catch these mismatches (future enhancement)

---

## Playlist Banner Shows "Playlist" Instead of Real Name

### Symptoms
- Playlist view banner shows generic "Playlist" label instead of actual playlist name
- Playlists panel shows correct name

### Root Cause
`playlistTitle` URL param missing AND `playlistMeta` cache not populated.

### Fix
1. **Immediate**: Re-run "Check Updates" on channel → populates `playlistMeta` cache
2. **Permanent**: Playlists panel auto-includes `playlistTitle` in navigation links

### Title Resolution Order
1. `?playlistTitle=` URL param (set by playlists panel)
2. Video's `sourcePlaylistTitle` field (from DB)
3. Channel's `playlistMeta` cache
4. Fallback: "Playlist"

### Prevention
- Always use playlists panel "View" button (includes title in URL)
- `refreshChannel` and `loadPlaylistVideos` now cache titles in `playlistMeta`

---

## Folder Pills Overlapping on Mobile

### Symptoms
- Folder pills wrap to multiple lines on narrow screens
- Some pills cut off or invisible

### Root Cause
**Expected behavior** — horizontal scrolling on mobile, pills wrap on very narrow screens.

### Fix
**Not a bug** — This is intentional responsive design. On mobile:
- Navbar uses two rows (feed controls + action icons)
- Folder pills scroll horizontally

### Enhancement Ideas (Future)
- Dropdown menu for folders on mobile (instead of pills)
- Collapsible folder section

---

## "Mark All Seen" Not Working for Folder

### Symptoms
- Clicking "Mark All Seen" in Settings marks ALL videos seen, not just current folder
- Folder filter is active but button ignores it

### Root Cause
**Deprecated behavior** — "Mark All Seen" button is on Settings page (global action), not Feed page (folder-scoped action).

### Fix
Future enhancement: Add "Mark All Seen" button to Feed page that respects active folder.

### Workaround
Manually mark videos seen by clicking eye icon on each card.

---

## API Quota Exceeded (429 Error)

### Symptoms
- Refresh fails with "YouTube API quota exceeded"
- Convex logs show "429 Too Many Requests"
- Stats page shows "Today's units: 10,000 / 10,000 (100%)"

### Root Cause
YouTube Data API v3 free tier has 10,000 units/day limit. Each refresh uses ~2 units per channel. Exceeded quota = no more API calls until midnight PST.

### Temporary Workaround
Wait until quota resets (midnight Pacific Time) OR delete API key to fall back to RSS feeds.

### Permanent Fix
1. **Upgrade to paid tier** (expensive, $0.002/unit = $20 for 10k units)
2. **Request quota increase** (Google Cloud Console → IAM → Quotas → YouTube Data API v3 → Request increase)
3. **Reduce refresh frequency** (change cron from 6h to 12h in `convex/crons.ts`)
4. **Prioritize channels** (only refresh high-priority channels daily, others weekly)

### Prevention
- Monitor quota usage in Stats page
- Set up alerts when usage exceeds 80%
- Consider implementing incremental refresh (only check uploads since last run, not full feed)

---

## Search Results Section

### Future Incidents

This section will track any new issues discovered after 2027-01-01. When adding new incidents:
1. Title with symptom summary
2. Root cause analysis
3. Step-by-step fix
4. Prevention strategies
5. Date discovered

---

## Incident Response Template

```markdown
## [Incident Title] (YYYY-MM-DD)

### Symptoms
- Bullet list of user-visible problems

### Root Cause
One-paragraph explanation of what went wrong and why

### Fix
Step-by-step instructions to resolve the issue

### Prevention
How to avoid this in the future

### Related Files
- `path/to/file.ts` (line numbers if relevant)
```

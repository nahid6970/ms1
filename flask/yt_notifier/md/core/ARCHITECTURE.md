# Architecture

## System Overview

YT Notifier uses a **serverless JAMstack** architecture with clear separation between backend logic (Convex) and frontend presentation (static HTML/JS served via Cloudflare Pages).

```
┌─────────────────────────────────────────────────────────────┐
│                    USER BROWSER                              │
│  ┌────────────┐  ┌────────────┐  ┌────────────┐            │
│  │ index.html │  │channels.   │  │ stats.html │            │
│  │  (Feed)    │  │ html       │  │ (Heatmap)  │            │
│  └─────┬──────┘  └──────┬─────┘  └─────┬──────┘            │
│        │                 │              │                    │
│        └─────────────────┴──────────────┘                    │
│                          │                                   │
│                    app.js (shared)                           │
│                          │                                   │
└──────────────────────────┼───────────────────────────────────┘
                           │
                           │ HTTP POST /api/query|mutation|action
                           │ (JSON with path + args)
                           ↓
┌─────────────────────────────────────────────────────────────┐
│                  CONVEX BACKEND                              │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  Convex Runtime (Node.js hosted)                    │   │
│  │  ┌───────────┐  ┌───────────┐  ┌──────────────┐    │   │
│  │  │  Queries  │  │ Mutations │  │   Actions    │    │   │
│  │  │ (reads)   │  │ (writes)  │  │ (external I/O)│   │   │
│  │  └─────┬─────┘  └─────┬─────┘  └──────┬───────┘    │   │
│  │        │              │               │             │   │
│  │        └──────────────┴───────────────┘             │   │
│  │                       │                             │   │
│  │              ┌────────▼─────────┐                   │   │
│  │              │   Convex DB      │                   │   │
│  │              │  (Document Store)│                   │   │
│  │              └──────────────────┘                   │   │
│  └─────────────────────────────────────────────────────┘   │
└─────────────────────────┬───────────────────────────────────┘
                          │
                          │ Actions make external HTTP requests
                          ↓
┌─────────────────────────────────────────────────────────────┐
│                  EXTERNAL SERVICES                           │
│  ┌─────────────────────┐  ┌─────────────────────────────┐  │
│  │ YouTube Data API v3 │  │ YouTube RSS Feeds           │  │
│  │ (channels, videos,  │  │ (feeds/videos.xml)          │  │
│  │  playlists)         │  │ (fallback, often 404)       │  │
│  └─────────────────────┘  └─────────────────────────────┘  │
│  ┌─────────────────────────────────────────────────────┐   │
│  │ YouTube Channel Pages (HTML scraping fallback)      │   │
│  └─────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
```

---

## Request Flow

### 1. Page Load (Query)

```
Browser loads index.html
  ↓
DOMContentLoaded event fires
  ↓
app.js → initFeed()
  ↓
callConvex("query", "videos:list", { category: "all" })
  ↓
POST https://YOUR-DEPLOYMENT.convex.cloud/api/query
  Body: { path: "videos:list", args: { category: "all" }, format: "json" }
  ↓
Convex routes to convex/videos.ts → list query
  ↓
Query reads from Convex DB (indexed by_published)
  ↓
Applies filters (rules, shorts, privacy, folder)
  ↓
Returns JSON array of videos
  ↓
Response: { status: "success", value: [...videos] }
  ↓
app.js → renderVideoGrid(videos)
  ↓
DOM updated with video cards
```

### 2. User Action (Mutation)

```
User clicks star icon on video card
  ↓
onclick="toggleFavorite('videoId123', 'documentId456')"
  ↓
app.js → toggleFavorite()
  ↓
callConvex("mutation", "videos:toggleFavorite", { id: "documentId456" })
  ↓
POST https://YOUR-DEPLOYMENT.convex.cloud/api/mutation
  Body: { path: "videos:toggleFavorite", args: { id: "..." }, format: "json" }
  ↓
Convex routes to convex/videos.ts → toggleFavorite mutation
  ↓
Reads video document by ID
  ↓
Patches document: { isFavorite: !video.isFavorite }
  ↓
Returns void
  ↓
Response: { status: "success", value: null }
  ↓
app.js → flash("Added to favorites!") + reload grid
```

### 3. Background Job (Action)

```
User clicks "Check Updates" button
  ↓
onclick="refreshAllChannels()"
  ↓
app.js → refreshAllChannels()
  ↓
callConvex("action", "refresh:refreshAll", {})
  ↓
POST https://YOUR-DEPLOYMENT.convex.cloud/api/action
  ↓
Convex routes to convex/refresh.ts → refreshAll action
  ↓
Action queries all enabled channels
  ↓
For each channel (parallel):
  ├─ Fetches YouTube RSS feed OR Data API v3
  ├─ Parses XML/JSON response
  ├─ Extracts video entries
  ├─ Runs internal mutation: videos:addFromFeed
  │   ├─ Checks if videoId already exists (by_videoId index)
  │   ├─ Inserts new videos with isNew=true
  │   └─ Updates metadata if video already exists
  └─ Returns { newVideos, durationsUpdated }
  ↓
Aggregates results across all channels
  ↓
Returns { totalNew, durationsUpdated, channels: [...] }
  ↓
Response: { status: "success", value: { totalNew: 5, ... } }
  ↓
app.js → flashRefreshResults(results)
  ↓
Toast notification with new video cards
```

### 4. Scheduled Cron

```
Convex cron scheduler (every 6 hours in production)
  ↓
Triggers: refresh:refreshAllCron (internal action)
  ↓
convex/crons.ts → internal.refresh.refreshAllCron
  ↓
Calls: api.refresh.refreshAll (reuses action from #3)
  ↓
Same flow as manual refresh
  ↓
No frontend notification (happens server-side)
  ↓
Next user page load shows new videos with isNew=true badges
```

---

## Data Model

### Tables & Relationships

```
┌─────────────────┐
│    channels     │
├─────────────────┤
│ _id             │◄───────┐
│ channelId (idx) │        │
│ channelName     │        │
│ url             │        │
│ thumbnail       │        │
│ disabled        │        │
│ category        │        │  Foreign Key (1:N)
│ folderOnly      │        │
│ titleFilters[]  │        │
│ rulesText       │        │
│ shortsThreshold │        │
│ playlistMeta[]  │        │
└─────────────────┘        │
                           │
                           │
┌─────────────────┐        │
│     videos      │        │
├─────────────────┤        │
│ _id             │        │
│ channelId (idx) ├────────┘
│ videoId (idx)   │
│ title           │
│ link            │
│ duration        │
│ published (idx) │
│ isNew (idx)     │
│ isFavorite (idx)│
│ isWatchLater    │
│ isLong          │
│ isShort         │
│ sourcePlaylistId│
│ sourcePlaylist  │
│   Title         │
└─────────────────┘

┌─────────────────┐
│    settings     │
├─────────────────┤
│ _id             │
│ key (idx)       │
│ value (any)     │
└─────────────────┘

┌─────────────────┐
│    apiQuota     │
├─────────────────┤
│ _id             │
│ day (idx)       │
│ units           │
│ requests        │
└─────────────────┘
```

### Key Indexes (Performance-Critical)

| Table | Index | Fields | Purpose |
|-------|-------|--------|---------|
| channels | `by_channelId` | `[channelId]` | Lookup by YouTube channel ID |
| channels | `by_url` | `[url]` | Prevent duplicate channel URLs |
| videos | `by_channelId` | `[channelId]` | All videos for a channel |
| videos | `by_channelId_published` | `[channelId, published]` | Channel's latest videos |
| videos | `by_videoId` | `[videoId]` | Deduplication check |
| videos | `by_published` | `[published]` | Recent videos across all channels |
| videos | `by_isNew` | `[isNew, published]` | Unseen videos feed |
| videos | `by_isFavorite` | `[isFavorite, published]` | Favorites feed |
| videos | `by_isWatchLater` | `[isWatchLater, published]` | Watch Later feed |
| videos | `by_isLong` | `[isLong, published]` | Long Videos feed |
| settings | `by_key` | `[key]` | Settings lookup |
| apiQuota | `by_day` | `[day]` | Daily quota tracking |

---

## State Management

### Frontend State

**Ephemeral (URL params)**:
- `?category=` — Main feed filter (all/unseen/seen/favorites/watchlater/long/blocked/shorts)
- `?subCategory=` — Shorts feed sub-filter (all/unseen/seen/favorites/watchlater/blocked)
- `?folder=` — Active channel folder filter
- `?channelId=` — Single channel view
- `?playlistId=` — Single playlist view
- `?playlistTitle=` — Playlist name for banner (URL-encoded)
- `?sortBy=` — Sort order (date-desc/date-asc/title-asc/title-desc)
- `?period=` — Stats heatmap period (week/month)

**LocalStorage**:
- `convexExecutions` — Client-side execution counter (queries/mutations/actions)
- `channelSort` — Channel page sort preference (recent/name/category/inactive)

**No global state** — Every page load re-fetches from backend

### Backend State

**Persistent (Convex DB)**:
- All channel/video/settings data
- No caching layer — Convex handles query optimization internally
- Indexes ensure fast lookups without explicit caching

**Computed (on-demand)**:
- Unread counts
- Feed totals
- Stats heatmap
- Playlist video counts

---

## Authentication & Authorization

**Current Implementation**: NONE

- Single-user deployment
- Anyone with the deployment URL has full access
- No user accounts, no login, no permissions

**Implications**:
- Do NOT deploy with sensitive/private channel data
- URL secrecy is the only "security"
- Cloudflare Pages URL is public unless behind auth gateway

**Future Enhancement Path**:
1. Add Clerk/Auth0/Firebase authentication
2. Add `userId` field to all tables
3. Scope all queries/mutations to `ctx.auth.getUserId()`
4. Add user registration/login UI
5. Deploy as multi-tenant SaaS

---

## Error Handling

### Backend Errors

**Convex throws `ConvexError` for expected failures**:
```typescript
if (!channelId) {
  throw new ConvexError("Channel ID is required");
}
```

**Frontend receives**:
```json
{
  "status": "error",
  "errorMessage": "Channel ID is required"
}
```

**Unhandled exceptions** are caught by Convex runtime and returned as generic errors.

### Frontend Error Handling

**All `callConvex()` calls are try/catch wrapped**:
```javascript
try {
  const result = await callConvex("query", "videos:list", { category });
} catch (err) {
  flash(err.message || "Something went wrong", "danger");
  console.error("Query failed:", err);
}
```

**Network failures** show user-friendly toast messages.

### External API Failures

**YouTube API rate limit exceeded**:
- Backend logs error
- Returns empty feed
- Frontend shows "No videos found" (not an error toast)

**YouTube RSS 404**:
- Backend logs warning
- Falls back to API if key is set
- Returns empty feed if both fail

**Channel resolution fails**:
- Backend throws `ConvexError("Could not resolve channel")`
- Frontend shows error toast: "Could not resolve YouTube Channel ID. Please check the URL."

---

## Performance Optimization Strategies

### 1. Database Read Optimization

**Problem**: Full table scans (`ctx.db.query("videos").collect()`) hit I/O limits  
**Solution**: Use indexes + `take(N)` for bounded reads

```typescript
// ❌ BAD (reads entire table)
const videos = await ctx.db.query("videos").collect();

// ✅ GOOD (reads only recent 5000)
const videos = await ctx.db.query("videos")
  .withIndex("by_published")
  .order("desc")
  .take(5000);
```

### 2. Query Scoping

**Problem**: Counting unseen videos across all channels scales poorly  
**Solution**: Use `by_isNew` index to read only unseen subset

```typescript
// ✅ GOOD (reads only unseen videos)
const unseen = await ctx.db.query("videos")
  .withIndex("by_isNew", (q) => q.eq("isNew", true))
  .take(3000);
```

### 3. Parallel External Requests

**Problem**: Refreshing 50 channels sequentially takes 50× single channel time  
**Solution**: Use `Promise.all()` for parallel actions

```typescript
// ✅ GOOD (parallel refresh)
const results = await Promise.all(
  channels.map(channel => ctx.runAction(api.refresh.refreshChannel, { channelId: channel.channelId }))
);
```

### 4. Frontend Pagination

**Problem**: Rendering 1000+ video cards freezes browser  
**Solution**: Feed limit dropdown (20/50/100/200/500/1000/All) + virtual scrolling (future)

```javascript
// Current: Limit applied server-side before return
const videos = filtered.slice(0, feedLimit);
```

### 5. Title Rules Pre-Filtering

**Problem**: Fetching 500 playlist videos when only 10 match rules wastes API quota  
**Solution**: ❌ Cannot pre-filter (YouTube API doesn't support title search on playlists)  
**Mitigation**: Load playlists in batches of 50, apply rules post-fetch

---

## Deployment Pipeline

### Development Workflow

```bash
# Terminal 1: Convex backend dev server (watches convex/*.ts)
npx convex dev

# Terminal 2: Cloudflare Pages dev server (serves public/)
npm run dev:pages

# Make changes → both auto-reload
```

### Production Deployment

```bash
# Step 1: Deploy backend (schema migrations run automatically)
npx convex deploy

# Step 2: Deploy frontend (builds + uploads to Cloudflare Pages)
npm run deploy:pages

# Step 3: Verify deployment
# - Check Convex dashboard: Functions deployed, crons enabled
# - Check Cloudflare Pages: Site live, build succeeded
# - Open site URL, test core flows
```

### Environment Variables

**Backend (Convex)**:
```bash
npx convex env set YT_DATA_API_KEY your-api-key         # Dev
npx convex env set --prod YT_DATA_API_KEY your-api-key  # Prod
```

**Frontend (Static)**:
- No env vars (URL hardcoded in `public/js/config.js`)
- Future: Use Cloudflare Pages env vars + build step

---

## Scalability Considerations

### Current Limits (Convex Free Tier)

| Resource | Limit | Current Usage | Headroom |
|----------|-------|---------------|----------|
| Database Storage | 1 GB | ~10 MB | 99% free |
| Function Calls | 1M/month | ~50k/month | 95% free |
| Database I/O | 6 GB/month | ~1 GB/month | 83% free |

### Scaling Bottlenecks

1. **YouTube API quota (10k units/day)**
   - Each channel refresh = ~2 units
   - Max ~5000 channels refreshed/day (impractical)
   - Current: 30 channels = 60 units/refresh × 4 refreshes/day = 240 units/day (2.4%)

2. **Convex function call limit (1M/month)**
   - Every page load = ~3 queries (list, counts, settings)
   - Max ~333k page loads/month
   - Current: ~100 page loads/day = 9k/month (0.9%)

3. **Database I/O (6 GB/month)**
   - Previous bottleneck before optimization (full table scans)
   - Now using indexed queries + bounded reads
   - Current: ~1 GB/month (16%)

### Growth Strategy

**To support 1000+ channels**:
1. Upgrade to Convex Pro ($25/month) — 10 GB storage, 10M calls
2. Implement incremental refresh (only check uploads since last run)
3. Add channel priority tiers (refresh VIP channels more frequently)
4. Cache playlist metadata to reduce API calls

**To support 100k videos**:
1. Add pagination (virtual scrolling) to feed page
2. Archive old videos (move to cold storage after 6 months)
3. Add full-text search index (Algolia/Meilisearch)

---

## Security Architecture

### Threat Model

**Trusted Entities**:
- Convex (backend host)
- Cloudflare (frontend host)
- YouTube (data source)

**Untrusted Entities**:
- End users (no auth, anyone can access)
- External YouTube channels (titles/thumbnails may contain malicious content)

### Mitigations

| Threat | Mitigation |
|--------|-----------|
| **XSS via video titles** | HTML entity escaping (`esc()` function in app.js) |
| **API key exposure** | Stored in Convex env vars, never sent to frontend |
| **CSRF attacks** | Not applicable (no auth, no cookies, no state-changing GET requests) |
| **SQL injection** | Not applicable (NoSQL document store) |
| **DDoS** | Cloudflare provides DDoS protection for frontend |
| **Data exfiltration** | No private user data (public YouTube videos only) |
| **Unauthorized access** | None (intentionally public, single-user) |

### Future Security Enhancements

1. Add authentication (Clerk/Auth0)
2. Implement rate limiting (per-user request throttling)
3. Add CORS restrictions (lock API to specific domains)
4. Audit logs for all mutations
5. Content Security Policy (CSP) headers
6. Subresource Integrity (SRI) for CDN scripts

---

## Monitoring & Observability

### Current Monitoring

**Convex Dashboard**:
- Function call logs (real-time tail)
- Database I/O metrics
- Error rate graphs
- Cron job execution history

**Cloudflare Pages Dashboard**:
- Build status
- Deployment logs
- Bandwidth usage

**Browser Console**:
- Client-side errors
- Network request failures
- Execution time tracking

### Missing (Future)

- Application performance monitoring (APM)
- Error tracking (Sentry/Rollbar)
- User analytics (Plausible/PostHog)
- Uptime monitoring (UptimeRobot)
- Alert notifications (email/Slack)

---

## Technology Choices Rationale

| Choice | Rationale | Alternatives Considered |
|--------|-----------|------------------------|
| **Convex** | Serverless backend with zero config, reactive queries, built-in crons | Firebase (expensive), Supabase (more complex), PlanetScale (SQL overkill) |
| **Cloudflare Pages** | Free static hosting, global CDN, fast deploys | Vercel (vendor lock-in), Netlify (slower), GitHub Pages (no custom domain on free) |
| **Vanilla JS** | No build step, instant page loads, easy debugging | React (overkill), Vue (unnecessary), Svelte (adds complexity) |
| **Tailwind CDN** | No npm install, no build process, rapid prototyping | Custom CSS (tedious), Bootstrap (outdated aesthetic) |
| **YouTube Data API v3** | Official API, reliable, feature-rich | RSS only (unreliable), Scraping (fragile) |
| **No auth** | Simplifies architecture, appropriate for single-user | Auth0 (adds cost), Clerk (adds complexity) |

---

## Migration Path from Legacy (Flask + SQLite)

The original Flask app (`legacy_flask/`) was migrated to Convex + Cloudflare Pages in 2026. Key differences:

| Aspect | Legacy (Flask) | Current (Convex) |
|--------|---------------|------------------|
| **Backend Language** | Python | TypeScript |
| **Database** | SQLite (local file) | Convex (cloud NoSQL) |
| **Frontend** | Jinja2 templates | Static HTML + vanilla JS |
| **Deployment** | Single server (Railway/Heroku) | Serverless (Convex + Cloudflare) |
| **Crons** | APScheduler (in-process) | Convex scheduled functions |
| **API Integration** | Direct HTTP requests in routes | Convex actions |
| **State** | Server-side sessions | Stateless (URL params + localStorage) |

**No data migration needed** — Channels added fresh, videos re-fetched from YouTube.

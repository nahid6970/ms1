# 1. Project DNA (Permanent)

Flask/Python app with server-rendered Jinja templates, vanilla JavaScript, CSS, and JSON-backed catalogs. It manages a personal TV-show and movie library with watched state, file scans, metadata, discovery, and episode updates.

# 2. Latest Implementation

## 2027-01-01

- `app.py`: Added response caching for successful cached posters (immutable, one-year lifetime) and static assets (one-hour lifetime), while keeping dynamic responses non-cacheable. JSON reads now use a thread-safe in-memory cache keyed by file modification time and size; writes are atomic and refresh the cache, with backup fallback retained. Per-show and per-movie timestamps now use the same safe persistence path, and scheduled batch checks load timestamp data once per run. Poster downloads now return immediately and run in a bounded background pool, deduplicate in-flight URLs, and cool down failed URLs for one hour. Scheduler startup is guarded for imported deployments.
- `templates/agenda.html`, `static/agenda.js`, `static/style.css`: Reworked the Agenda header and filters into a grouped controls panel, added a live visible-item count and refresh loading state, and improved empty, title-type, and release-date presentation. Scheduled Run Now actions now show loading feedback.
- `templates/discover.html`, `static/discover.js`, `static/style.css`: Added animated loading skeletons and guided empty/error states to Discover, disabled Search while requests run, made poster loading lazy, and refined type/action colors. The discovery preset menu now closes with Escape.

- `static/script.js`, `static/style.css`: Refined TV episode and missing-episode action styling, moved inline presentation into reusable CSS classes, kept the Shows dropdown label intact when switching between normal/completed/archived views, and aligned the library search-clear control with its inline-flex layout. Clearing schedule run stats now leaves layout placeholders in place, copy and Sonarr reset actions use CSS success states, and clicking outside or pressing Escape closes the active modal (including random schedule options).

- `static/style.css`: Replaced the legacy styling with the Cinema Obsidian design system: dark Inter typography, reusable surface/border/accent tokens, glassy sticky navigation, compact search and toolbar controls, and consistent dropdown, button, modal, and motion styling across the app.

- `templates/index.html`, `templates/movies.html`, `static/script.js`, `static/style.css`: Added copy icons beside TV show and movie card titles; each copies its title and briefly shows copied feedback. The Episodes modal title copy button remains available too.

- `templates/index.html`, `templates/movies.html`, `static/script.js`, `static/movies.js`, `static/style.css`, `app.py`: Added random schedule controls in the TV episode and movie metadata windows. Continuing and ended TV shows can each be randomized at a selected weekly/monthly cadence. Movies awaiting digital release use a selected weekly/monthly cadence; digitally released movies are unscheduled. Random times use the configured Auto Schedule window.

- `templates/_settings_modal.html`, `static/script.js`, `app.py`: Added configurable Auto Schedule Start/End times. The Scheduled Episode Updates header action is now `RESCHEDULE`, which redistributes every active show across that time window, assigns Weekly weekdays and Monthly dates, and preserves `None` shows.
- `templates/discover.html`, `static/discover.js`, `static/style.css`: Discover search controls are sticky and use the neon UI. Non-search modes hide the query box; browse-mode controls shrink and center. The preset button now uses mode-specific icons plus a compact region label, with the mode text hidden.
- `templates/discover.html`, `static/discover.js`, `app.py`: Discovery region filters now include Korean, Chinese, Japanese Live Action, Cartoons / Animation, and Documentary / Reality. General animation excludes Japanese-original animation so Anime remains a separate filter.
- `templates/index.html`, `static/script.js`, `static/style.css`: Scheduled Episode Updates received the neon reference UI, compact header `SAVE` / `CLEAR` / `SORT` controls, default `Cadence` sorting (Daily → Weekly → Monthly → unscheduled), and aligned per-show action controls even when a row has no clear-stats button.
- `templates/index.html`, `static/script.js`, `static/style.css`, `app.py`: Scheduled Episode Updates modal now manages per-show `None` / `Daily` / `Weekly` / `Monthly` frequency choices in-row; bulk save preserves existing schedule values and auto-fills missing time/day/date values. Scheduling controls were removed from Edit Show, and editing show metadata no longer overwrites schedules. Edit Show now uses the neon reference styling with a vertical `SAVE` button.
- `static/style.css`: Increased `#editShowModal > div` max-width from 450px to 620px for a wider edit modal.
- `app.py`, `static/script.js`: Edit show save now live-updates the card in-place (title, cover image, status badge, rating stars, and `data-*` filter attributes) without a page reload; `edit_show` POST JSON response now returns updated show fields. Card patch extracted into reusable `patchShowCard(s)` helper.
- `static/style.css`: Show card hover buttons now have permanent per-button colors (sync/edit → blue `#3b82f6`, episodes-update → emerald, folder → amber, list → green, sonarr → cyan, delete → red); hover darkens each; overlay fades in on card hover, hidden by default. First two buttons (sync + episodes-update) are on the same row via `.hover-btn-row`.
- `app.py`, `static/script.js`, `templates/index.html`, `templates/_settings_modal.html`, `static/style.css`: Episode file-existence icons in episodes modal — `GET /api/episode_file_check/<show_id>` scans directory for video files; returns keys by scan mode (sxxexx/date/title); yellow folder icon (`#ffc83d`) shown after episode title for matched files; global "Episode File Icons" toggle in Settings; per-show "File Pattern" and "File Scan Mode" fields in Edit Show modal (`sxxexx` / `date` YYYY-MM-DD / `title`); `currentEpisodeFileSet` + `currentEpisodeFileScanMode` preserved across re-renders.
- `app.py`, `templates/index.html`, `static/script.js`: Fixed file sync duplicates — `scan_and_update_episodes` extracts `SxxExx` or `YYYY-MM-DD` (per `scan_mode`) from filenames, matches existing TVmaze episodes by `(season, episode)` or `air_date`, sets `has_file=True`/`file_name` instead of creating duplicates. Title-match fallback for non-standard shows.
- `app.py`, `static/script.js`: TVmaze episode refresh (`refreshEpisodesInModal`, `updateShowEpisodes`) now calls `patchShowCard` to live-update cover, status, and TMDb rating badge without reload. New `resolve_tmdb_for_show` helper auto-discovers `tmdb_id` via TVmaze `externals.thetvdb` → TMDb `/find` (then `imdb` fallback) for manually added shows; also refreshes `tmdb_rating` from TMDb `vote_average`; falls back to TVmaze `image.original` for cover when no TMDb available.
- `app.py`: `last_episode` sort now skips future-dated episodes — only episodes with `air_date` ≤ today are considered, preventing upcoming episodes from inflating a show's sort position.
- `templates/index.html`, `static/style.css`: Title and Year fields shown side by side in Edit Show modal via `.modal-form-row` / `.modal-form-col` flex layout.
- `app.py`: Scheduler overhauled — replaced same-day window check with `get_last_due_date()` helper that computes the most recent due date per frequency (daily/weekly/monthly); missed runs (PC was off) are caught up on next startup regardless of how much time has passed. Due shows are processed one-by-one with a 3-second stagger between API calls to avoid rate-limit bursts; each show is saved immediately after update so progress survives a mid-batch restart.
- `app.py`: TVmaze is now authoritative for TV-show lifecycle status during discovery adds and episode refreshes; TMDb remains available for show posters and ratings.
- `app.py`: Episode airtimes from TVmaze are converted from the timezone-aware `airstamp` to Bangladesh Standard Time (`Asia/Dhaka`) before storage/display; the UI continues formatting them as 12-hour AM/PM times.
- `app.py`: `last_episode` sort now uses `air_datetime` (UTC airstamp) converted to Bangladesh time as the primary sort key, with `air_date`+`airtime` and date-only as fallbacks. This fixes incorrect ordering caused by `air_date` being the US-local TVmaze date (which can be a day behind the Bangladesh date for late-night US shows like WWE SmackDown).
- `static/style.css`: Hidden Shows modal uses a fixed viewport-height, scrollable max-content grid that preserves 2:3 poster thumbnails; cards use square corners and omit the redundant `Ended` status label.
- `app.py`: The hourly whole-Sonarr-storage scan now hydrates newly discovered shows from TVmaze before attaching files, preventing raw filename episodes from duplicating TVmaze episodes.
- `app.py`: The hourly combined scan now runs the full storage scan after auto-adding folders on every interval run, matching the Scan Storage button consistently.
- `app.py`, `templates/_settings_modal.html`, `static/script.js`: Whole-storage scan interval is configurable in Settings from 1 to 10,080 minutes; it defaults to 60 minutes and applies immediately when saved.
- `app.py`: Saving the storage interval now explicitly schedules the next scan from the save time and prevents overlapping scan runs.
- `app.py`: Fixed Settings save failure by applying the scheduler interval and next-run time through their supported APScheduler APIs.

# 3. Critical Context

TMDb is metadata-only; imports do not call Sonarr/Radarr. Movie imports retain full TMDb `release_date`. TVmaze updates merge by season/episode, preserve watched/file fields, and refresh show poster/status. Per-show `episode_update_time` is local `HH:MM`; cadence supports daily, weekly weekday, or monthly day; blank disables it. APScheduler checks once per minute. The TMDb key is in `C:\@delta\db\5011_tv_show\settings.json`; requests are server-side. Stars are whole-number 1–5; original scores remain `tmdb_rating`.

- `app.py`, `templates/index.html`: Added "Next Episode" sort option — sorts shows by their next upcoming episode after the last released one (soonest first by default); shows with no upcoming episodes sort to the end. Uses the same UTC airstamp → Bangladesh datetime logic as the `last_episode` sort.
- `static/script.js`: `isReleasedAndUnwatched` now includes today's episodes in the red-highlight logic — episodes with `air_date < today` are always red; episodes with `air_date === today` are red only if their `airtime` has already passed (time-aware check).

# 4. Latest Changes

- `templates/agenda.html`, `static/agenda.js`: Added a persistent Yesterday date filter immediately before Today in Agenda. Yesterday, Today, and Afterwards can be selected together and match release dates using the browser's local calendar date; All Dates clears the date selection.

- `templates/_settings_modal.html`, `static/style.css`: Combined the completed-card tint toggle and color picker into a single Settings row.
- `app.py`, `templates/_settings_modal.html`, `templates/index.html`, `static/script.js`, `static/style.css`: Added a Settings color picker for the completed-show card tint and restored the dark text on the all-watched episode count badge.
- `app.py`, `templates/_settings_modal.html`, `templates/index.html`, `static/script.js`, `static/style.css`: Added a persisted Settings toggle for the completed-show card tint; enabled by default and applied immediately after saving.
- `static/style.css`: Added a subtle green overlay and inset glow across the poster for shows where every released episode is watched; it strengthens on hover.
- `app.py`, `static/script.js`: Released-episode counts now exclude episodes with no air date, so undated future episodes are preserved by retention without inflating watched/released totals.

- `static/style.css`: Reduced the Agenda Run Now button to a compact 24×26 icon-sized control.

- `static/agenda.js`, `static/style.css`: Restyled the Agenda Run Now action to match the existing compact schedule buttons, including the mini play SVG and matching hover/disabled states.

- `static/agenda.js`, `static/style.css`: Agenda Details now visibly shows the complete scheduled date/time beside the clock icon, with independent clock and continuing/ended/waiting tooltips instead of applying one tooltip to both icons.

- `app.py`, `static/agenda.js`, `static/style.css`: Replaced Agenda Details text such as next-update/continuing/waiting labels with compact clock, state, and completion icons with tooltips.

- `templates/agenda.html`, `static/agenda.js`, `static/style.css`: Removed the Agenda Type column. TV-show titles are now greenish and movie titles are bluish; TV/movie filtering remains available.

- `static/agenda.js`: Agenda scheduled/completed status icons now appear after each show or movie name.

- `static/agenda.js`: Moved the Agenda status icon to appear after each show or movie name.

- `templates/agenda.html`, `static/agenda.js`, `static/style.css`: Removed the Agenda Status column and moved its scheduled/completed icon beside each TV-show or movie title, matching the Scheduled Episode Updates visual pattern.

- `static/agenda.js`: Agenda Today and Afterwards are now independent multi-select filters, so both can be active together. All Agenda filters and search text persist in local storage across refreshes.

- `static/agenda.js`: Removed the `Episode:` and `Digital:` prefixes from Agenda’s `NEXT RELEASE` column.

- `templates/agenda.html`, `static/agenda.js`, `static/style.css`: Added Agenda header filters for All Dates, Today, Afterwards, and Skip Complete. Date filters use the Next Release column and combine with the existing type/status filters and search.

- `static/style.css`: Explicitly left-aligned Agenda show/movie titles.

- `templates/agenda.html`, `static/agenda.js`: Reordered the Agenda columns to Title, Type, Next Release, Task, Cadence, Status, Details, and Actions while retaining next-release sorting.

- `app.py`: Agenda items are now sorted ascending by the `NEXT RELEASE` column, with unavailable dates last and titles used as a tie-breaker.

- `app.py`, `templates/agenda.html`, `static/agenda.js`: Agenda’s first column now shows the next TV episode release date or the movie digital-release date. Scheduler timing remains shown in the Details column.

- `app.py`, `templates/agenda.html`, `static/agenda.js`, `static/style.css`, `templates/index.html`, `templates/movies.html`, `templates/discover.html`: Added a unified Agenda tab before Shows/Movies/Discover. It combines TV episode updates and movie metadata checks in a searchable, filterable table with date/time, type, task, cadence, status, details, and Run Now actions.

- `templates/movies.html`, `static/movies.js`: Added a read-only Category field to the Edit Movie modal, populated from stored TMDb-derived metadata.

- `app.py`, `templates/movies.html`, `static/style.css`: Movie TMDb metadata now derives and stores a category such as Hollywood, Bollywood, Anime, Korean, Chinese, Japanese Live Action, Tamil/Telugu, or International, and displays it as a movie-card badge.

- `static/movies.js`, `static/style.css`: Movie schedule rows now use green TV-show-style next-run timestamps and omit the `Checked` label from completed-check results.

- `static/movies.js`, `static/style.css`: Movie schedule next-run timestamps now use the TV-show green styling, and completed-check results no longer include the `Checked` label.

- `app.py`, `static/movies.js`, `static/style.css`: Scheduled Movie Metadata rows now display the next calculated run date/time for active Daily/Weekly/Monthly schedules.

- `app.py`, `templates/movies.html`, `static/movies.js`, `static/style.css`: Added Scheduled Movie Metadata. The Movies page now has a searchable modal with Daily/Weekly/Monthly/None cadence controls, reschedule and Run Now actions, timestamped results, and completed green digital-release dates. Scheduled checks stop automatically once TMDb supplies a digital release date.

- `templates/index.html`, `static/style.css`: Improved the Edit Show episode settings layout with wider equal columns, single-line labels, and shorter scan-mode help text.

- `templates/index.html`: Simplified the season-offset and retention labels to fit the side-by-side Edit Show fields and removed the explanatory text beneath them.

- `app.py`, `templates/index.html`, `static/script.js`: Added per-show `Keep Released Episodes` retention beside Filename Season Offset. Positive limits keep the newest released episodes, preserve future/undated episodes, prune on save and TVmaze refresh, and prevent storage scans from re-adding pruned raw episodes; `0` keeps all.

- `app.py`, `templates/index.html`, `static/script.js`: Added a per-show Filename Season Offset setting. File scanning and file-existence icons normalize offset filename seasons to TVmaze seasons, while the episode copy button outputs the offset season used by torrent naming.

- `static/style.css`: Fixed Scheduled Episode Updates search filtering by explicitly hiding nonmatching flex rows.

- `templates/index.html`, `static/script.js`, `static/style.css`: Scheduled Episode Updates now has a live show-name search box that filters rows without affecting their schedule controls.

- `app.py`, `templates/movies.html`, `static/style.css`: Digital release badges now use Bangladesh local time for date comparison: green for today/past releases and pink for future releases.

- `app.py`, `templates/movies.html`, `static/style.css`: Movie metadata now reads TMDb digital release dates (release type 4), stores the earliest available date, and displays it as a `Digital: YYYY-MM-DD` badge below the Watched/Unwatched badge.

- `templates/movies.html`, `static/style.css`, `app.py`: Movie cards now group Radarr, TMDb, and IMDb links in the right-side action row. IMDb IDs are retained from Radarr sync and TMDb metadata refresh, and the IMDb button is shown only when an exact IMDb ID is available.

- `static/script.js`: Scheduled episode run results now show elapsed time (`just now`, `5m`, `3h 22m`, `2d 3h 55m`) instead of a locale timestamp. Only nonzero newly added episode counts are shown; zero-result runs omit the counters.
- `app.py`: Volatile per-show fields (`episodes_updated_at`, `last_run_result`, `episode_update_last_run`) moved out of `data.json` into a separate `C:\@delta\db\5011_tv_show\timestamps.json` file (not git-tracked). Added `load_timestamps`, `save_timestamps`, `get_show_ts`, `set_show_ts` helpers. All scheduler, manual update, and schedule API routes updated to read/write from the timestamps file. Eliminates constant `git status` noise from the main data file.
- `static/script.js`: Fixed `#refreshOpenEpisodes` button staying as a checkmark permanently after a successful update — the `setTimeout` restore was gated on `btn.disabled` which was already `false` by then; now always restores after 1.4s.
- `templates/index.html`, `static/script.js`, `static/style.css`: Replaced the two episode sort `<select>` elements (`#episodeSortType`, `#episodeSortOrder`) with a single icon button that opens an Android-style two-section chip panel. "Sort by" section has Order/Name chips; "Direction" section has ASC ↑/DESC ↓ chips. Each group is independent — selecting one chip applies immediately without closing the panel; panel closes on outside click. Hidden `<select>` elements retained so existing `saveEpisodeSort` logic works unchanged. Button is icon-only (funnel/lines SVG), no text label.
- `app.py`, `templates/index.html`, `static/script.js`, `static/style.css`: Added "Hide future episodes" toggle button (eye-slash icon) to the left of the sort button in the episodes modal. State is persisted per-show in `data.json` via `hide_future_episodes` field and a `POST /api/show/<id>/hide_future_episodes` route. Button syncs on modal open and after episode refresh. Active state turns button blue. Filter applied inside `renderEpisodes` — hides episodes with `air_date > today`.
- `templates/index.html`, `static/script.js`, `static/style.css`: "Shows" nav link converted to a dropdown (▾) with two items — "Shows" (normal view) and "Shows ✅" (completed-only view). Clicking "Shows ✅" toggles `body.view-completed` — hides all non-`ended-completed` cards and shows `ended-completed` cards as full TV cards in the main grid (no modal). Nav button label updates to "Shows ✅ ▾" when in completed mode; `active-item` class (green highlight) moves between items accordingly. Dropdown styled with dark `#16202e` bg, `rgba` border, scale+fade animation (`transform-origin: top left`), small upward arrow via `::before`, and outside-click close.
- `app.py`, `templates/index.html`, `static/script.js`, `static/style.css`: Archive feature — archive button (box icon) added in episodes modal after hide-future-episodes button. Clicking it calls `POST /api/show/<id>/archive` which toggles `archived` bool in `data.json`. Archived shows get `.archived` CSS class on their card (hidden from main view by default). Shows dropdown gains an "Archived 📦" item that sets `body.view-archived` to show only archived cards. Switching between Shows/Shows ✅/Archived clears the other active view. Nav button label and `active-item` highlight update accordingly. Archive button state syncs on episodes modal open. Active state uses orange/amber (`#fb923c`) via `aria-pressed="true"` CSS selector.
- `static/script.js`: Search `filterShows` overhauled — normalizes both query and card title by stripping all punctuation (`/[^a-z0-9\s]/g`), splits query into individual words, and requires all words to match anywhere in the title+year (`words.every`). Fixes cases like `"dr stone"` not matching `"Dr. STONE"`. Matched cards are force-shown as `display:flex` even if archived/hidden/completed; clearing search restores CSS-driven visibility.

# 5. Pending Task

- `templates/discover.html`, `static/discover.js`: Added a Rating option to Discover sorting; results are ordered from highest TMDb rating to lowest.
- `templates/movies.html`: Preserved the selected Movies/Unwatched/Archived view when using movie sort links.
- `app.py`, `templates/movies.html`, `static/movies.js`, `static/style.css`: Added Movies, Unwatched, and Archived navigation views with a per-movie archive button and persistent archive API state.
- `static/movies.js`, `static/style.css`: Added Movies dropdown behavior and archive-button interaction styling for Movies, Unwatched, and Archived views.
- `static/agenda.js`: Documented that MOVIES PENDING keeps movies without a digital release date visible even when TODAY or AFTERWARDS is active.
- `static/agenda.js`: Restored MOVIES PENDING behavior so movies with no available digital release remain visible even when TODAY or AFTERWARDS is selected.
- `static/agenda.js`: Restored Agenda TODAY/AFTERWARDS fallback matching so pending movies use their scheduled metadata run time when no digital release date exists.
- `app.py`, `static/style.css`: Documented the refresh-stability fix: atomic JSON persistence with backup fallback prevents transient empty Shows pages, and the context menu remains hidden until opened.
- `app.py`, `static/style.css`: Fixed intermittent empty Shows pages after refresh by using atomic JSON writes with `.bak` fallback loading, and restored hidden/default styling for the right-click Edit/Delete context menu.
- `app.py`, `static/agenda.js`: Documented Agenda future TV episode handling: the nearest upcoming air time is shown first, then the next future episode is selected automatically after it passes.
- `app.py`, `static/agenda.js`, `static/style.css`: Agenda now includes TV shows with future episode air dates even when per-show update scheduling is disabled. Such rows show Not scheduled and omit the Run Now/cadence controls; UPCOMING remains limited to scheduled items.
- `static/style.css`: Updated Agenda Next Release dates/countdowns to clear yellow (`#fde047`).
- `static/style.css`: Changed Agenda Next Release dates/countdowns from green to amber-orange for clearer column distinction.
- `app.py`, `templates/_settings_modal.html`, `static/script.js`, `static/agenda.js`: Added a persisted Agenda Countdown toggle. When enabled, Next Release shows remaining time in compact month/day/hour/minute units instead of the exact date/time.
- `static/agenda.js`: Reordered ACTIONS icons so the clickable scheduled clock appears first, followed by status and cadence indicators.
- `templates/agenda.html`: Named the dedicated icon column ACTIONS.
- `templates/agenda.html`: Renamed the final Agenda column header from DETAILS to SCHEDULING.
- `static/style.css`: Restored the compact 16px transparent Run Now icon styling for the new dedicated icon column so it does not inherit the larger generic button appearance.
- `templates/agenda.html`, `static/agenda.js`, `static/style.css`: Added a dedicated icon column after Title and removed status/cadence/Run Now icons from the title cell.
- `static/style.css`: Normalized the Agenda title icon group height and SVG rendering so completion checks align with cadence and scheduled clock icons.
- `static/style.css`: Completed Agenda rows now reserve space for only their single completion icon, allowing longer movie names to remain visible; scheduled rows still reserve space for all three icons.
- `static/agenda.js`, `static/style.css`: Grouped the title-side status, cadence, and Run Now icons and prevented generic button rules from distorting the compact clock action.
- `static/agenda.js`, `static/style.css`: Moved the clickable scheduled clock action beside each title; Details now shows only the aligned scheduled date/time text.
- `static/agenda.js`, `static/style.css`: Moved Agenda status/cadence icons next to each title and left the Details column with only the clickable scheduled clock/date control, removing duplicate icons.
- `static/style.css`: Reduced the desktop Next Release column to 22% and expanded Details to 33% so unused timestamp-column space is available to the icon/details column.
- `static/style.css`: Removed the Agenda table’s forced 1000px minimum width and added narrow-screen sizing so unused space does not create a horizontal scrollbar.
- `static/agenda.js`: Reordered Agenda Details so status/cadence icons appear before the scheduled clock/date control.
- `templates/agenda.html`, `static/agenda.js`, `static/style.css`: Removed the Agenda Cadence column and added compact Daily, Weekly, Monthly, and Complete icons at the end of Details with hover labels.
- `static/style.css`: Reduced Agenda Cadence column width from 15% to 12% and expanded the Title column from 30% to 40% for longer show/movie names.
- `static/style.css`: Explicitly left-aligned every Agenda body column to match the Title column instead of inheriting the page’s centered text alignment.
- `static/style.css`: Restored the Agenda title cell to table-cell layout after flex styling caused the first column to collapse; title truncation now stays within the correctly sized column.
- `static/style.css`: Let Agenda title text fill the available first-column space before truncating, while reserving room for the completion/status icon.
- `static/style.css`: Prevented long Agenda titles from overflowing into the Next Release column; titles now truncate with an ellipsis while status icons remain visible.
- `static/style.css`: Fixed Agenda column sizing and moved row separators to the table rows so horizontal lines stay straight across every column.
- `app.py`, `static/agenda.js`: Corrected Agenda SKIP COMPLETE to use watch state: watched movies and ended TV shows whose entire episode list is checked are hidden, while digital-release metadata completion remains separate.
- `static/agenda.js`, `static/style.css`: Made the scheduled clock/date control itself the Run Now action and removed the separate play button.
- `templates/agenda.html`, `static/agenda.js`, `static/style.css`: Integrated each Run Now action into its scheduled date control and removed the separate rightmost action column.
- `static/agenda.js`: Made the header MOVIES PENDING filter toggle off when clicked again, returning the Agenda to ALL.
- `templates/agenda.html`: Removed the descriptive subtitle beneath the Agenda heading.
- `static/style.css`: Kept the Agenda header filters and Refresh button on one row at desktop widths; retained wrapping behavior for narrow/mobile layouts.
- `templates/agenda.html`, `static/agenda.js`: Added the persistent `MOVIES PENDING` filter beside the Agenda header date filters; it shows movie metadata entries that are not yet complete and still have a scheduled run.
- `templates/agenda.html`, `static/agenda.js`: Removed the redundant TASK column from the unified Agenda table and adjusted the loading row span.

- `static/agenda.js`, `static/style.css`: Replaced the agenda Run Now rectangle with a compact circular play icon, including a smaller filled SVG and accessible tooltip/label.

- Fix `data.json` corruption on power cut: replace `save_data` / `save_movies` / `save_settings` with atomic write (write to `.tmp`, rotate to `.bak`, then rename) and harden `load_data` to fall back to `.bak` automatically if main file is empty/corrupt.

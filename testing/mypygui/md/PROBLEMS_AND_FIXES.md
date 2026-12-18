# Problems & Fixes

## [2026-12-18] Vite assets and Electron blank window
**Problem:** Packaged window was blank/disappeared. **Cause:** Root-relative assets and an unretained BrowserWindow reference. **Fix:** Vite `base: './'`; retain window reference. **Files:** `vite.config.js`, `electron/main.cjs`.

## [2026-12-18] Bridge unavailable
**Problem:** UI loaded without the Gemini bridge. **Cause:** Vite and bridge health were treated as one service; port 8765 was occupied. **Fix:** Bridge moved to 18765 and startup checks each service independently. **Files:** `dev.js`, `server.js`, `src/main.jsx`.

## [2026-12-18] Mic stopped sending audio
**Problem:** Mic appeared active but Gemini stopped responding. **Cause:** Stale call to removed `setSpeaking` threw in the audio callback before sending PCM chunks. **Fix:** Removed stale call and rebuilt. **Files:** `src/main.jsx`.

## [2026-12-18] Borderless window
**Problem:** Native titlebar/edges conflicted with design. **Fix:** Electron `frame:false`, draggable React header, custom close IPC control and edge-to-edge layout. **Files:** `electron/main.cjs`, `electron/preload.cjs`, `src/main.jsx`, `src/style.css`.

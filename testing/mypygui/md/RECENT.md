# Recent Development Log

## [2026-12-18] Gemini Live desktop app and project docs
**What We Accomplished:** Electron-packaged Vite/React app; local Gemini bridge; MyPyGUI launcher; mic/transcript/audio UI; frameless window; custom controls; frequency-reactive mic indicator; reusable project docs.

**Files Modified:** `mypygui_qt.py`, `.gitignore`, `gemini-live-app/`, `md/`, root `recent.md`.

**Known Issues:** Verify Live API, model access, microphone, and playback on target device after audio changes.

*Next: Keep docs aligned with implementation; rebuild app after source changes.*

## [2026-12-19] Text mode, model selection, and Markdown
**What We Accomplished:** Added a Voice/Text switch. Text mode keeps Gemini Live speech transcription and uses the selected text model for written answers. Added text-model choices and Markdown rendering for formatted responses, tables, and separators.

**Files Modified:** `gemini-live-app/src/main.jsx`, `src/Markdown.jsx`, `src/style.css`, `server.js`, local config, and `md/FEATURES.md` / `md/AI_CONTEXT.md`.

**Build:** Run `npm run build:app` from `gemini-live-app/`; output is under `release/win-unpacked/`.


## [2026-12-19] Gemini CLI mode
**What We Accomplished:** Added a CLI mode that sends typed messages and Gemini Live transcripts through the local Gemini CLI failover proxy. Proxy settings are stored in the ignored local config.

**Files Modified:** `gemini-live-app/src/main.jsx`, `server.js`, `gemini_live_config.json`, and feature/context/UI docs.

**Build:** From `gemini-live-app/`, run `npm run build:app` after closing the packaged app.


## [2026-12-19] CLI continuity, tools, controls, and Live model selection
**What We Accomplished:** Added full CLI tool-loop execution from CLI mode, persistent CLI transcript continuation, separate Text/CLI/Live model selectors, project-folder selection, CLI notification and memory flags, visible CLI activity/errors, app-managed system-status/time tools, raw Markdown responses, mode persistence, and three microphone modes. Added UTF-8 output for Unicode CLI responses.

**Files Modified:** `gemini-live-app/src/`, `server.js`, `electron/main.cjs`, `electron/preload.cjs`, local ignored config, and `C:\@delta\ms1\tools\Gemini_CLI\gemini_cli.py`.

**Build:** `npm run build:app` from `gemini-live-app/`; successful builds output `release/win-unpacked/`.

## [2026-12-19] Markdown rendering, spacing, and UTF-8 UI fixes
**What We Accomplished:** Resolved literal `<br>` / `` `<br>` `` rendering in tables and lists via a `remarkBrTags` AST plugin (keeping raw HTML disabled and fenced code blocks untouched). Fixed excessive Markdown vertical spacing by resetting `white-space: normal` on `.markdown-content` and tuning compact margins (`h1`–`h6` at `18px 0 6px`, tables at `10px 0`, `p`/`ul`/`ol` at `0 0 6px`, `li` at `2px 0`). Fixed 12 mojibake UTF-8 strings in `src/main.jsx` (`✳`, `…`, `·`, `−`, `✓`).

**Files Modified:** `gemini-live-app/src/Markdown.jsx`, `gemini-live-app/src/style.css`, `gemini-live-app/src/main.jsx`, `md/gemini-live-markdown-rendering-issue.md`, `md/PROBLEMS_AND_FIXES.md`, `md/RECENT.md`.

**Build:** Rebuilt successfully with `npm run build:app` to `release/win-unpacked/Gemini Live.exe`.

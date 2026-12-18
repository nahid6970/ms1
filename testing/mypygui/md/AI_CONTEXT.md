# AI Project Context

## Project
Windows PyQt6 status-bar utility (`mypygui_qt.py`) plus a separate Gemini Live conversation desktop app built with Vite, React, and Electron.

## Architecture
- MyPyGUI Voice Input menu selects Gemini Live and launches `gemini-live-app/release/win-unpacked/Gemini Live.exe` when packaged.
- Electron opens the built React UI in a frameless, resizable window with a custom close button.
- React handles microphone capture, typed messages, shared transcript, audio playback, and live frequency bars.
- `gemini-live-app/server.js` is a local Node WebSocket bridge to Gemini Live. It reads the local `gemini_live_config.json` API key/model; the key is not sent in frontend source.
- Vite is for development. Packaged Electron loads `dist/index.html`.

## Invariants / gotchas
- Keep credentials out of Git and renderer code.
- Local bridge binds to `127.0.0.1:18765`; Vite uses `127.0.0.1:5173`. Check each service independently.
- Input audio is mono PCM 16 kHz. Keep the mic visualization based on live analyser data.
- Keep the `BrowserWindow` reference and Vite `base: './'` for packaged files.
- Frameless header is draggable; interactive controls must use `-webkit-app-region: no-drag`.
- Rebuild the executable after source changes; close it first if release files are locked.

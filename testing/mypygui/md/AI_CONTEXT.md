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

## Conversation behavior
- Voice mode uses Gemini Live for speech input and Live responses.
- Text mode still sends microphone audio to Gemini Live for transcription; transcripts and typed messages go to the selected text model, whose response is shown as text.
- CLI mode uses the same transcription and response model selection, but routes typed and recognized user messages through the local Gemini CLI failover proxy using `cli_proxy_url` / `cli_proxy_key` from the ignored local config.
- The text-model setting is saved in localStorage. Supported model IDs are listed in `md/FEATURES.md`; the bridge validates model IDs and reads the API key from local config.
- Markdown is rendered by `gemini-live-app/src/Markdown.jsx`; tables scroll horizontally in message bubbles and `---` becomes a horizontal rule. Keep model output escaped as React text/elements.

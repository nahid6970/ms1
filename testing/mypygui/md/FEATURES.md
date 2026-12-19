# Feature Specifications

## Gemini Live desktop conversation
**Status:** ✅ Implemented; API use requires valid local credentials, network, and a working microphone.

**Description:** Shared English/Bangla-capable conversation, live mic audio and model playback, text composer, transcript, frequency-reactive mic indicator, frameless resizable app window.

**Implementation:** React/Vite in `gemini-live-app/src/`; Electron host/preload in `electron/`; local Gemini API bridge in `server.js`.

**Usage:** Right-click MyPyGUI Voice Input → choose Gemini Live → click voice icon. App launches packaged `release/win-unpacked/Gemini Live.exe` when available. Mic starts when Live connects. Send typed messages with Enter or the send icon.

**Build:** From `gemini-live-app/`, run `npm install`, then `npm run build:app`. Output is `release/win-unpacked/`; distribute the entire folder.

**Dependencies:** Node.js/npm, React, Vite, Electron, `@google/genai`, `ws`, API key/model config, microphone permission.

## MyPyGUI status-bar utilities
**Status:** Existing project functionality. Main code is `mypygui_qt.py`; settings/config and long-form history are in the project root.

## Conversation modes and Markdown
- Header mode switch: **Voice** keeps Gemini Live speech input and spoken Live responses. **Text** keeps the Gemini Live mic/transcription active, then routes recognized speech or typed input to the configured text model for a written answer.
- Settings stores the selected text model in `localStorage` (`gemini-text-model`). Supported choices: `gemini-3.5-flash-lite`, `gemini-3.5-flash`, `gemini-3.1-flash-lite`, and `gemini-3.8-flash`.
- `gemini-live-app/server.js` handles `textModel` WebSocket messages with recent conversation history and the API key from `gemini_live_config.json`; model IDs are validated.
- `src/Markdown.jsx` renders headings, emphasis, lists, code, links, tables, and horizontal rules. Keep output as React elements; do not use `dangerouslySetInnerHTML`.


## Gemini CLI conversation mode
**Status:** Implemented; requires the local Gemini CLI failover proxy at `http://127.0.0.1:8765`.

**Description:** The header has Voice, Text, and CLI modes. CLI mode sends typed messages and Gemini Live speech transcripts through the local CLI proxy, so its encrypted account rotation and quota/rate-limit failover are used. Audio capture/transcription remains on the existing Gemini Live bridge.

**Configuration:** `gemini_live_config.json` may contain `cli_proxy_url` and `cli_proxy_key`; this file is ignored by Git. Keep the local proxy bound to loopback. CLI mode shares the saved response model selection with Text mode.

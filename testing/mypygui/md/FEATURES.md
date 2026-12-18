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

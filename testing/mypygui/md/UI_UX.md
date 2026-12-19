# UI/UX Design Notes

## Gemini Live window
**Layout:** Frameless resizable window, draggable title/header, custom close button, scrollable chat, compact composer with text input, icon send, and round mic control. Footer connection/help text was removed per user request.

**Theme:** Near-black green tint, dark green chat bubbles, green send/idle mic, red recording state. Segoe UI/system sans-serif with Bengali fallback.

**Interactions:** Header mode switch offers Voice, Text, and CLI. CLI sends typed messages and recognized speech through the local CLI failover proxy. Shared conversation; input language is handled naturally. Mic starts after Live connection. Frequency bars reflect live microphone spectrum. Typed messages send with Enter or icon. Streaming assistant text is merged into a bubble.

**Accessibility:** Labeled icon buttons and keyboard send. Keep controls outside the draggable region. Custom close uses Electron preload/IPC.

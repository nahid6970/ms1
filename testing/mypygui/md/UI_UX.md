# UI/UX Design Notes

## Gemini Live window
**Layout:** Frameless resizable window, draggable title/header, custom close button, scrollable chat, compact composer with text input, icon send, and round mic control. Footer connection/help text was removed per user request.

**Theme:** Near-black green tint, dark green chat bubbles, green send/idle mic, red recording state. Segoe UI/system sans-serif with Bengali fallback.

**Interactions:** Header mode switch offers Voice, Text, and CLI, remembers the last mode, and uses separate mode-specific model selectors. CLI uses a persistent CLI transcript and displays activity/errors. Settings expose the CLI project folder, notification and memory flags, and three microphone modes: Continuous, Pause after reply, and Wake with “Gemini.” Mic starts after bridge connection. Frequency bars reflect live microphone spectrum. Typed messages send with Enter or icon.

**Accessibility:** Labeled icon buttons and keyboard send. Keep controls outside the draggable region. Custom close uses Electron preload/IPC.


**CLI project folder control:** Settings shows the current folder with a compact folder icon button that opens the native directory picker.

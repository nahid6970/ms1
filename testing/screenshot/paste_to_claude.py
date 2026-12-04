"""Standalone helper: waits for Claude to open in Chrome and pastes clipboard."""
import ctypes
import time
import tempfile
from pathlib import Path

try:
    import win32gui, win32process

    log_file = Path(tempfile.gettempdir()) / "claude_paste_debug.txt"

    user32   = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32

    def enum_chrome_windows():
        result = []
        def _cb(hwnd, _):
            if win32gui.IsWindowVisible(hwnd):
                t = win32gui.GetWindowText(hwnd)
                if "google chrome" in t.lower():
                    result.append((hwnd, t))
        win32gui.EnumWindows(_cb, None)
        return result

    def ctrl_v_into(hwnd):
        """Focus hwnd and send Ctrl+V using AttachThreadInput + keybd_event."""
        win32gui.ShowWindow(hwnd, 9)      # SW_RESTORE
        win32gui.SetForegroundWindow(hwnd)
        time.sleep(0.8)

        our_tid    = kernel32.GetCurrentThreadId()
        target_tid, _ = win32process.GetWindowThreadProcessId(hwnd)
        attached   = user32.AttachThreadInput(our_tid, target_tid, True)

        user32.keybd_event(0x11, 0, 0, 0)   # Ctrl down
        user32.keybd_event(0x56, 0, 0, 0)   # V down
        user32.keybd_event(0x56, 0, 2, 0)   # V up  (KEYEVENTF_KEYUP = 2)
        user32.keybd_event(0x11, 0, 2, 0)   # Ctrl up

        if attached:
            user32.AttachThreadInput(our_tid, target_tid, False)

        fg = win32gui.GetForegroundWindow()
        return fg == hwnd

    with open(log_file, "w", encoding="utf-8") as f:
        f.write("paste_to_claude.py started\n")

    # Poll for up to 20 s waiting for a Chrome window titled with "claude"
    target_hwnd = None
    for i in range(40):
        time.sleep(0.5)
        wins = enum_chrome_windows()
        claude_wins = [(h, t) for h, t in wins if "claude" in t.lower()]
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(f"[{i}] claude_chrome={[t for _,t in claude_wins]} all_chrome={[t for _,t in wins]}\n")
        if claude_wins:
            target_hwnd = claude_wins[0][0]
            with open(log_file, "a", encoding="utf-8") as f:
                f.write(f"Found: hwnd={target_hwnd} title={claude_wins[0][1]}\n")
            break

    # Fall back to any Chrome window after timeout
    if target_hwnd is None:
        wins = enum_chrome_windows()
        if wins:
            target_hwnd = wins[0][0]
            with open(log_file, "a", encoding="utf-8") as f:
                f.write(f"Timeout: fell back to Chrome window: {wins[0][1]}\n")

    if target_hwnd is None:
        with open(log_file, "a", encoding="utf-8") as f:
            f.write("No Chrome window found, giving up\n")
    else:
        ok = ctrl_v_into(target_hwnd)
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(f"Paste done. Window was foreground: {ok}\n")

except Exception as exc:
    import traceback
    with open(Path(tempfile.gettempdir()) / "claude_paste_debug.txt", "a", encoding="utf-8") as f:
        f.write(f"ERROR: {exc}\n{traceback.format_exc()}")

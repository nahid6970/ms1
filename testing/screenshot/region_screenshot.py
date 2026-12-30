"""Fast PyQt6 region screenshot tool with lazy OCR integrations."""
from __future__ import annotations

# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "Pillow",
#     "PyQt6",
#     "pywin32",
#     "pytesseract",
#     "numpy",
#     "easyocr",
# ]
# ///

import importlib.util
import io, json, os, struct, subprocess, sys, tempfile, time
import shutil
from datetime import datetime
from pathlib import Path


# Keep this launcher self-contained so `python region_screenshot.py` works.
# Package names are declared explicitly because import names and PyPI names
# are not always the same (for example, PIL is provided by Pillow).
DEPENDENCIES = (
    ("PIL", "Pillow"),
    ("PyQt6", "PyQt6"),
    ("win32clipboard", "pywin32"),
    ("pytesseract", "pytesseract"),
    ("numpy", "numpy"),
    ("easyocr", "easyocr"),
)


def ensure_dependencies():
    missing = [
        package
        for module, package in DEPENDENCIES
        if importlib.util.find_spec(module) is None
    ]
    if not missing:
        return

    print("Missing dependencies detected:")
    for package in missing:
        print(f"  - {package}")
    uv = shutil.which("uv")
    if uv:
        command = [uv, "pip", "install", "--python", sys.executable, *missing]
        print(f"Installing with uv into: {sys.executable}")
    else:
        command = [sys.executable, "-m", "pip", "install", *missing]
        print(f"uv was not found; installing with pip into: {sys.executable}")
    subprocess.check_call(command)


ensure_dependencies()

from PIL import Image, ImageDraw, ImageGrab, ImageQt
from PyQt6.QtCore import QByteArray, QPoint, QRect, QSize, Qt, QThread, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygon
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import (QApplication, QDialog, QFileDialog, QFrame, QGraphicsDropShadowEffect,
    QGridLayout, QHBoxLayout, QLabel, QMessageBox, QPushButton, QScrollArea, QTextEdit,
    QToolButton, QVBoxLayout, QWidget, QInputDialog, QMenu, QStyle, QColorDialog)

# CYBERPUNK THEME PALETTE (THEME_GUIDE.md)
CP_BG="#050505"; CP_PANEL="#111111"; CP_YELLOW="#FCEE0A"; CP_CYAN="#00F0FF"; CP_RED="#FF003C"; CP_GREEN="#00ff21"; CP_ORANGE="#ff934b"; CP_DIM="#3a3a3a"; CP_TEXT="#E0E0E0"; CP_SUBTEXT="#808080"
UI_FONT="JetBrainsMono NFP"
BASE_DIR=Path(__file__).resolve().parent; CONFIG_FILE=BASE_DIR / "folders.json"; SETTINGS_FILE=BASE_DIR / "setting.json"
CLAUDE_CHAT_URL="https://claude.ai/new"
ACTION_LABELS={"BROWSER":"OPEN IN CHROME","CLAUDE":"OPEN IN CLAUDE","GOOGLE_IMG":"GOOGLE LENS","OCR":"EXTRACT TEXT"}
ACTION_GLYPHS={"BROWSER":"🌏","CLAUDE":"🤖","GOOGLE_IMG":"🔍","OCR":"📝"}

def load_settings():
    try:
        data=json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data,dict) else {}
    except (OSError,ValueError): return {}

def save_settings(settings):
    try: SETTINGS_FILE.write_text(json.dumps(settings,indent=2),encoding="utf-8")
    except OSError as exc: QMessageBox.critical(None,"Settings error",str(exc))

def svg_icon(svg):
    if not svg: return QIcon()
    renderer=QSvgRenderer(QByteArray(svg.encode("utf-8")))
    if not renderer.isValid(): return QIcon()
    pixmap=QPixmap(32,32); pixmap.fill(Qt.GlobalColor.transparent)
    painter=QPainter(pixmap); renderer.render(painter); painter.end()
    return QIcon(pixmap)

def load_folders():
    try:
        data=json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        if isinstance(data,list) and (not data or isinstance(data[0],str)): return [{"path":p,"color":CP_GREEN} for p in data]
        return data if isinstance(data,list) else []
    except (OSError,ValueError): return []

def save_folders(folders):
    try: CONFIG_FILE.write_text(json.dumps(folders,indent=4),encoding="utf-8")
    except OSError as exc: QMessageBox.critical(None,"Save error",str(exc))

def capture_screen():
    try: return ImageGrab.grab(all_screens=True,include_layered_windows=True)
    except TypeError: return ImageGrab.grab(all_screens=True)

def pil_to_pixmap(image): return QPixmap.fromImage(ImageQt.toqimage(image.convert("RGBA")))

def send_to_clipboard(image,text_path=None):
    """Copy both an image and a file item for editors and Windows Explorer."""
    try:
        import win32clipboard
        if text_path:
            file_path=Path(text_path)
        else:
            temp_dir=Path(tempfile.gettempdir())/"screenshot_temp"; temp_dir.mkdir(exist_ok=True)
            file_path=temp_dir/f"clipboard_{datetime.now():%Y%m%d_%H%M%S_%f}.png"; image.save(file_path)
        output=io.BytesIO(); image.convert("RGB").save(output,"BMP"); dib=output.getvalue()[14:]
        dropfiles=struct.pack("IiiII",20,0,0,0,1)+(str(file_path)+"\0\0").encode("utf-16le")
        win32clipboard.OpenClipboard()
        try:
            win32clipboard.EmptyClipboard()
            win32clipboard.SetClipboardData(win32clipboard.CF_DIB,dib)
            win32clipboard.SetClipboardData(win32clipboard.CF_HDROP,dropfiles)
            if text_path: win32clipboard.SetClipboardData(win32clipboard.CF_UNICODETEXT,str(file_path))
        finally: win32clipboard.CloseClipboard()
        return True
    except Exception:
        app=QApplication.instance()
        if not app: return False
        app.clipboard().setImage(ImageQt.toqimage(image.convert("RGBA")))
        if text_path: app.clipboard().setText(str(text_path))
        return True

def copy_image_for_browser(image):
    """Put a durable Windows bitmap on the clipboard before opening Chrome."""
    return send_to_clipboard(image)

def paste_image_into_browser():
    """Focus the Claude browser window and paste the clipboard screenshot.

    Uses SendInput instead of keybd_event so the keystrokes are attributed to
    the correct window and cannot accidentally fire Ctrl+W or close a tab.
    """
    log_file = Path(tempfile.gettempdir()) / "claude_paste_debug.txt"
    try:
        import ctypes, ctypes.wintypes
        import win32gui

        # Find a visible Chrome window (which should have Claude loaded)
        windows: list[tuple[int, str]] = []
        def collect(hwnd: int, _: object) -> None:
            if win32gui.IsWindowVisible(hwnd):
                title = win32gui.GetWindowText(hwnd)
                if "chrome" in title.lower():
                    windows.append((hwnd, title))
        win32gui.EnumWindows(collect, None)
        
        log_file.write_text(f"Found Chrome windows: {windows}\n", encoding="utf-8")
        
        if not windows:
            log_file.write_text("No Chrome window found\n", encoding="utf-8")
            return False

        # Pick the first Chrome window
        hwnd, title = windows[0]
        log_file.write_text(f"Using window {hwnd}: {title}\n", encoding="utf-8")
        
        win32gui.ShowWindow(hwnd, 5)       # SW_SHOW
        win32gui.SetForegroundWindow(hwnd)
        time.sleep(0.8)                    # let the window come to the front

        # Confirm the right window is now in the foreground
        fg = win32gui.GetForegroundWindow()
        fg_title = win32gui.GetWindowText(fg)
        log_file.write_text(f"Foreground window: {fg}: {fg_title}\n", encoding="utf-8")
        
        if "chrome" not in fg_title.lower():
            log_file.write_text("Chrome not in foreground\n", encoding="utf-8")
            return False

        # Build a SendInput sequence: Ctrl down, V down, V up, Ctrl up
        # Using SendInput avoids the race conditions keybd_event has.
        user32 = ctypes.windll.user32
        INPUT_KEYBOARD = 1
        KEYEVENTF_KEYUP = 0x0002

        class KEYBDINPUT(ctypes.Structure):
            _fields_ = [
                ("wVk",         ctypes.wintypes.WORD),
                ("wScan",       ctypes.wintypes.WORD),
                ("dwFlags",     ctypes.wintypes.DWORD),
                ("time",        ctypes.wintypes.DWORD),
                ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
            ]

        class INPUT(ctypes.Structure):
            class _I(ctypes.Union):
                _fields_ = [("ki", KEYBDINPUT)]
            _anonymous_ = ("_i",)
            _fields_ = [("type", ctypes.wintypes.DWORD), ("_i", _I)]

        def make_key(vk: int, flags: int = 0) -> INPUT:
            inp = INPUT()
            inp.type = INPUT_KEYBOARD
            inp.ki.wVk = vk
            inp.ki.dwFlags = flags
            return inp

        VK_CTRL = 0x11
        VK_V    = 0x56
        seq = (INPUT * 4)(
            make_key(VK_CTRL),
            make_key(VK_V),
            make_key(VK_V,    KEYEVENTF_KEYUP),
            make_key(VK_CTRL, KEYEVENTF_KEYUP),
        )
        result = user32.SendInput(4, seq, ctypes.sizeof(INPUT))
        log_file.write_text(f"SendInput result: {result}\n", encoding="utf-8")
        return True
    except Exception as exc:
        log_file.write_text(f"Exception: {exc}\n", encoding="utf-8")
        print(f"Could not paste screenshot into Claude: {exc}")
        return False

GLOBAL_QSS=f"""QMainWindow,QDialog{{background:{CP_BG};}} QWidget{{color:{CP_TEXT};font-family:'{UI_FONT}';font-size:10pt;}}
QPushButton,QToolButton{{background:{CP_DIM};border:1px solid {CP_DIM};color:white;padding:7px 12px;font-weight:bold;}}
QPushButton:hover,QToolButton:hover{{background:#2a2a2a;border-color:{CP_YELLOW};color:{CP_YELLOW};}} QPushButton:pressed,QToolButton:checked{{background:{CP_YELLOW};color:#000;}}
QTextEdit{{background:{CP_PANEL};color:{CP_CYAN};border:1px solid {CP_DIM};padding:5px;selection-background-color:{CP_CYAN};selection-color:#000;}}
QScrollArea{{background:transparent;border:none;}} QScrollBar:vertical{{background:{CP_BG};width:10px;}} QScrollBar::handle:vertical{{background:{CP_CYAN};min-height:20px;border-radius:5px;}} QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{{height:0;}}"""

CAPTURE_MODE_SVGS={
    "rect":'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="16" height="14" rx="2"/><path d="M19 15v6M16 18h6"/></svg>',
    "window":'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18"/><circle cx="6.5" cy="6.5" r="0.8" fill="{c}" stroke="none"/><circle cx="9.5" cy="6.5" r="0.8" fill="{c}" stroke="none"/></svg>',
    "fullscreen":'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9V5a1 1 0 0 1 1-1h4M15 4h4a1 1 0 0 1 1 1v4M20 15v4a1 1 0 0 1-1 1h-4M9 20H5a1 1 0 0 1-1-1v-4"/><rect x="8" y="8" width="8" height="8" rx="1"/></svg>',
    "freeform":'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M13 4c4.5 0 7 2.8 7 6.5 0 2.5-1.4 3.5-3.2 3.5-1.2 0-2 .6-2 1.8 0 2.3-1.8 4.2-5 4.2C6 20 3.5 17 3.5 12.5 3.5 7.2 7.5 4 13 4z"/></svg>',
    "close":'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{c}" stroke-width="2.2" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg>',
}

def get_virtual_screen_origin(image):
    """Return physical (x, y, w, h) of the Windows virtual screen."""
    try:
        import ctypes
        u=ctypes.windll.user32
        x,y,w,h=u.GetSystemMetrics(76),u.GetSystemMetrics(77),u.GetSystemMetrics(78),u.GetSystemMetrics(79)
        if w>0 and h>0: return (x,y,w,h)
    except Exception: pass
    return (0,0,image.width,image.height)

def enumerate_windows(image,origin,exclude_hwnd=None):
    """Collect visible, non-cloaked top-level window bounds in z-order (image coords)."""
    windows=[]
    try:
        import ctypes, ctypes.wintypes
        import win32gui
        dwmapi=ctypes.windll.dwmapi
        ox,oy=origin[0],origin[1]
        iw,ih=image.width,image.height
        skip_classes={"Progman","WorkerW","ApplicationFrameInputSinkWindow"}
        def _cb(hwnd,_):
            if exclude_hwnd and hwnd==exclude_hwnd: return
            if not win32gui.IsWindowVisible(hwnd) or win32gui.IsIconic(hwnd): return
            cls_name=win32gui.GetClassName(hwnd)
            if cls_name in skip_classes: return
            cloaked=ctypes.c_int(0)
            try:
                if dwmapi.DwmGetWindowAttribute(ctypes.wintypes.HWND(hwnd),ctypes.wintypes.DWORD(14),ctypes.byref(cloaked),ctypes.sizeof(cloaked))==0 and cloaked.value!=0:
                    return
            except Exception: pass
            rect=ctypes.wintypes.RECT()
            bounds=None
            try:
                if dwmapi.DwmGetWindowAttribute(ctypes.wintypes.HWND(hwnd),ctypes.wintypes.DWORD(9),ctypes.byref(rect),ctypes.sizeof(rect))==0:
                    bounds=(rect.left,rect.top,rect.right,rect.bottom)
            except Exception: pass
            if bounds is None:
                bounds=win32gui.GetWindowRect(hwnd)
            x1=max(0,bounds[0]-ox); y1=max(0,bounds[1]-oy)
            x2=min(iw,bounds[2]-ox); y2=min(ih,bounds[3]-oy)
            if x2-x1<20 or y2-y1<20: return
            title=win32gui.GetWindowText(hwnd).strip()
            windows.append({"hwnd":hwnd,"title":title or cls_name,"box":(x1,y1,x2,y2)})
        win32gui.EnumWindows(_cb,None)
    except Exception: pass
    return windows

class RegionSelector(QDialog):
    def __init__(self,image,windows=None):
        super().__init__(None,Qt.WindowType.FramelessWindowHint|Qt.WindowType.WindowStaysOnTopHint)
        self.image=image
        self.origin=get_virtual_screen_origin(image)
        self.windows=windows if windows is not None else enumerate_windows(image,self.origin)
        self.mode="rect"
        self.start=self.end=self.selection=None
        self.lasso_points=[]
        self.hover_window=None
        self.hover_monitor=None
        self.result_image=None
        self.pixmap=QPixmap()
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.CrossCursor)

        screens=QApplication.screens()
        self.virtual_rect=QRect()
        for s in screens: self.virtual_rect=self.virtual_rect.united(s.geometry())
        if self.virtual_rect.isEmpty():
            self.virtual_rect=QRect(0,0,image.width,image.height)
        self.monitors=[s.geometry().translated(-self.virtual_rect.topLeft()) for s in screens] or [QRect(0,0,self.virtual_rect.width(),self.virtual_rect.height())]
        primary=QApplication.primaryScreen()
        self.primary_local=primary.geometry().translated(-self.virtual_rect.topLeft()) if primary else QRect(0,0,self.virtual_rect.width(),self.virtual_rect.height())
        self.setGeometry(self.virtual_rect)

        self._build_toolbar()

    def _build_toolbar(self):
        self.toolbar=QFrame(self)
        self.toolbar.setObjectName("captureBar")
        self.toolbar.setAttribute(Qt.WidgetAttribute.WA_NoMousePropagation,True)
        self.toolbar.setCursor(Qt.CursorShape.ArrowCursor)
        self.toolbar.setStyleSheet(f"""
            QFrame#captureBar {{
                background: rgba(17, 17, 17, 238);
                border: 1px solid {CP_DIM};
                border-radius: 10px;
            }}
            QToolButton {{
                background: transparent;
                border: 1px solid transparent;
                border-radius: 7px;
                color: {CP_TEXT};
                font-family: '{UI_FONT}';
                font-size: 9pt;
                font-weight: bold;
                padding: 6px 10px;
            }}
            QToolButton:hover {{
                background: #252525;
                border-color: {CP_DIM};
                color: {CP_YELLOW};
            }}
            QToolButton:checked {{
                background: rgba(0, 240, 255, 36);
                border: 1px solid {CP_CYAN};
                color: {CP_CYAN};
            }}
            QToolButton#cancelBtn:hover {{
                background: rgba(255, 0, 60, 40);
                border-color: {CP_RED};
                color: {CP_RED};
            }}
        """)
        shadow=QGraphicsDropShadowEffect(self.toolbar)
        shadow.setBlurRadius(22); shadow.setOffset(0,6); shadow.setColor(QColor(0,0,0,180))
        self.toolbar.setGraphicsEffect(shadow)

        bar=QHBoxLayout(self.toolbar); bar.setContentsMargins(6,5,6,5); bar.setSpacing(4)
        self.mode_buttons={}
        for mode,label,tip in (
            ("rect","Rectangle","Rectangle snip (1 / R)"),
            ("window","Window","Window snip (2 / W)"),
            ("fullscreen","Full screen","Full screen snip (3 / F)"),
            ("freeform","Freeform","Freeform snip (4 / L)"),
        ):
            btn=QToolButton(self.toolbar)
            btn.setText(label); btn.setToolTip(tip)
            btn.setCheckable(True); btn.setAutoExclusive(True)
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            btn.setIconSize(QSize(17,17))
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setChecked(mode==self.mode)
            btn.clicked.connect(lambda checked=False,m=mode:self.set_mode(m))
            self.mode_buttons[mode]=btn
            bar.addWidget(btn)

        sep=QFrame(self.toolbar); sep.setFixedSize(1,22); sep.setStyleSheet(f"background:{CP_DIM};border:none;")
        bar.addWidget(sep)

        cancel=QToolButton(self.toolbar)
        cancel.setObjectName("cancelBtn")
        cancel.setToolTip("Cancel (Esc)")
        cancel.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        cancel.setIcon(svg_icon(CAPTURE_MODE_SVGS["close"].format(c=CP_TEXT)))
        cancel.setIconSize(QSize(16,16))
        cancel.setFixedSize(32,32)
        cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel.clicked.connect(self.reject)
        bar.addWidget(cancel)

        self._refresh_mode_icons()
        self.toolbar.adjustSize()
        self._position_toolbar()

    def _refresh_mode_icons(self):
        for mode,btn in self.mode_buttons.items():
            color=CP_CYAN if mode==self.mode else CP_TEXT
            btn.setIcon(svg_icon(CAPTURE_MODE_SVGS[mode].format(c=color)))

    def _position_toolbar(self):
        self.toolbar.adjustSize()
        x=self.primary_local.center().x()-self.toolbar.width()//2
        y=self.primary_local.top()+18
        self.toolbar.move(x,y)
        self.toolbar.raise_()

    def _refresh_pixmap(self):
        if self.width()>0 and self.height()>0:
            self.pixmap=pil_to_pixmap(self.image).scaled(self.size(),Qt.AspectRatioMode.IgnoreAspectRatio,Qt.TransformationMode.FastTransformation)

    def _widget_to_image(self,pt):
        if self.width()<=0 or self.height()<=0: return (0,0)
        ix=int(round(pt.x()*self.image.width/self.width()))
        iy=int(round(pt.y()*self.image.height/self.height()))
        return (max(0,min(self.image.width,ix)),max(0,min(self.image.height,iy)))

    def _widget_rect_to_image_box(self,r):
        x1,y1=self._widget_to_image(r.topLeft())
        x2,y2=self._widget_to_image(QPoint(r.right()+1,r.bottom()+1))
        return (min(x1,x2),min(y1,y2),max(x1,x2),max(y1,y2))

    def _image_box_to_widget_rect(self,box):
        if self.image.width<=0 or self.image.height<=0: return QRect()
        sx=self.width()/self.image.width; sy=self.height()/self.image.height
        x1=int(round(box[0]*sx)); y1=int(round(box[1]*sy))
        x2=int(round(box[2]*sx)); y2=int(round(box[3]*sy))
        return QRect(x1,y1,max(1,x2-x1),max(1,y2-y1))

    def _window_at(self,pos):
        ix,iy=self._widget_to_image(pos)
        for win in self.windows:
            x1,y1,x2,y2=win["box"]
            if x1<=ix<x2 and y1<=iy<y2: return win
        return None

    def _monitor_at(self,pos):
        for i,m in enumerate(self.monitors):
            if m.contains(pos): return (i,m)
        return (0,self.monitors[0]) if self.monitors else None

    def _draw_badge(self,p,text,anchor_rect):
        metrics=p.fontMetrics()
        tw=metrics.horizontalAdvance(text); th=metrics.height()
        bw=tw+16; bh=th+8
        bx=max(8,min(self.width()-bw-8,anchor_rect.left()+8))
        by=anchor_rect.top()-bh-6
        if by<8 or (QRect(bx,by,bw,bh).intersects(self.toolbar.geometry())):
            by=min(self.height()-bh-8,max(anchor_rect.top()+10,self.toolbar.geometry().bottom()+8 if QRect(bx,anchor_rect.top()+10,bw,bh).intersects(self.toolbar.geometry()) else anchor_rect.top()+10))
        badge=QRect(bx,by,bw,bh)
        p.setPen(QPen(QColor(CP_CYAN),1))
        p.setBrush(QColor(17,17,17,230))
        p.drawRoundedRect(badge,5,5)
        p.setPen(QPen(QColor(CP_YELLOW),1))
        p.drawText(badge,Qt.AlignmentFlag.AlignCenter,text)

    def set_mode(self,mode):
        if mode=="fullscreen" and len(self.monitors)<=1:
            self.selection=(0,0,self.image.width,self.image.height)
            self.result_image=self.image.copy()
            self.accept()
            return
        self.mode=mode
        self.start=self.end=None
        self.lasso_points=[]
        self.hover_window=None
        self.hover_monitor=None
        for m,btn in self.mode_buttons.items(): btn.setChecked(m==mode)
        self._refresh_mode_icons()
        cursor=Qt.CursorShape.CrossCursor if mode in ("rect","freeform") else Qt.CursorShape.PointingHandCursor
        self.setCursor(cursor)
        pos=self.mapFromGlobal(self.cursor().pos())
        if mode=="window": self.hover_window=self._window_at(pos)
        elif mode=="fullscreen": self.hover_monitor=self._monitor_at(pos)
        self.setFocus()
        self.update()

    def _finish_box(self,box):
        x1,y1,x2,y2=box
        x1=max(0,min(self.image.width-1,x1)); y1=max(0,min(self.image.height-1,y1))
        x2=max(x1+1,min(self.image.width,x2)); y2=max(y1+1,min(self.image.height,y2))
        self.selection=(x1,y1,x2,y2)
        self.result_image=self.image.crop(self.selection)
        self.accept()

    def _finish_freeform(self):
        if len(self.lasso_points)<3:
            self.lasso_points=[]; self.update(); return
        img_pts=[self._widget_to_image(pt) for pt in self.lasso_points]
        xs=[pt[0] for pt in img_pts]; ys=[pt[1] for pt in img_pts]
        x1,y1,x2,y2=min(xs),min(ys),max(xs)+1,max(ys)+1
        x1=max(0,x1); y1=max(0,y1); x2=min(self.image.width,x2); y2=min(self.image.height,y2)
        if x2-x1<=2 or y2-y1<=2:
            self.lasso_points=[]; self.update(); return
        crop=self.image.crop((x1,y1,x2,y2)).convert("RGBA")
        mask=Image.new("L",crop.size,0)
        shifted=[(px-x1,py-y1) for px,py in img_pts]
        ImageDraw.Draw(mask).polygon(shifted,fill=255)
        crop.putalpha(mask)
        self.selection=(x1,y1,x2,y2)
        self.result_image=crop
        self.accept()

    def showEvent(self,event):
        self.setGeometry(self.virtual_rect)
        self._refresh_pixmap()
        self._position_toolbar()
        super().showEvent(event)

    def resizeEvent(self,event):
        self._refresh_pixmap()
        self._position_toolbar()
        super().resizeEvent(event)

    def paintEvent(self,event):
        if self.pixmap.isNull(): return
        p=QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing,True)
        p.drawPixmap(0,0,self.pixmap)
        p.fillRect(self.rect(),QColor(0,0,0,105))

        if self.mode=="rect" and self.start and self.end:
            r=QRect(self.start,self.end).normalized()
            p.drawPixmap(r,self.pixmap,r)
            p.setPen(QPen(QColor(CP_CYAN),2)); p.drawRect(r)
            x1,y1,x2,y2=self._widget_rect_to_image_box(r)
            self._draw_badge(p,f"{x2-x1} x {y2-y1}",r)
        elif self.mode=="window" and self.hover_window:
            r=self._image_box_to_widget_rect(self.hover_window["box"])
            p.drawPixmap(r,self.pixmap,r)
            p.setPen(QPen(QColor(CP_CYAN),3)); p.drawRect(r.adjusted(1,1,-1,-1))
            bx1,by1,bx2,by2=self.hover_window["box"]
            title=self.hover_window["title"]
            if len(title)>40: title=title[:39]+"…"
            self._draw_badge(p,f"{title}  •  {bx2-bx1} x {by2-by1}",r)
        elif self.mode=="fullscreen" and self.hover_monitor:
            idx,r=self.hover_monitor
            p.drawPixmap(r,self.pixmap,r)
            p.setPen(QPen(QColor(CP_CYAN),3)); p.drawRect(r.adjusted(1,1,-1,-1))
            x1,y1,x2,y2=self._widget_rect_to_image_box(r)
            text=f"MONITOR {idx+1}  •  {x2-x1} x {y2-y1}  (Click to capture • A = All)"
            metrics=p.fontMetrics(); bw=metrics.horizontalAdvance(text)+28; bh=metrics.height()+16
            badge=QRect(r.center().x()-bw//2,r.center().y()-bh//2,bw,bh)
            p.setPen(QPen(QColor(CP_CYAN),1)); p.setBrush(QColor(17,17,17,230))
            p.drawRoundedRect(badge,8,8)
            p.setPen(QPen(QColor(CP_YELLOW),1)); p.drawText(badge,Qt.AlignmentFlag.AlignCenter,text)
        elif self.mode=="freeform" and len(self.lasso_points)>=2:
            path=QPainterPath(); path.addPolygon(QPolygon(self.lasso_points)); path.closeSubpath()
            p.save(); p.setClipPath(path); p.drawPixmap(0,0,self.pixmap); p.restore()
            pen=QPen(QColor(CP_CYAN),2,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen); p.drawPolyline(QPolygon(self.lasso_points))
            dash=QPen(QColor(CP_YELLOW),1.5,Qt.PenStyle.DashLine)
            p.setPen(dash); p.drawLine(self.lasso_points[-1],self.lasso_points[0])

    def mousePressEvent(self,e):
        pos=e.position().toPoint()
        if e.button()==Qt.MouseButton.RightButton:
            if self.mode=="rect" and self.start:
                self.start=self.end=None; self.update(); return
            if self.mode=="freeform" and self.lasso_points:
                self.lasso_points=[]; self.update(); return
            self.reject(); return
        if e.button()!=Qt.MouseButton.LeftButton: return
        if self.toolbar.geometry().contains(pos): return
        if self.mode=="rect":
            self.start=self.end=pos; self.update()
        elif self.mode=="window":
            win=self._window_at(pos)
            if win: self._finish_box(win["box"])
        elif self.mode=="fullscreen":
            mon=self._monitor_at(pos)
            if mon: self._finish_box(self._widget_rect_to_image_box(mon[1]))
        elif self.mode=="freeform":
            self.lasso_points=[pos]; self.update()

    def mouseMoveEvent(self,e):
        pos=e.position().toPoint()
        if self.mode=="rect" and self.start:
            self.end=pos; self.update()
        elif self.mode=="freeform" and self.lasso_points:
            if (pos-self.lasso_points[-1]).manhattanLength()>=2:
                self.lasso_points.append(pos); self.update()
        elif self.mode=="window":
            if self.toolbar.geometry().contains(pos): return
            win=self._window_at(pos)
            if win is not self.hover_window:
                self.hover_window=win; self.update()
        elif self.mode=="fullscreen":
            if self.toolbar.geometry().contains(pos): return
            mon=self._monitor_at(pos)
            if mon!=self.hover_monitor:
                self.hover_monitor=mon; self.update()

    def mouseReleaseEvent(self,e):
        if e.button()!=Qt.MouseButton.LeftButton: return
        if self.mode=="rect" and self.start and self.end:
            r=QRect(self.start,self.end).normalized()
            self.start=self.end=None
            if r.width()>2 and r.height()>2:
                self._finish_box(self._widget_rect_to_image_box(r))
            else:
                self.update()
        elif self.mode=="freeform" and self.lasso_points:
            self._finish_freeform()

    def keyPressEvent(self,e):
        k=e.key()
        if k==Qt.Key.Key_Escape: self.reject()
        elif k in (Qt.Key.Key_1,Qt.Key.Key_R): self.set_mode("rect")
        elif k in (Qt.Key.Key_2,Qt.Key.W): self.set_mode("window")
        elif k in (Qt.Key.Key_3,Qt.Key.Key_F): self.set_mode("fullscreen")
        elif k in (Qt.Key.Key_4,Qt.Key.Key_L): self.set_mode("freeform")
        elif self.mode=="fullscreen" and k in (Qt.Key.Key_A,Qt.Key.Key_Return,Qt.Key.Key_Enter):
            self._finish_box((0,0,self.image.width,self.image.height))

    @classmethod
    def select(cls,image):
        origin=get_virtual_screen_origin(image)
        windows=enumerate_windows(image,origin)
        d=cls(image,windows); d.show(); d.raise_(); d.activateWindow()
        if d.exec()==QDialog.DialogCode.Accepted:
            return d.result_image
        return None

class SettingsDialog(QDialog):
    def __init__(self,parent=None):
        super().__init__(parent); self.setWindowTitle("ACTION BUTTON ICONS"); self.resize(700,620); self.settings=load_settings(); layout=QVBoxLayout(self)
        layout.addWidget(QLabel("Paste SVG markup for each action button. Changes are saved in setting.json."))
        for key,label in ACTION_LABELS.items():
            group=QWidget(); group_layout=QVBoxLayout(group); group_layout.setContentsMargins(0,4,0,4)
            header=QHBoxLayout(); header.addWidget(QLabel(label)); header.addStretch()
            status=QLabel("Custom SVG" if self.settings.get("action_icons",{}).get(key) else "Default icon"); header.addWidget(status)
            reset=QPushButton("RESET"); reset.clicked.connect(lambda checked=False,k=key,s=status:self.clear_svg(k,self.editors[k],s)); header.addWidget(reset)
            group_layout.addLayout(header)
            editor=QTextEdit(); editor.setPlaceholderText('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">...</svg>'); editor.setFixedHeight(90)
            editor.setPlainText(self.settings.get("action_icons",{}).get(key,"")); self.editors=getattr(self,"editors",{}); self.editors[key]=editor; self.status_labels=getattr(self,"status_labels",{}); self.status_labels[key]=status
            editor.textChanged.connect(lambda k=key,e=editor,s=status:self.save_svg_code(k,e,s))
            group_layout.addWidget(editor); layout.addWidget(group)
        close=QPushButton("CLOSE"); close.clicked.connect(self.accept); layout.addWidget(close)
    def save_svg_code(self,key,editor,state):
        svg=editor.toPlainText().strip()
        icons=self.settings.setdefault("action_icons",{})
        if not svg:
            icons.pop(key,None); state.setText("Default icon"); save_settings(self.settings); return
        if not QSvgRenderer(QByteArray(svg.encode("utf-8"))).isValid():
            state.setText("Invalid SVG"); return
        icons[key]=svg; state.setText("Custom SVG"); save_settings(self.settings)
    def clear_svg(self,key,editor,state):
        editor.blockSignals(True); editor.clear(); editor.blockSignals(False)
        self.settings.setdefault("action_icons",{}).pop(key,None); save_settings(self.settings); state.setText("Default icon")

class FolderCardButton(QToolButton):
    def __init__(self,parent=None):
        super().__init__(parent); self.setProperty("cardHover",False)
    def _set_hover(self,value):
        self.setProperty("cardHover",value); self.style().unpolish(self); self.style().polish(self); self.update()
    def enterEvent(self,event):
        self._set_hover(True); super().enterEvent(event)
    def leaveEvent(self,event):
        self._set_hover(False); super().leaveEvent(event)

class FolderChooser(QDialog):
    def __init__(self,folders,image,parent=None):
        super().__init__(parent); self.folders=folders; self.image=image; self.choice=None; self.edit_mode=False; self.setWindowTitle("DESTINATION SELECTOR"); self.setWindowFlags(Qt.WindowType.FramelessWindowHint|Qt.WindowType.WindowStaysOnTopHint); self.setMinimumSize(760,420)
        root=QVBoxLayout(self); head=QHBoxLayout(); title=QLabel("DESTINATION SELECTOR"); title.setStyleSheet(f"color:{CP_GREEN};font-weight:bold;font-size:12pt;"); head.addWidget(title); head.addStretch(); temp=QPushButton("TEMP IMAGES"); temp.clicked.connect(self.open_temp_folder); head.addWidget(temp); settings=QPushButton("⚙ SETTINGS"); settings.clicked.connect(self.open_settings); head.addWidget(settings); restart=QPushButton("↺ RESTART"); restart.clicked.connect(self.restart); head.addWidget(restart); root.addLayout(head)
        action_label=QLabel("WHAT DO YOU WANT TO DO WITH THIS SCREENSHOT?"); action_label.setStyleSheet(f"color:{CP_YELLOW};font-weight:bold;"); root.addWidget(action_label)
        actions=QHBoxLayout(); self.action_buttons={}; self.action_default_texts={}
        for text,value,color in (("📋 COPY","CLIPBOARD",CP_CYAN),("💾 COPY + PATH","CLIPBOARD_PATH",CP_GREEN),("📁 MOVE TO FOLDER","MOVE_TO_FOLDER",CP_YELLOW),("🌏 OPEN IN CHROME","BROWSER",CP_ORANGE),("🤖 OPEN IN CLAUDE","CLAUDE","#d97757"),("🔍 GOOGLE LENS","GOOGLE_IMG","#4285f4"),("📝 EXTRACT TEXT","OCR","#e040fb")):
            b=QPushButton(text); b.setStyleSheet(f"QPushButton{{color:{color};}}")
            if value in ACTION_LABELS:
                b.setFixedSize(54,44); b.setToolTip(ACTION_LABELS[value])
                self.action_buttons[value]=b; self.action_default_texts[value]=ACTION_GLYPHS[value]; self.apply_action_icon(value,load_settings().get("action_icons",{}).get(value))
            if value=="MOVE_TO_FOLDER": b.clicked.connect(self.move_to_folder)
            elif value=="BROWSER": b.clicked.connect(self.open_browser)
            elif value=="CLAUDE": b.clicked.connect(self.open_claude)
            elif value=="GOOGLE_IMG": b.clicked.connect(self.google_images)
            else: b.clicked.connect(lambda checked=False,v=value:self.choose(v))
            actions.addWidget(b)
        root.addLayout(actions)
        folder_label=QLabel("DESTINATIONS"); folder_label.setStyleSheet(f"color:{CP_SUBTEXT};font-weight:bold;"); root.addWidget(folder_label)
        self.scroll=QScrollArea(); self.scroll.setWidgetResizable(True); self.host=QWidget(); self.grid=QGridLayout(self.host); self.grid.setSpacing(8); self.scroll.setWidget(self.host); root.addWidget(self.scroll); close=QPushButton("EXIT [ESC]"); close.clicked.connect(self.reject); root.addWidget(close,alignment=Qt.AlignmentFlag.AlignCenter); self.render()
    def keyPressEvent(self,e):
        if e.key()==Qt.Key.Key_Escape: self.reject()
    def open_settings(self):
        SettingsDialog(self).exec()
        icons=load_settings().get("action_icons",{})
        for key in self.action_buttons: self.apply_action_icon(key,icons.get(key))
    def apply_action_icon(self,key,svg):
        button=self.action_buttons[key]
        button.setIcon(svg_icon(svg))
        button.setIconSize(QSize(20,20))
        button.setText("" if svg else self.action_default_texts[key])
    def restart(self): os.execv(sys.executable,[sys.executable]+sys.argv)
    def open_temp_folder(self):
        folder=Path(tempfile.gettempdir())/"screenshot_temp"; folder.mkdir(exist_ok=True); os.startfile(str(folder))
    def toggle_edit(self): self.edit_mode=not self.edit_mode; self.edit_button.setText("EDIT: ON" if self.edit_mode else "EDIT: OFF"); self.render()
    def render(self):
        while self.grid.count():
            item=self.grid.takeAt(0)
            if item.widget(): item.widget().deleteLater()
        items=[(f.get("name") or os.path.basename(f["path"]) or f["path"],f.get("color",CP_GREEN),f.get("icon","▣"),f["path"]) for f in self.folders]
        for i,item in enumerate(items): self.add_card(i//4,i%4,*item)
        self.add_card(len(items)//4,len(items)%4,"ADD FOLDER",CP_SUBTEXT,"+","ADD")
    def add_card(self,row,col,label,color,icon,value):
        b=FolderCardButton(); b.setFixedSize(160,108); is_folder=value in [f["path"] for f in self.folders]
        b.setStyleSheet(f"QToolButton{{background:{CP_PANEL};border:none;border-radius:8px;}} QToolButton[cardHover=\"true\"]{{background:#1c1c1c;border:none;}} QToolButton:pressed{{background:#252525;border:none;}}")
        card_layout=QVBoxLayout(b); card_layout.setContentsMargins(4,0,4,0); card_layout.setSpacing(0)
        if value in [f["path"] for f in self.folders]:
            icon_pixmap=QApplication.style().standardIcon(QStyle.StandardPixmap.SP_DirIcon).pixmap(QSize(32,32))
            tinted=QPixmap(icon_pixmap.size()); tinted.fill(Qt.GlobalColor.transparent)
            icon_painter=QPainter(tinted); icon_painter.drawPixmap(0,0,icon_pixmap); icon_painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn); icon_painter.fillRect(tinted.rect(),QColor(color)); icon_painter.end()
            icon_label=QLabel(); icon_label.setPixmap(tinted)
        else:
            icon_label=QLabel(icon)
        icon_label.setFixedHeight(29); icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter); icon_label.setStyleSheet(f"color:{color};font-family:'{UI_FONT}';font-size:23pt;border:none;")
        name_color=color if is_folder else CP_TEXT
        name_label=QLabel(label.upper()[:16]); name_label.setFixedHeight(16); name_label.setAlignment(Qt.AlignmentFlag.AlignCenter); name_label.setStyleSheet(f"color:{name_color};font-family:'{UI_FONT}';font-size:9pt;border:none;")
        for child in (icon_label,name_label): child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        card_layout.addWidget(icon_label); card_layout.addWidget(name_label)
        if value=="ADD": b.clicked.connect(self.add_folder)
        elif self.edit_mode and value in [f["path"] for f in self.folders]: b.clicked.connect(lambda checked=False,v=value:self.edit_folder(v))
        elif value=="BROWSER": b.clicked.connect(self.open_browser)
        elif value=="GOOGLE_IMG": b.clicked.connect(self.google_images)
        else: b.clicked.connect(lambda checked=False,v=value:self.choose(v))
        if value in [f["path"] for f in self.folders]:
            b.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            b.customContextMenuRequested.connect(lambda pos,v=value,button=b: self.folder_menu(button.mapToGlobal(pos),v))
        self.grid.addWidget(b,row,col)
    def choose(self,value): self.choice=value; self.accept()
    def move_to_folder(self):
        folder=QFileDialog.getExistingDirectory(self,"Move Screenshot To")
        if folder:
            self.choice=folder; self.accept()
    def folder_menu(self,global_pos,path):
        menu=QMenu(self); menu.setMinimumWidth(150); menu.setStyleSheet(f"QMenu{{background:{CP_PANEL};color:{CP_TEXT};border:1px solid {CP_CYAN};font-family:'{UI_FONT}';font-size:10pt;padding:4px;}} QMenu::item{{padding:6px 18px;}} QMenu::item:selected{{background:{CP_CYAN};color:{CP_BG};}} QMenu::separator{{height:1px;background:{CP_DIM};margin:4px 8px;}}")
        rename=menu.addAction("Rename"); color=menu.addAction("Color"); menu.addSeparator(); remove=menu.addAction("Remove")
        action=menu.exec(global_pos)
        if action==rename: self.rename_folder(path)
        elif action==color: self.color_folder(path)
        elif action==remove: self.remove_folder(path)
    def folder_index(self,path): return next(i for i,f in enumerate(self.folders) if f["path"]==path)
    def rename_folder(self,path):
        i=self.folder_index(path); old=self.folders[i].get("name") or os.path.basename(path) or path
        name,ok=QInputDialog.getText(self,"Rename Folder Button","Displayed name:",text=old)
        if ok and name.strip(): self.folders[i]["name"]=name.strip(); save_folders(self.folders); self.render()
    def color_folder(self,path):
        i=self.folder_index(path); c=QColorDialog.getColor(QColor(self.folders[i].get("color",CP_GREEN)),self,"Choose Folder Color")
        if c.isValid(): self.folders[i]["color"]=c.name(); save_folders(self.folders); self.render()
    def icon_folder(self,path):
        i=self.folder_index(path); icon,ok=QInputDialog.getText(self,"Folder Icon","Enter an emoji or Unicode glyph:",text=self.folders[i].get("icon","▣"))
        if ok and icon.strip(): self.folders[i]["icon"]=icon.strip(); save_folders(self.folders); self.render()
    def remove_folder(self,path):
        i=self.folder_index(path)
        if QMessageBox.question(self,"Remove Folder Button","Remove this folder button?",QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No)==QMessageBox.StandardButton.Yes:
            self.folders.pop(i); save_folders(self.folders); self.render()
    def add_folder(self):
        path=QFileDialog.getExistingDirectory(self,"Select Folder to Add")
        if path:
            c=QColorDialog.getColor(QColor(CP_GREEN),self,"Choose Folder Color"); self.folders.append({"path":path,"color":c.name() if c.isValid() else CP_GREEN}); save_folders(self.folders); self.render()
    def edit_folder(self,path):
        i=next(i for i,f in enumerate(self.folders) if f["path"]==path)
        current=self.folders[i].get("icon","▣")
        icon,ok=QInputDialog.getText(self,"Folder Icon","Enter an emoji or Unicode glyph:",text=current)
        if ok and icon.strip(): self.folders[i]["icon"]=icon.strip()
        c=QColorDialog.getColor(QColor(self.folders[i].get("color",CP_GREEN)),self,"Choose Folder Color")
        if c.isValid(): self.folders[i]["color"]=c.name()
        if (ok and icon.strip()) or c.isValid(): save_folders(self.folders); self.render()
    def open_browser(self):
        f=Path(tempfile.gettempdir())/f"screenshot_{datetime.now():%Y%m%d_%H%M%S}.png"; self.image.save(f); subprocess.Popen(["cmd","/c","start","","chrome",str(f)]); self.accept()
    def open_claude(self):
        # Claude's chat page accepts pasted images. Leave the capture on the
        # clipboard, then open the requested chat so it can be pasted there.
        if not copy_image_for_browser(self.image):
            QMessageBox.warning(self,"Clipboard error","Could not copy the screenshot. Please try again.")
            return
        os.startfile(CLAUDE_CHAT_URL)
        self.choice = "CLAUDE"
        self.accept()
        # Launch the paste helper script in the background (pythonw = no console)
        paste_script = BASE_DIR / "paste_to_claude.py"
        pythonw = Path(sys.executable).with_name("pythonw.exe")
        subprocess.Popen([str(pythonw), str(paste_script)], 
                        creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0)
    def google_images(self):
        f=Path(tempfile.gettempdir())/"google_img_search.png"; self.image.save(f); copy_image_for_browser(self.image); self.accept(); subprocess.Popen(["cmd","/c","start","","chrome","https://lens.google.com/"])

class OCRWorker(QThread):
    done=pyqtSignal(str,str)
    def __init__(self,image,mode): super().__init__(); self.image=image; self.mode=mode
    def run(self):
        langs={"en":(["en"],"eng","ENGLISH"),"bn":(["bn"],"ben","BANGLA"),"mixed":(["bn","en"],"ben+eng","MIXED (EN/BN)")}[self.mode]
        try:
            import pytesseract
            text=pytesseract.image_to_string(self.image,lang=langs[1])
            if not text.strip(): raise RuntimeError("Tesseract returned no text")
        except Exception as tesseract_error:
            try:
                import numpy as np, easyocr
                if not hasattr(OCRWorker,"_readers"): OCRWorker._readers={}
                reader=OCRWorker._readers.get(tuple(langs[0]))
                if reader is None:
                    reader=easyocr.Reader(langs[0]); OCRWorker._readers[tuple(langs[0])]=reader
                text="\n".join(reader.readtext(np.array(self.image),detail=0))
            except Exception as easyocr_error:
                text=f"OCR failed. Tesseract: {tesseract_error}\nEasyOCR: {easyocr_error}"
        self.done.emit(langs[2],text)

class OCRDialog(QDialog):
    def __init__(self,image,parent=None):
        super().__init__(parent); self.setWindowTitle("OCR EXTRACTION"); self.resize(650,500); l=QVBoxLayout(self); self.title=QLabel("SELECT EXTRACTION MODE"); self.title.setStyleSheet("color:#e040fb;font-weight:bold;"); l.addWidget(self.title); row=QHBoxLayout()
        for text,mode in (("ENGLISH ONLY","en"),("BANGLA ONLY","bn"),("MIXED (EN + BN)","mixed")):
            b=QPushButton(text); b.clicked.connect(lambda checked=False,m=mode:self.start(image,m)); row.addWidget(b)
        l.addLayout(row); self.text=QTextEdit(); l.addWidget(self.text); self.worker=None
    def start(self,image,mode): self.title.setText("EXTRACTING... PLEASE WAIT"); self.worker=OCRWorker(image,mode); self.worker.done.connect(self.show_result); self.worker.start()
    def show_result(self,mode,text):
        self.title.setText(f"EXTRACTED TEXT ({mode})"); self.text.setPlainText(text); b=QPushButton("COPY TO CLIPBOARD"); b.clicked.connect(lambda:QApplication.clipboard().setText(self.text.toPlainText())); self.layout().addWidget(b)

def main():
    app=QApplication.instance() or QApplication(sys.argv)
    app.setStyleSheet(GLOBAL_QSS); app.setFont(QFont(UI_FONT,10))
    try:
        screen=capture_screen(); image=RegionSelector.select(screen)
        if image is None: return 0
        chooser=FolderChooser(load_folders(),image)
        chooser.show(); chooser.raise_(); chooser.activateWindow()
        if chooser.exec()!=QDialog.DialogCode.Accepted or not chooser.choice: return 0
        target=chooser.choice
        if target=="CLIPBOARD": send_to_clipboard(image)
        elif target=="CLAUDE": pass  # Clipboard and browser were handled by the chooser action.
        elif target=="CLIPBOARD_PATH":
            d=Path(tempfile.gettempdir())/"screenshot_temp"; d.mkdir(exist_ok=True); f=d/f"screenshot_{datetime.now():%Y%m%d_%H%M%S}.png"; image.save(f); send_to_clipboard(image,f)
        elif target=="OCR": OCRDialog(image).exec()
        else:
            folder=Path(target); folder.mkdir(parents=True,exist_ok=True); image.save(folder/f"screenshot_{datetime.now():%Y%m%d_%H%M%S}.png")
        return 0
    except Exception as exc:
        QMessageBox.critical(None,"Screenshot error",f"{type(exc).__name__}: {exc}")
        return 1

if __name__=="__main__": sys.exit(main())

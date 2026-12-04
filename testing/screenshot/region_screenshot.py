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

from PIL import ImageGrab, ImageQt
from PyQt6.QtCore import QByteArray, QPoint, QRect, QSize, Qt, QThread, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import (QApplication, QDialog, QFileDialog, QGridLayout, QHBoxLayout,
    QLabel, QMessageBox, QPushButton, QScrollArea, QTextEdit, QToolButton, QVBoxLayout,
    QWidget, QInputDialog, QMenu, QStyle,
    QColorDialog)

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

class RegionSelector(QDialog):
    def __init__(self,image):
        super().__init__(None,Qt.WindowType.FramelessWindowHint|Qt.WindowType.WindowStaysOnTopHint); self.image=image; self.start=self.end=self.selection=None; self.setCursor(Qt.CursorShape.CrossCursor); self.setWindowState(Qt.WindowState.WindowFullScreen); self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
    def showEvent(self,event): self.pixmap=pil_to_pixmap(self.image).scaled(self.size(),Qt.AspectRatioMode.IgnoreAspectRatio,Qt.TransformationMode.FastTransformation); super().showEvent(event)
    def paintEvent(self,event):
        p=QPainter(self); p.drawPixmap(0,0,self.pixmap); p.fillRect(self.rect(),QColor(0,0,0,85))
        if self.start and self.end:
            r=QRect(self.start,self.end).normalized(); p.drawPixmap(r,self.pixmap,r); p.setPen(QPen(QColor(CP_CYAN),2)); p.drawRect(r); p.setPen(QPen(QColor(CP_YELLOW),1)); p.drawText(r.topLeft()+QPoint(8,-8),f"{r.width()} x {r.height()}")
    def mousePressEvent(self,e):
        if e.button()==Qt.MouseButton.LeftButton: self.start=self.end=e.position().toPoint(); self.update()
    def mouseMoveEvent(self,e):
        if self.start: self.end=e.position().toPoint(); self.update()
    def mouseReleaseEvent(self,e):
        if self.start and self.end:
            r=QRect(self.start,self.end).normalized()
            if r.width()>2 and r.height()>2: self.selection=(r.left(),r.top(),r.right()+1,r.bottom()+1)
            self.accept()
    def keyPressEvent(self,e):
        if e.key()==Qt.Key.Key_Escape: self.reject()
    @classmethod
    def select(cls,image):
        d=cls(image); d.show(); d.raise_(); d.activateWindow(); return d.exec()==QDialog.DialogCode.Accepted and d.selection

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
        screen=capture_screen(); selection=RegionSelector.select(screen)
        if not selection: return 0
        x1,y1,x2,y2=selection; image=screen.crop((x1,y1,x2,y2)); chooser=FolderChooser(load_folders(),image)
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

#!/usr/bin/env python3
import sys
import json
import os
import ctypes
import subprocess
import shutil
import re

def normalize_path(path):
    if not path:
        return path
    if os.name != 'nt':
        # Convert backslashes to forward slashes
        path = path.replace('\\', '/')
        # Translate Windows user profile prefix to home directory
        user_home = os.path.expanduser('~')
        path = re.sub(r'^[a-zA-Z]:/Users/[^/]+', user_home, path)
        # Translate remaining drive letters to home or root
        path = re.sub(r'^[a-zA-Z]:/', user_home + '/', path)
        path = re.sub(r'^[a-zA-Z]:', user_home, path)
    else:
        path = os.path.normpath(path)
    return path

def get_item_fakes(item):
    """Return a list of destination (fake/link) paths for an item.
    Supports both legacy single 'fake' string and multi-destination 'fakes' list.
    """
    fakes = item.get("fakes")
    if isinstance(fakes, list):
        return [f for f in fakes if f]
    fake = item.get("fake", "")
    return [fake] if fake else []

from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
                             QLabel, QPushButton, QLineEdit, QGroupBox, QFormLayout, 
                             QDialog, QMessageBox, QScrollArea, QFrame, QComboBox, QSizePolicy, QFileDialog, QMenu, QCheckBox, QProgressBar)
from PyQt6.QtGui import QFont, QIcon, QColor, QCursor, QPainter, QPen, QPolygon
from PyQt6.QtCore import Qt, QSize, QPoint, QPointF

APP_DIR = os.path.dirname(os.path.abspath(__file__))
APP_ICON_FILE = os.path.join(APP_DIR, "icon.svg")

# ==========================================
# CYBERPUNK THEME PALETTE & STYLESHEET
# ==========================================
CP_BG = "#050505"           # Main Window Background
CP_PANEL = "#111111"        # Panel/Input Background
CP_YELLOW = "#FCEE0A"       # Accent: Yellow
CP_CYAN = "#00F0FF"         # Accent: Cyan
CP_RED = "#FF003C"          # Accent: Red
CP_GREEN = "#00ff21"        # Accent: Green
CP_ORANGE = "#ff934b"       # Accent: Orange
CP_DIM = "#3a3a3a"          # Dimmed/Borders/Inactive
CP_TEXT = "#E0E0E0"         # Primary Text
CP_SUBTEXT = "#808080"      # Secondary Text

# Global Stylesheet
STYLESHEET = f"""
    QMainWindow, QDialog {{
        background-color: {CP_BG};
    }}
    QWidget {{
        color: {CP_TEXT};
        font-family: 'Consolas';
        font-size: 10pt;
    }}
    
    /* INPUT FIELDS */
    QLineEdit, QSpinBox, QComboBox, QPlainTextEdit, QTextEdit {{
        background-color: {CP_PANEL};
        color: {CP_CYAN};
        border: 1px solid {CP_DIM};
        padding: 4px;
        selection-background-color: {CP_CYAN};
        selection-color: #000000;
        border-radius: 0px;
    }}
    QLineEdit:focus, QComboBox:focus {{
        border: 1px solid {CP_CYAN};
    }}
    
    /* BUTTONS */
    QPushButton {{
        background-color: {CP_DIM};
        border: 1px solid {CP_DIM};
        color: white;
        padding: 6px 12px;
        font-weight: bold;
        border-radius: 0px;
    }}
    QPushButton:hover {{
        background-color: #2a2a2a;
        border: 1px solid {CP_YELLOW};
        color: {CP_YELLOW};
    }}
    QPushButton:pressed {{
        background-color: {CP_YELLOW};
        color: black;
    }}
    
    /* GROUP BOX */
    QGroupBox {{
        border: 1px solid {CP_DIM};
        margin-top: 10px;
        padding-top: 10px;
        font-weight: bold;
        color: {CP_YELLOW};
    }}
    QGroupBox::title {{
        subcontrol-origin: margin;
        subcontrol-position: top left;
        padding: 0 5px;
    }}
    
    /* SCROLL AREA & SCROLLBARS */
    QScrollArea {{
        background: transparent;
        border: none;
    }}
    QScrollBar:vertical {{
        border: 1px solid #3a3a3a;
        background: #111111;
        width: 10px;
        margin: 0px;
    }}
    QScrollBar::handle:vertical {{
        background: #00F0FF;
        min-height: 20px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: #FCEE0A;
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        background: none;
        height: 0px;
    }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
        background: none;
    }}

    QScrollBar:horizontal {{
        border: 1px solid #3a3a3a;
        background: #111111;
        height: 10px;
        margin: 0px;
    }}
    QScrollBar::handle:horizontal {{
        background: #00F0FF;
        min-width: 20px;
    }}
    QScrollBar::handle:horizontal:hover {{
        background: #FCEE0A;
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        background: none;
        width: 0px;
    }}
    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
        background: none;
    }}
    
    /* MENU */
    QMenu {{
        background-color: {CP_PANEL};
        border: 1px solid {CP_DIM};
        color: {CP_TEXT};
    }}
    QMenu::item {{
        padding: 8px 25px;
    }}
    QMenu::item:selected {{
        background-color: {CP_DIM};
        color: {CP_YELLOW};
    }}
"""

# ==========================================
# HELPER CLASSES
# ==========================================

class SelectiveFileDialog(QDialog):
    """Dialog to select individual files from a target folder for symlink."""
    def __init__(self, parent, target_path, previously_selected=None, previously_excluded=None):
        super().__init__(parent)
        self.setWindowTitle("Select Files to Symlink")
        self.resize(800, 600)
        self.setModal(True)
        self.result_files = None  # Will hold list of selected relative paths

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        # Title
        title = QLabel("📋 Select Files to Symlink")
        title.setStyleSheet(f"font-size: 14pt; font-weight: bold; color: {CP_YELLOW};")
        layout.addWidget(title)

        # Folder info
        folder_lbl = QLabel(f"Scanning: {target_path}")
        folder_lbl.setStyleSheet(f"color: {CP_CYAN}; font-size: 9pt;")
        folder_lbl.setWordWrap(True)
        layout.addWidget(folder_lbl)

        # Search / filter
        filter_layout = QHBoxLayout()
        self.filter_entry = QLineEdit()
        self.filter_entry.setPlaceholderText("Filter files...")
        self.filter_entry.textChanged.connect(self._apply_filter)
        filter_layout.addWidget(self.filter_entry)

        select_all_btn = QPushButton("Select All")
        select_all_btn.setFixedWidth(100)
        select_all_btn.setStyleSheet(f"color: {CP_GREEN}; border-color: {CP_GREEN};")
        select_all_btn.clicked.connect(self._select_all)
        filter_layout.addWidget(select_all_btn)

        deselect_all_btn = QPushButton("Deselect All")
        deselect_all_btn.setFixedWidth(110)
        deselect_all_btn.setStyleSheet(f"color: {CP_RED}; border-color: {CP_RED};")
        deselect_all_btn.clicked.connect(self._deselect_all)
        filter_layout.addWidget(deselect_all_btn)

        layout.addLayout(filter_layout)

        # Count label
        self.count_lbl = QLabel("")
        self.count_lbl.setStyleSheet(f"color: {CP_SUBTEXT}; font-size: 9pt;")
        layout.addWidget(self.count_lbl)

        # Scroll area with checkboxes
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet(f"QScrollArea {{ border: 1px solid {CP_DIM}; background: {CP_BG}; }}")
        self.scroll_content = QWidget()
        self.scroll_vlayout = QVBoxLayout(self.scroll_content)
        self.scroll_vlayout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll_vlayout.setSpacing(2)
        self.scroll.setWidget(self.scroll_content)
        layout.addWidget(self.scroll)

        # Buttons
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)

        apply_btn = QPushButton("Apply Selection")
        apply_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {CP_DIM};
                border: 1px solid {CP_GREEN};
                color: {CP_GREEN};
            }}
            QPushButton:hover {{
                background-color: {CP_GREEN};
                color: black;
            }}
        """)
        apply_btn.clicked.connect(self._apply)

        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(apply_btn)
        layout.addLayout(btn_layout)

        # Scan files
        self.checkboxes = []      # list of (relative_path, QCheckBox) — files only
        self.folder_cbs = {}      # dir_rel_path -> QCheckBox
        self.folder_children = {} # dir_rel_path -> list of file QCheckBox refs
        self._updating_folders = False  # guard against recursive signals
        self._scan_files(target_path, previously_selected, previously_excluded)
        self._update_count()

    def _scan_files(self, target_path, previously_selected, previously_excluded):
        if not os.path.isdir(target_path):
            lbl = QLabel("⚠ Target path is not a valid directory.")
            lbl.setStyleSheet(f"color: {CP_RED};")
            self.scroll_vlayout.addWidget(lbl)
            return

        # Collect all files with their relative paths
        all_files = []
        all_dirs = set()
        for root, dirs, files in os.walk(target_path):
            rel_root = os.path.relpath(root, target_path)
            if rel_root != ".":
                # Add this dir and all parent dirs
                parts = rel_root.replace("\\", "/").split("/")
                for i in range(len(parts)):
                    all_dirs.add(os.path.join(*parts[:i+1]))
            for fname in files:
                full = os.path.join(root, fname)
                rel = os.path.relpath(full, target_path)
                all_files.append(rel)

        all_files.sort(key=lambda x: x.lower())

        if not all_files:
            lbl = QLabel("No files found in this directory.")
            lbl.setStyleSheet(f"color: {CP_SUBTEXT};")
            self.scroll_vlayout.addWidget(lbl)
            return

        # Build ordered list: for each directory, insert folder header then its files
        # Group files by their immediate parent directory
        # We'll output items in sorted order, inserting folder headers as we encounter new dirs

        # Determine file checked state helper
        def is_file_checked(rel):
            if previously_selected is not None:
                return rel in previously_selected
            elif previously_excluded is not None:
                return rel not in previously_excluded
            return True

        # Compute nesting depth for indentation
        def depth(rel_path):
            return rel_path.replace("\\", "/").count("/")

        # Track which folders we've already inserted
        inserted_dirs = set()

        # Sort dirs for ordered insertion
        sorted_dirs = sorted(all_dirs, key=lambda x: x.lower())

        # Style templates
        file_style = f"""
            QCheckBox {{
                color: {CP_TEXT};
                padding: 2px 5px;
                border: none;
            }}
            QCheckBox:hover {{
                color: {CP_CYAN};
            }}
            QCheckBox::indicator {{
                width: 14px;
                height: 14px;
                border: 1px solid {CP_DIM};
                background: {CP_PANEL};
            }}
            QCheckBox::indicator:checked {{
                background: {CP_CYAN};
                border-color: {CP_CYAN};
            }}
        """

        folder_style = f"""
            QCheckBox {{
                color: {CP_YELLOW};
                padding: 4px 5px;
                border: none;
                font-weight: bold;
            }}
            QCheckBox:hover {{
                color: #FFFFFF;
            }}
            QCheckBox::indicator {{
                width: 16px;
                height: 16px;
                border: 1px solid {CP_DIM};
                background: {CP_PANEL};
            }}
            QCheckBox::indicator:checked {{
                background: {CP_YELLOW};
                border-color: {CP_YELLOW};
            }}
        """

        # Initialize folder_children for all dirs
        for d in all_dirs:
            self.folder_children[d] = []

        # Process files in order, inserting folder headers as needed
        for rel in all_files:
            parent = os.path.dirname(rel)

            # Insert any parent folder checkboxes we haven't yet
            if parent and parent != ".":
                parts = parent.replace("\\", "/").split("/")
                for i in range(len(parts)):
                    ancestor = os.path.join(*parts[:i+1])
                    if ancestor not in inserted_dirs:
                        inserted_dirs.add(ancestor)
                        d = depth(ancestor)
                        indent = d * 20
                        folder_cb = QCheckBox(f"📁 {ancestor}")
                        folder_cb.setStyleSheet(folder_style)
                        folder_cb.setChecked(True)  # default, will update after files added

                        # Wrap in a widget for indentation
                        wrapper = QWidget()
                        wrapper_layout = QHBoxLayout(wrapper)
                        wrapper_layout.setContentsMargins(indent, 0, 0, 0)
                        wrapper_layout.addWidget(folder_cb)
                        wrapper.setStyleSheet("border: none;")

                        self.scroll_vlayout.addWidget(wrapper)
                        self.folder_cbs[ancestor] = folder_cb
                        folder_cb.stateChanged.connect(
                            lambda state, dir_key=ancestor: self._on_folder_toggled(dir_key, state)
                        )

            # Create file checkbox
            file_depth = depth(rel)
            indent = file_depth * 20
            fname_only = os.path.basename(rel)
            cb = QCheckBox(f"  {fname_only}")
            cb.setStyleSheet(file_style)
            cb.setChecked(is_file_checked(rel))
            cb.setProperty("rel_path", rel)

            wrapper = QWidget()
            wrapper_layout = QHBoxLayout(wrapper)
            wrapper_layout.setContentsMargins(indent, 0, 0, 0)
            wrapper_layout.addWidget(cb)
            wrapper.setStyleSheet("border: none;")

            cb.stateChanged.connect(self._update_count)
            cb.stateChanged.connect(lambda state, file_rel=rel: self._on_file_toggled(file_rel))
            self.scroll_vlayout.addWidget(wrapper)
            self.checkboxes.append((rel, cb))

            # Register file under its parent folder and all ancestor folders
            if parent and parent != ".":
                parts = parent.replace("\\", "/").split("/")
                for i in range(len(parts)):
                    ancestor = os.path.join(*parts[:i+1])
                    if ancestor in self.folder_children:
                        self.folder_children[ancestor].append(cb)

        # Also handle root-level files (no parent dir) — they don't need folder headers
        # They're already added above with indent=0

        # Update folder checked states based on their children
        self._sync_all_folder_states()

    def _on_folder_toggled(self, dir_key, state):
        """When a folder checkbox is toggled, toggle all its child files."""
        if self._updating_folders:
            return
        self._updating_folders = True
        checked = state == 2  # Qt.CheckState.Checked
        children = self.folder_children.get(dir_key, [])
        for cb in children:
            cb.setChecked(checked)

        # Also toggle sub-folder checkboxes
        for fdir, fcb in self.folder_cbs.items():
            if fdir != dir_key and fdir.startswith(dir_key + os.sep):
                fcb.setChecked(checked)

        self._updating_folders = False
        self._update_count()

    def _on_file_toggled(self, file_rel):
        """When a file is toggled, update parent folder checkbox state."""
        if self._updating_folders:
            return
        self._updating_folders = True
        self._sync_all_folder_states()
        self._updating_folders = False

    def _sync_all_folder_states(self):
        """Sync folder checkbox states based on their children."""
        # Process deepest folders first
        sorted_dirs = sorted(self.folder_cbs.keys(), key=lambda x: x.count(os.sep), reverse=True)
        for dir_key in sorted_dirs:
            children = self.folder_children.get(dir_key, [])
            if not children:
                continue
            all_checked = all(cb.isChecked() for cb in children)
            none_checked = not any(cb.isChecked() for cb in children)
            folder_cb = self.folder_cbs[dir_key]
            folder_cb.blockSignals(True)
            folder_cb.setChecked(all_checked)
            folder_cb.blockSignals(False)

    def _apply_filter(self, text):
        text = text.lower()
        # Show/hide file checkboxes and their wrappers
        visible_dirs = set()
        for rel, cb in self.checkboxes:
            matches = text in rel.lower()
            cb.parentWidget().setVisible(matches)
            if matches:
                # Mark all ancestor dirs as visible
                parent = os.path.dirname(rel)
                if parent and parent != ".":
                    parts = parent.replace("\\", "/").split("/")
                    for i in range(len(parts)):
                        visible_dirs.add(os.path.join(*parts[:i+1]))

        # Show/hide folder checkboxes
        for dir_key, fcb in self.folder_cbs.items():
            if not text:
                fcb.parentWidget().setVisible(True)
            else:
                fcb.parentWidget().setVisible(dir_key in visible_dirs or text in dir_key.lower())

    def _select_all(self):
        for rel, cb in self.checkboxes:
            if cb.parentWidget().isVisible():
                cb.setChecked(True)
        self._sync_all_folder_states()

    def _deselect_all(self):
        for rel, cb in self.checkboxes:
            if cb.parentWidget().isVisible():
                cb.setChecked(False)
        self._sync_all_folder_states()

    def _update_count(self):
        total = len(self.checkboxes)
        selected = sum(1 for _, cb in self.checkboxes if cb.isChecked())
        self.count_lbl.setText(f"{selected} / {total} files selected")

    def _apply(self):
        self.result_files = [rel for rel, cb in self.checkboxes if cb.isChecked()]
        self.accept()


class DragHandleButton(QPushButton):
    """Drag handle with a crisp painted 6-dot grip icon for reordering destination rows."""
    def __init__(self, item_row, row_widget):
        super().__init__("")
        self.item_row = item_row
        self.row_widget = row_widget
        self._dragging = False
        self._hovered = False
        self.setFixedSize(22, 28)
        self.setToolTip("Drag to reorder")
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {CP_PANEL};
                border: 1px solid #3d2849;
                padding: 0px;
            }}
            QPushButton:hover {{
                background-color: #2b1d33;
                border-color: #9b59b6;
            }}
            QPushButton:disabled {{
                border-color: #252525;
                background-color: transparent;
            }}
        """)

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        if not self.isEnabled():
            dot_color = QColor("#3a3a3a")
        elif self._dragging:
            dot_color = QColor(CP_YELLOW)
        elif self._hovered:
            dot_color = QColor("#e2c4f5")
        else:
            dot_color = QColor("#8b689f")

        painter.setBrush(dot_color)
        painter.setPen(Qt.PenStyle.NoPen)

        cx = self.width() / 2.0
        cy = self.height() / 2.0
        r = 1.4
        dx = 3.0
        dy = 4.6

        for col_off in (-dx, dx):
            for row_off in (-dy, 0.0, dy):
                painter.drawEllipse(QPointF(cx + col_off, cy + row_off), r, r)

        painter.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.isEnabled():
            self._dragging = True
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.grabMouse()
            self.item_row._start_drag(self.row_widget)
            self.update()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._dragging:
            self.item_row._update_drag(event.globalPosition().toPoint())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._dragging and event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False
            self.releaseMouse()
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            self.item_row._end_drag()
            self.update()
            event.accept()
            return
        super().mouseReleaseEvent(event)


class ItemRow(QFrame):
    def __init__(self, parent=None, link_type="folder", target="", fake="", fakes=None, selected_files=None, excluded_files=None):
        super().__init__(parent)
        self.selected_files = selected_files  # list of relative paths or None
        self.excluded_files = excluded_files  # list of excluded relative paths or None
        self.dest_rows = []  # list of (row_widget, line_edit, rm_btn, drag_btn)
        self._dragged_row_widget = None

        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)

        # Card styling so grouped source -> multiple links read as one unit
        self.setObjectName("ItemCard")
        self.setStyleSheet(f"""
            QFrame#ItemCard {{
                background-color: #0d0d0d;
                border: 1px solid #2b2b2b;
            }}
        """)

        # Resolve initial list of destination paths
        if fakes is not None and isinstance(fakes, list):
            initial_fakes = list(fakes) if fakes else [""]
        else:
            initial_fakes = [fake] if fake else [""]

        self.main_vlayout = QVBoxLayout(self)
        self.main_vlayout.setContentsMargins(12, 10, 12, 10)
        self.main_vlayout.setSpacing(6)

        # ── TOP ROW: Full-width Source ──
        self.source_box = QWidget()
        self.source_box.setStyleSheet("border: none; background: transparent;")
        source_hlayout = QHBoxLayout(self.source_box)
        source_hlayout.setContentsMargins(0, 0, 0, 0)
        source_hlayout.setSpacing(6)

        self.type_combo = QComboBox()
        self.type_combo.addItems(["folder", "file", "selective"])
        self.type_combo.setCurrentText(link_type)
        self.type_combo.setFixedWidth(96)
        self.type_combo.setFixedHeight(28)
        self.type_combo.currentTextChanged.connect(self.update_combo_style)
        self.type_combo.currentTextChanged.connect(self._on_type_changed)

        self.target_entry = QLineEdit(target)
        self.target_entry.setPlaceholderText("Source / Target Path")
        self.target_entry.setFixedHeight(28)
        self.target_entry.setStyleSheet(f"""
            QLineEdit {{
                background-color: {CP_PANEL};
                color: {CP_CYAN};
                border: 1px solid #2b4f60;
                padding: 4px 8px;
            }}
            QLineEdit:focus {{
                border: 1px solid {CP_CYAN};
            }}
        """)

        target_btn = QPushButton("📂")
        target_btn.setFixedSize(30, 28)
        target_btn.setToolTip("Browse Source Path")
        target_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {CP_DIM};
                border: 1px solid {CP_DIM};
                color: white;
                font-size: 10pt;
                padding: 0px;
            }}
            QPushButton:hover {{
                border: 1px solid {CP_CYAN};
                color: {CP_CYAN};
            }}
        """)
        target_btn.clicked.connect(self.browse_target)

        # Selective files button (shown inline on source row when type == "selective")
        self.select_files_btn = QPushButton("📋 Select")
        self.select_files_btn.setFixedHeight(28)
        self.select_files_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {CP_PANEL};
                border: 1px solid {CP_CYAN};
                color: {CP_CYAN};
                font-size: 8.5pt;
                padding: 0px 10px;
            }}
            QPushButton:hover {{
                background-color: {CP_CYAN};
                color: black;
            }}
        """)
        self.select_files_btn.clicked.connect(self.open_selective_dialog)
        self.select_files_btn.setVisible(link_type == "selective")

        self.remove_btn = QPushButton("✕")
        self.remove_btn.setFixedSize(28, 28)
        self.remove_btn.setToolTip("Remove entire item")
        self.remove_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: #1c1013;
                border: 1px solid {CP_RED};
                color: {CP_RED};
                font-size: 10pt;
                font-weight: bold;
                padding: 0px;
            }}
            QPushButton:hover {{
                background-color: {CP_RED};
                color: white;
            }}
        """)

        source_hlayout.addWidget(self.type_combo)
        source_hlayout.addWidget(self.target_entry, stretch=1)
        source_hlayout.addWidget(target_btn)
        source_hlayout.addWidget(self.select_files_btn)
        source_hlayout.addWidget(self.remove_btn)
        self.main_vlayout.addWidget(self.source_box)

        # ── BELOW: Indented stack of full-width destination links with tree trunk ──
        self.tree_indent = 42  # room for vertical trunk + horizontal branch + arrowhead
        self.dests_container = QWidget()
        self.dests_container.setStyleSheet("border: none; background: transparent;")
        self.dests_layout = QVBoxLayout(self.dests_container)
        self.dests_layout.setContentsMargins(self.tree_indent, 2, 0, 0)
        self.dests_layout.setSpacing(6)
        self.main_vlayout.addWidget(self.dests_container)

        # Footer row aligned directly under destination inputs
        footer_row = QHBoxLayout()
        footer_row.setContentsMargins(self.tree_indent, 2, 0, 0)
        footer_row.setSpacing(8)

        self.add_fake_btn = QPushButton("+ Add Link")
        self.add_fake_btn.setFixedHeight(22)
        self.add_fake_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.add_fake_btn.setToolTip("Add another link destination for this same source")
        self.add_fake_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                border: 1px dashed #6c4680;
                color: #b78fd0;
                font-size: 8.5pt;
                font-weight: bold;
                padding: 0px 10px;
            }}
            QPushButton:hover {{
                background-color: #2b1d33;
                border: 1px solid #9b59b6;
                color: #e2c4f5;
            }}
        """)
        self.add_fake_btn.clicked.connect(lambda: self.add_dest_row(""))

        self.count_badge = QLabel("")
        self.count_badge.setStyleSheet("color: #8b689f; font-size: 8pt; border: none;")

        footer_row.addWidget(self.add_fake_btn)
        footer_row.addWidget(self.count_badge)
        footer_row.addStretch(1)
        self.main_vlayout.addLayout(footer_row)

        # Add all destination rows uniformly
        for dest_path in initial_fakes:
            self.add_dest_row(dest_path)

        # Keep alias to first entry for convenience
        self.fake_entry = self.dest_rows[0][1] if self.dest_rows else None

        # Set initial style
        self.update_combo_style(self.type_combo.currentText())

    def _dest_entry_style(self, dragging=False):
        if dragging:
            return f"""
                QLineEdit {{
                    background-color: #1c1424;
                    color: {CP_YELLOW};
                    border: 1px solid {CP_YELLOW};
                    padding: 4px 8px;
                }}
            """
        return f"""
            QLineEdit {{
                background-color: {CP_PANEL};
                color: {CP_CYAN};
                border: 1px solid #5b3a6e;
                padding: 4px 8px;
            }}
            QLineEdit:focus {{
                border: 1px solid #c39bd3;
            }}
        """

    def add_dest_row(self, path=""):
        row_widget = QWidget()
        row_widget.setStyleSheet("border: none; background: transparent;")
        row_layout = QHBoxLayout(row_widget)
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(6)

        drag_btn = DragHandleButton(self, row_widget)

        entry = QLineEdit(path)
        entry.setPlaceholderText("Link Path")
        entry.setFixedHeight(28)
        entry.setStyleSheet(self._dest_entry_style(False))

        browse_btn = QPushButton("📂")
        browse_btn.setFixedSize(30, 28)
        browse_btn.setToolTip("Browse Link Path")
        browse_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {CP_DIM};
                border: 1px solid {CP_DIM};
                color: white;
                font-size: 10pt;
                padding: 0px;
            }}
            QPushButton:hover {{
                border: 1px solid #9b59b6;
                color: #c39bd3;
            }}
        """)
        browse_btn.clicked.connect(lambda checked, e=entry: self.browse_fake(e))

        rm_btn = QPushButton("×")
        rm_btn.setFixedSize(28, 28)
        rm_btn.setToolTip("Remove this link destination")
        rm_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {CP_PANEL};
                border: 1px solid #4a2a30;
                color: {CP_RED};
                font-size: 11pt;
                padding: 0px;
            }}
            QPushButton:hover {{
                background-color: {CP_RED};
                border-color: {CP_RED};
                color: white;
            }}
            QPushButton:disabled {{
                color: #3a3a3a;
                border-color: #252525;
                background-color: transparent;
            }}
        """)
        rm_btn.clicked.connect(lambda checked, w=row_widget, e=entry: self.remove_dest_row(w, e))

        row_layout.addWidget(drag_btn)
        row_layout.addWidget(entry, stretch=1)
        row_layout.addWidget(browse_btn)
        row_layout.addWidget(rm_btn)

        self.dests_layout.addWidget(row_widget)
        self.dest_rows.append((row_widget, entry, rm_btn, drag_btn))
        self._sync_dest_ui()

    def remove_dest_row(self, row_widget, entry):
        if len(self.dest_rows) <= 1:
            return
        self.dest_rows = [r for r in self.dest_rows if r[1] is not entry]
        self.dests_layout.removeWidget(row_widget)
        row_widget.deleteLater()
        self.fake_entry = self.dest_rows[0][1] if self.dest_rows else None
        self._sync_dest_ui()

    def _start_drag(self, row_widget):
        self._dragged_row_widget = row_widget
        for w, entry, _, _ in self.dest_rows:
            if w is row_widget:
                entry.setStyleSheet(self._dest_entry_style(True))
                break

    def _update_drag(self, global_pos):
        if self._dragged_row_widget is None or len(self.dest_rows) <= 1:
            return
        local_y = self.dests_container.mapFromGlobal(global_pos).y()

        current_idx = next(
            (i for i, (w, _, _, _) in enumerate(self.dest_rows) if w is self._dragged_row_widget),
            -1
        )
        if current_idx == -1:
            return

        # Find target index based on vertical midpoints of sibling rows
        target_idx = current_idx
        for i, (w, _, _, _) in enumerate(self.dest_rows):
            mid_y = w.y() + w.height() // 2
            if local_y < mid_y:
                target_idx = i
                break
        else:
            target_idx = len(self.dest_rows) - 1

        if target_idx != current_idx:
            self.move_dest_row(current_idx, target_idx)

    def move_dest_row(self, from_idx, to_idx):
        if from_idx == to_idx or not (0 <= from_idx < len(self.dest_rows)) or not (0 <= to_idx < len(self.dest_rows)):
            return
        item = self.dest_rows.pop(from_idx)
        self.dest_rows.insert(to_idx, item)
        self.dests_layout.removeWidget(item[0])
        self.dests_layout.insertWidget(to_idx, item[0])
        self.fake_entry = self.dest_rows[0][1] if self.dest_rows else None
        self.update()

    def _end_drag(self):
        if self._dragged_row_widget is not None:
            for w, entry, _, _ in self.dest_rows:
                if w is self._dragged_row_widget:
                    entry.setStyleSheet(self._dest_entry_style(False))
                    break
        self._dragged_row_widget = None
        self.update()

    def _sync_dest_ui(self):
        count = len(self.dest_rows)
        can_multi = count > 1
        for _, _, rm_btn, drag_btn in self.dest_rows:
            rm_btn.setEnabled(can_multi)
            drag_btn.setEnabled(can_multi)
            drag_btn.setCursor(Qt.CursorShape.OpenHandCursor if can_multi else Qt.CursorShape.ArrowCursor)
        self.count_badge.setText(f"{count} link destinations" if can_multi else "")
        self.update()

    def _center_y_in_self(self, w):
        y = w.height() // 2
        cur = w
        while cur is not None and cur is not self:
            y += cur.y()
            cur = cur.parentWidget()
        return y

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.dest_rows:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Anchor under the left side of the source row (directly beneath type_combo)
        src_bottom_y = self.source_box.y() + self.source_box.height()
        trunk_x = self.dests_container.x() + 18
        dest_left_x = self.dests_container.x() + self.tree_indent

        dest_ys = [self._center_y_in_self(entry) for _, entry, _, _ in self.dest_rows]
        if not dest_ys:
            painter.end()
            return

        line_color = QColor("#9b59b6") if len(dest_ys) > 1 else QColor(CP_CYAN)
        pen = QPen(line_color, 1.8)
        pen.setCapStyle(Qt.PenCapStyle.SquareCap)
        pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
        painter.setPen(pen)

        # Vertical trunk dropping from bottom of source row to last destination
        painter.drawLine(trunk_x, src_bottom_y, trunk_x, dest_ys[-1])

        # Source anchor dot at bottom of source row
        painter.setBrush(QColor(CP_CYAN))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QPoint(trunk_x, src_bottom_y), 3, 3)

        # Horizontal branch + arrow into each destination input
        arrow_tip_x = dest_left_x - 3
        for dy in dest_ys:
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawLine(trunk_x, dy, arrow_tip_x - 5, dy)

            painter.setBrush(line_color)
            painter.setPen(Qt.PenStyle.NoPen)
            arrow = QPolygon([
                QPoint(arrow_tip_x, dy),
                QPoint(arrow_tip_x - 6, dy - 4),
                QPoint(arrow_tip_x - 6, dy + 4),
            ])
            painter.drawPolygon(arrow)

        painter.end()

    def _on_type_changed(self, text):
        is_sel = text == "selective"
        self.select_files_btn.setVisible(is_sel)
        if not is_sel:
            self.selected_files = None
            self.excluded_files = None
        self.update()

    def update_combo_style(self, text):
        if text == "folder":
            self.type_combo.setStyleSheet("background-color: #FCEE0A; color: black; font-weight: bold; border: 1px solid #3a3a3a;")
        elif text == "selective":
            self.type_combo.setStyleSheet(f"background-color: {CP_CYAN}; color: black; font-weight: bold; border: 1px solid #3a3a3a;")
        else:
            self.type_combo.setStyleSheet("background-color: #FFFFFF; color: black; font-weight: bold; border: 1px solid #3a3a3a;")

    def browse_target(self):
        current_type = self.type_combo.currentText()
        if current_type == "file":
            path, _ = QFileDialog.getOpenFileName(self, "Select Target File")
        else:  # folder or selective
            path = QFileDialog.getExistingDirectory(self, "Select Target Folder")
        if path:
            self.target_entry.setText(os.path.normpath(path))

    def browse_fake(self, target_entry=None):
        entry = target_entry if target_entry is not None else self.fake_entry
        current_type = self.type_combo.currentText()
        if current_type == "file":
            path, _ = QFileDialog.getSaveFileName(self, "Select Link File Location")
        else:  # folder or selective
            path = QFileDialog.getExistingDirectory(self, "Select Link Directory")
        if path:
            entry.setText(os.path.normpath(path))

    def open_selective_dialog(self):
        target = self.target_entry.text().strip()
        if not target:
            QMessageBox.warning(self, "No Target", "Please set a target folder first.")
            return
        if not os.path.isdir(target):
            QMessageBox.warning(self, "Invalid Target", f"Target is not a valid directory:\n{target}")
            return

        dlg = SelectiveFileDialog(
            self,
            target,
            previously_selected=self.selected_files,
            previously_excluded=self.excluded_files
        )
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.result_files is not None:
            self.selected_files = dlg.result_files
            # Also compute excluded list for persistence
            all_files = []
            for root, dirs, files in os.walk(target):
                for fname in files:
                    full = os.path.join(root, fname)
                    rel = os.path.relpath(full, target)
                    all_files.append(rel)
            self.excluded_files = [f for f in all_files if f not in self.selected_files]
            count = len(self.selected_files)
            self.select_files_btn.setText(f"📋 {count} sel")
            self.select_files_btn.setToolTip(f"{count} files selected for symlink")

    def get_data(self):
        fakes = []
        for _, entry, _, _ in self.dest_rows:
            p = entry.text().strip()
            if p:
                fakes.append(p)

        data = {
            "type": self.type_combo.currentText(),
            "target": self.target_entry.text().strip(),
        }
        if len(fakes) > 1:
            data["fakes"] = fakes
        else:
            data["fake"] = fakes[0] if fakes else ""

        if self.type_combo.currentText() == "selective":
            if self.selected_files is not None:
                data["selected_files"] = self.selected_files
            if self.excluded_files is not None:
                data["excluded_files"] = self.excluded_files
        return data

class AddLinkDialog(QDialog):
    def __init__(self, parent, on_save_callback, edit_data=None):
        super().__init__(parent)
        self.on_save_callback = on_save_callback
        self.edit_data = edit_data
        
        self.setWindowTitle("Edit Entry" if edit_data else "Add New Entry")
        self.resize(1200, 500)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)

        # Title
        title = QLabel("Edit Entry" if edit_data else "New Entry")
        title.setStyleSheet(f"font-size: 14pt; font-weight: bold; color: {CP_YELLOW};")
        layout.addWidget(title)

        # Name
        name_layout = QHBoxLayout()
        name_lbl = QLabel("Entry Name:")
        name_lbl.setFixedWidth(100)
        name_layout.addWidget(name_lbl)
        self.name_entry = QLineEdit()
        self.name_entry.setPlaceholderText("e.g. My Project Bundle")
        if edit_data:
            self.name_entry.setText(edit_data.get("name", ""))
        name_layout.addWidget(self.name_entry)

        # Copy Toggle
        self.copy_chk = QCheckBox("Copy Mode (No Symlinks)")
        self.copy_chk.setStyleSheet(f"color: {CP_CYAN}; font-weight: bold; margin-left: 20px;")
        if edit_data:
            self.copy_chk.setChecked(edit_data.get("copy_mode", False))
        name_layout.addWidget(self.copy_chk)

        layout.addLayout(name_layout)

        # Items Header
        items_header = QHBoxLayout()
        items_header.addWidget(QLabel("Linked Items:"))
        add_item_btn = QPushButton("➕ Add Item")
        add_item_btn.setFixedWidth(120)
        add_item_btn.setStyleSheet(f"color: {CP_CYAN}; border-color: {CP_CYAN};")
        add_item_btn.clicked.connect(self.add_empty_row)
        items_header.addStretch()
        items_header.addWidget(add_item_btn)
        layout.addLayout(items_header)

        # Scroll Area for Items
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet(f"QScrollArea {{ border: 1px solid {CP_DIM}; background: {CP_BG}; }}")
        self.scroll_content = QWidget()
        self.scroll_layout = QVBoxLayout(self.scroll_content)
        self.scroll_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll.setWidget(self.scroll_content)
        layout.addWidget(self.scroll)

        # Buttons
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        
        save_btn = QPushButton("Save Changes" if edit_data else "Create Entry")
        save_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {CP_DIM}; 
                border: 1px solid {CP_GREEN}; 
                color: {CP_GREEN};
            }}
            QPushButton:hover {{
                background-color: {CP_GREEN}; 
                color: black;
            }}
        """)
        save_btn.clicked.connect(self.save_link)

        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(save_btn)
        layout.addLayout(btn_layout)

        # Rows management
        self.rows = []
        if edit_data:
            items = edit_data.get("items", [])
            if not items and "target" in edit_data: # Fallback for old format
                items = [{
                    "type": edit_data.get("type", "folder"),
                    "target": edit_data.get("target", ""),
                    "fake": edit_data.get("fake", "")
                }]
            for item in items:
                self.add_row(
                    item.get("type", "folder"),
                    item.get("target", ""),
                    item.get("fake", ""),
                    item.get("fakes"),
                    item.get("selected_files"),
                    item.get("excluded_files")
                )
        else:
            self.add_empty_row()

    def add_row(self, link_type="folder", target="", fake="", fakes=None, selected_files=None, excluded_files=None):
        row = ItemRow(link_type=link_type, target=target, fake=fake, fakes=fakes,
                      selected_files=selected_files, excluded_files=excluded_files)
        row.remove_btn.clicked.connect(lambda: self.remove_row(row))
        self.scroll_layout.addWidget(row)
        self.rows.append(row)

    def add_empty_row(self):
        self.add_row()

    def remove_row(self, row):
        if len(self.rows) > 1:
            self.rows.remove(row)
            row.deleteLater()
        else:
            QMessageBox.warning(self, "Warning", "At least one item is required.")

    def save_link(self):
        name = self.name_entry.text().strip()
        if not name:
            QMessageBox.warning(self, "Incomplete", "Please enter a name for the entry.")
            return
        
        items = []
        for row in self.rows:
            data = row.get_data()
            fakes = get_item_fakes(data)
            if not data["target"] or not fakes:
                QMessageBox.warning(self, "Incomplete", "Please fill all paths for all items.")
                return
            items.append(data)

        if not items:
            QMessageBox.warning(self, "Incomplete", "Please add at least one item.")
            return

        copy_mode = self.copy_chk.isChecked()
        self.on_save_callback(name, items, copy_mode)
        self.accept()

# ==========================================
# OPERATION STATUS DIALOG
# ==========================================

class OperationStatusDialog(QDialog):
    """Live-updating status window for symlink/copy operations."""
    def __init__(self, parent, total_ops):
        super().__init__(parent)
        self.setWindowTitle("⚙ Operation in Progress")
        self.resize(700, 500)
        self.setModal(True)
        self.total_ops = max(total_ops, 1)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(15, 15, 15, 15)

        # Title
        self.title_lbl = QLabel("⚙ Processing...")
        self.title_lbl.setStyleSheet(f"font-size: 14pt; font-weight: bold; color: {CP_YELLOW}; border: none;")
        layout.addWidget(self.title_lbl)

        # Progress bar
        self.progress = QProgressBar()
        self.progress.setMinimum(0)
        self.progress.setMaximum(total_ops)
        self.progress.setValue(0)
        self.progress.setTextVisible(True)
        self.progress.setFormat("%v / %m  (%p%)")
        self.progress.setStyleSheet(f"""
            QProgressBar {{
                border: 1px solid {CP_DIM};
                background: {CP_PANEL};
                height: 22px;
                text-align: center;
                color: {CP_TEXT};
                font-weight: bold;
            }}
            QProgressBar::chunk {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 {CP_CYAN}, stop:1 {CP_GREEN});
            }}
        """)
        layout.addWidget(self.progress)

        # Stats line
        self.stats_lbl = QLabel("")
        self.stats_lbl.setStyleSheet(f"color: {CP_SUBTEXT}; font-size: 9pt; border: none;")
        layout.addWidget(self.stats_lbl)

        # Log scroll area
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet(f"QScrollArea {{ border: 1px solid {CP_DIM}; background: {CP_BG}; }}")
        self.scroll_content = QWidget()
        self.scroll_vlayout = QVBoxLayout(self.scroll_content)
        self.scroll_vlayout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll_vlayout.setSpacing(1)
        self.scroll_vlayout.setContentsMargins(5, 5, 5, 5)
        self.scroll.setWidget(self.scroll_content)
        layout.addWidget(self.scroll)

        # Close button (hidden until finished)
        self.close_btn = QPushButton("Close")
        self.close_btn.setFixedWidth(120)
        self.close_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {CP_DIM};
                border: 1px solid {CP_CYAN};
                color: {CP_CYAN};
                padding: 8px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {CP_CYAN};
                color: black;
            }}
        """)
        self.close_btn.clicked.connect(self.accept)
        self.close_btn.setVisible(False)

        close_layout = QHBoxLayout()
        close_layout.addStretch()
        close_layout.addWidget(self.close_btn)
        layout.addLayout(close_layout)

        self._log_count = 0

    def log_item(self, text, status="info"):
        """Add a line to the log. status: 'success', 'error', 'info'"""
        if status == "success":
            color = CP_GREEN
            icon = "✅"
        elif status == "error":
            color = CP_RED
            icon = "❌"
        else:
            color = CP_CYAN
            icon = "ℹ️"

        lbl = QLabel(f"{icon}  {text}")
        lbl.setStyleSheet(f"color: {color}; font-size: 9pt; border: none; padding: 1px 0px;")
        lbl.setWordWrap(True)
        self.scroll_vlayout.addWidget(lbl)
        self._log_count += 1

        # Auto-scroll to bottom
        QApplication.processEvents()
        vbar = self.scroll.verticalScrollBar()
        vbar.setValue(vbar.maximum())

    def set_progress(self, value):
        """Update the progress bar."""
        self.progress.setValue(min(value, self.total_ops))
        self.stats_lbl.setText(f"Processing {value} of {self.total_ops}...")
        QApplication.processEvents()

    def finish(self, success_count, error_count, error_logs=None):
        """Mark the operation as complete and show summary."""
        total = success_count + error_count
        self.progress.setValue(self.total_ops)

        if error_count == 0:
            self.title_lbl.setText(f"✅ Complete — All {success_count} items linked successfully")
            self.title_lbl.setStyleSheet(f"font-size: 13pt; font-weight: bold; color: {CP_GREEN}; border: none;")
            self.progress.setStyleSheet(f"""
                QProgressBar {{
                    border: 1px solid {CP_GREEN};
                    background: {CP_PANEL};
                    height: 22px;
                    text-align: center;
                    color: {CP_TEXT};
                    font-weight: bold;
                }}
                QProgressBar::chunk {{
                    background: {CP_GREEN};
                }}
            """)
        else:
            self.title_lbl.setText(f"⚠ Done — {success_count} succeeded, {error_count} failed")
            self.title_lbl.setStyleSheet(f"font-size: 13pt; font-weight: bold; color: {CP_ORANGE}; border: none;")
            self.progress.setStyleSheet(f"""
                QProgressBar {{
                    border: 1px solid {CP_ORANGE};
                    background: {CP_PANEL};
                    height: 22px;
                    text-align: center;
                    color: {CP_TEXT};
                    font-weight: bold;
                }}
                QProgressBar::chunk {{
                    background: {CP_ORANGE};
                }}
            """)

        self.stats_lbl.setText(f"✅ {success_count} success  •  ❌ {error_count} errors  •  Total: {total}")
        self.stats_lbl.setStyleSheet(f"color: {CP_TEXT}; font-size: 10pt; font-weight: bold; border: none;")

        self.setWindowTitle("Operation Complete")
        self.close_btn.setVisible(True)
        QApplication.processEvents()


# ==========================================
# OPEN FOLDERS DIALOG
# ==========================================

class OpenFoldersDialog(QDialog):
    """Styled dialog letting the user choose whether to open Source, Target(s), or Both."""
    def __init__(self, parent, entry_name, items):
        super().__init__(parent)
        self.setWindowTitle("Open Location")
        self.setModal(True)
        self.setMinimumWidth(460)
        self.selected_paths = None

        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(18, 16, 18, 16)

        title = QLabel(f"📂  Open — {entry_name}")
        title.setStyleSheet(f"font-size: 12.5pt; font-weight: bold; color: {CP_YELLOW}; border: none;")
        layout.addWidget(title)

        # If multiple items exist, let user pick which item (or All)
        self.item_combo = None
        if len(items) > 1:
            pick_lbl = QLabel("Select item:")
            pick_lbl.setStyleSheet(f"color: {CP_SUBTEXT}; font-size: 9pt; border: none;")
            layout.addWidget(pick_lbl)

            self.item_combo = QComboBox()
            for item in items:
                label_name = os.path.basename(item["target"]) or item["target"]
                fakes = get_item_fakes(item)
                suffix = f" ({len(fakes)} links)" if len(fakes) > 1 else ""
                self.item_combo.addItem(f"[{item['type'][0].upper()}] {label_name}{suffix}", item)
            self.item_combo.currentIndexChanged.connect(self._update_preview)
            layout.addWidget(self.item_combo)

        self.items = items

        # Preview box showing Source and Target path(s)
        self.preview_box = QFrame()
        self.preview_box.setStyleSheet(f"background-color: {CP_PANEL}; border: 1px solid {CP_DIM}; padding: 6px;")
        preview_layout = QVBoxLayout(self.preview_box)
        preview_layout.setContentsMargins(10, 8, 10, 8)
        preview_layout.setSpacing(4)
        self.preview_lbl = QLabel()
        self.preview_lbl.setTextFormat(Qt.TextFormat.RichText)
        self.preview_lbl.setWordWrap(True)
        self.preview_lbl.setStyleSheet(f"font-size: 8.5pt; color: {CP_SUBTEXT}; border: none;")
        preview_layout.addWidget(self.preview_lbl)
        layout.addWidget(self.preview_box)

        # Choice buttons row
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        self.source_btn = QPushButton("📁  Source")
        self.source_btn.setMinimumHeight(40)
        self.source_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.source_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {CP_PANEL};
                border: 1px solid #3498db;
                color: #5dade2;
                font-size: 10pt;
                font-weight: bold;
                padding: 8px 14px;
            }}
            QPushButton:hover {{
                background-color: #3498db;
                color: #000000;
            }}
        """)
        self.source_btn.clicked.connect(lambda: self._choose("source"))

        self.target_btn = QPushButton("🔗  Target")
        self.target_btn.setMinimumHeight(40)
        self.target_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.target_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {CP_PANEL};
                border: 1px solid #9b59b6;
                color: #c39bd3;
                font-size: 10pt;
                font-weight: bold;
                padding: 8px 14px;
            }}
            QPushButton:hover {{
                background-color: #9b59b6;
                color: #000000;
            }}
        """)
        self.target_btn.clicked.connect(lambda: self._choose("target"))

        self.both_btn = QPushButton("⚡  Both")
        self.both_btn.setMinimumHeight(40)
        self.both_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.both_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {CP_PANEL};
                border: 1px solid {CP_CYAN};
                color: {CP_CYAN};
                font-size: 10pt;
                font-weight: bold;
                padding: 8px 14px;
            }}
            QPushButton:hover {{
                background-color: {CP_CYAN};
                color: #000000;
            }}
        """)
        self.both_btn.clicked.connect(lambda: self._choose("both"))

        btn_row.addWidget(self.source_btn)
        btn_row.addWidget(self.target_btn)
        btn_row.addWidget(self.both_btn)
        layout.addLayout(btn_row)

        cancel_row = QHBoxLayout()
        cancel_row.addStretch()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setFixedWidth(90)
        cancel_btn.setStyleSheet(f"color: {CP_SUBTEXT}; border-color: {CP_DIM}; font-size: 9pt; padding: 5px;")
        cancel_btn.clicked.connect(self.reject)
        cancel_row.addWidget(cancel_btn)
        layout.addLayout(cancel_row)

        self._update_preview()

    def _current_item(self):
        if self.item_combo is not None:
            return self.item_combo.currentData()
        return self.items[0]

    def _update_preview(self):
        item = self._current_item()
        source = item.get("target", "")
        fakes = get_item_fakes(item)
        html = f"<span style='color:#3498db; font-weight:bold;'>Source:</span> {source}<br>"
        if len(fakes) == 1:
            html += f"<span style='color:#9b59b6; font-weight:bold;'>Target:</span> {fakes[0]}"
            self.target_btn.setText("🔗  Target")
        else:
            html += f"<span style='color:#9b59b6; font-weight:bold;'>Targets ({len(fakes)}):</span><br>"
            html += "<br>".join(f"&nbsp;&nbsp;• {f}" for f in fakes)
            self.target_btn.setText(f"🔗  Targets ({len(fakes)})")
        self.preview_lbl.setText(html)
        self.adjustSize()

    def _choose(self, mode):
        item = self._current_item()
        source = item.get("target", "")
        fakes = get_item_fakes(item)
        if mode == "source":
            self.selected_paths = [source] if source else []
        elif mode == "target":
            self.selected_paths = list(fakes)
        else:
            self.selected_paths = ([source] if source else []) + list(fakes)
        self.accept()


# ==========================================
# MAIN APPLICATION
# ==========================================

class SymlinkManager(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowIcon(QIcon(APP_ICON_FILE))
        self.setWindowTitle("Cyberpunk Symlink Manager")
        self.resize(1300, 600)
        
        self.data_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "links.json")
        self.links = self.load_data()

        # Central Widget
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(10)

        # Header
        header_layout = QHBoxLayout()
        
        self.search_entry = QLineEdit()
        self.search_entry.setPlaceholderText("Search symlinks...")
        self.search_entry.textChanged.connect(self.refresh_ui)
        
        add_btn = QPushButton("➕ Add Link")
        add_btn.setFixedWidth(120)
        add_btn.setStyleSheet(f"border-color: {CP_GREEN}; color: {CP_GREEN};")
        add_btn.clicked.connect(self.open_add_dialog)

        header_layout.addWidget(self.search_entry)
        header_layout.addWidget(add_btn)
        main_layout.addLayout(header_layout)

        # Scroll Area for List
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll_content = QWidget()
        self.scroll_layout = QVBoxLayout(self.scroll_content)
        self.scroll_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll_layout.setSpacing(10)
        self.scroll.setWidget(self.scroll_content)
        
        main_layout.addWidget(self.scroll)

        # Status Bar
        self.status_bar = QLabel("System Ready...")
        self.status_bar.setStyleSheet(f"color: {CP_SUBTEXT}; font-size: 9pt;")
        main_layout.addWidget(self.status_bar)

        self.refresh_ui()

    def load_data(self):
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, "r") as f:
                    data = json.load(f)
                    # Migration logic for old single-item format
                    for entry in data:
                        if "items" not in entry:
                            entry["items"] = [{
                                "type": entry.get("type", "folder"),
                                "target": entry.get("target", ""),
                                "fake": entry.get("fake", "")
                            }]
                            # Clean up old keys if desired, though not strictly necessary
                            for k in ["target", "fake", "type"]:
                                if k in entry: del entry[k]
                        for item in entry.get("items", []):
                            item["target"] = normalize_path(item["target"])
                            if "fakes" in item and isinstance(item["fakes"], list):
                                item["fakes"] = [normalize_path(p) for p in item["fakes"]]
                            if "fake" in item:
                                item["fake"] = normalize_path(item["fake"])
                    return data
            except:
                return []
        return []

    def save_data(self):
        with open(self.data_file, "w") as f:
            json.dump(self.links, f, indent=4)

    def open_add_dialog(self):
        AddLinkDialog(self, self.on_link_added).exec()

    def on_link_added(self, name, items, copy_mode):
        self.links.append({
            "name": name,
            "items": items,
            "copy_mode": copy_mode
        })
        self.search_entry.clear()
        self.save_data()
        self.refresh_ui()
        self.status_bar.setText(f"Added new entry: {name}")

    def is_junction(self, path):
        if os.name != 'nt':
            return os.path.islink(path)
        try:
            FILE_ATTRIBUTE_REPARSE_POINT = 0x0400
            attrs = ctypes.windll.kernel32.GetFileAttributesW(path)
            return bool(attrs != -1 and (attrs & FILE_ATTRIBUTE_REPARSE_POINT))
        except:
            return False

    def check_status(self, entry):
        items = entry.get("items", [])
        copy_mode = entry.get("copy_mode", False)
        
        if not items:
            return "No items", CP_DIM

        statuses = []
        for item in items:
            target = item.get("target", "")
            fakes = get_item_fakes(item)
            link_type = item.get("type", "folder")
            if not fakes:
                statuses.append(("No link paths", CP_YELLOW))
                continue

            for fake in fakes:
                # SELECTIVE TYPE: check individual file symlinks (skip if copy_mode is active)
                if link_type == "selective" and not copy_mode:
                    selected = item.get("selected_files", [])
                    if not selected:
                        statuses.append(("No files selected", CP_YELLOW))
                        continue
                    sel_working = 0
                    sel_missing = 0
                    sel_broken = 0
                    for rel in selected:
                        link_path = os.path.join(fake, rel)
                        if not os.path.exists(link_path) and not os.path.lexists(link_path):
                            sel_missing += 1
                        elif os.path.islink(link_path):
                            realpath = os.path.realpath(link_path)
                            expected = os.path.normpath(os.path.join(target, rel)).lower()
                            if os.path.normpath(realpath).lower() == expected and os.path.exists(link_path):
                                sel_working += 1
                            else:
                                sel_broken += 1
                        else:
                            sel_broken += 1
                    if sel_working == len(selected):
                        statuses.append(("Working", CP_GREEN))
                    elif sel_missing == len(selected):
                        statuses.append(("Missing Links", CP_YELLOW))
                    elif sel_broken > 0:
                        statuses.append(("Issue Detected", CP_ORANGE))
                    else:
                        statuses.append(("Partial", CP_YELLOW))
                    continue

                # COPY MODE LOGIC
                if copy_mode:
                    if not os.path.exists(fake):
                        statuses.append(("Missing", CP_YELLOW))
                    elif os.path.islink(fake) or self.is_junction(fake):
                        statuses.append(("Is Link (Mode: Copy)", CP_ORANGE))
                    else:
                        # Destination exists. Let's compare contents to see if it is out of sync.
                        def files_differ(f1, f2):
                            try:
                                s1, s2 = os.stat(f1), os.stat(f2)
                                if s1.st_size != s2.st_size:
                                    return True
                                # Allow up to 1 second difference for FAT filesystem precision
                                if abs(s1.st_mtime - s2.st_mtime) > 1.0:
                                    return True
                                return False
                            except:
                                return True

                        if link_type == "file":
                            if files_differ(target, fake):
                                statuses.append(("Out of Sync", CP_ORANGE))
                            else:
                                statuses.append(("Copied", CP_GREEN))
                        elif link_type == "selective":
                            selected = item.get("selected_files", [])
                            if not selected:
                                statuses.append(("No files selected", CP_YELLOW))
                            else:
                                any_diff = False
                                any_missing = False
                                for rel in selected:
                                    src_f = os.path.join(target, rel)
                                    dst_f = os.path.join(fake, rel)
                                    if not os.path.exists(dst_f):
                                        any_missing = True
                                    elif files_differ(src_f, dst_f):
                                        any_diff = True
                                if any_missing:
                                    statuses.append(("Partial/Missing", CP_YELLOW))
                                elif any_diff:
                                    statuses.append(("Out of Sync", CP_ORANGE))
                                else:
                                    statuses.append(("Copied", CP_GREEN))
                        else: # folder
                            # Recursively compare target & fake directories
                            any_diff = False
                            any_missing = False
                            
                            # Collect all files in target recursively
                            target_files = []
                            for root, _, files in os.walk(target):
                                for fn in files:
                                    target_files.append(os.path.relpath(os.path.join(root, fn), target))
                                    
                            for rel in target_files:
                                src_f = os.path.join(target, rel)
                                dst_f = os.path.join(fake, rel)
                                if not os.path.exists(dst_f):
                                    any_missing = True
                                elif files_differ(src_f, dst_f):
                                    any_diff = True
                                    break
                                    
                            if any_missing:
                                statuses.append(("Partial/Missing", CP_YELLOW))
                            elif any_diff:
                                statuses.append(("Out of Sync", CP_ORANGE))
                            else:
                                statuses.append(("Copied", CP_GREEN))
                    continue
                
                # LINK MODE LOGIC
                if not os.path.exists(fake) and not os.path.lexists(fake):
                    statuses.append(("Missing Link", CP_YELLOW))
                    continue
                
                try:
                    is_link = os.path.islink(fake) or (link_type == "folder" and self.is_junction(fake))
                    if not is_link:
                        statuses.append((f"Not a {link_type} link", CP_ORANGE))
                        continue
                    
                    realpath = os.path.realpath(fake)
                    target_norm = os.path.normpath(target).lower()
                    real_norm = os.path.normpath(realpath).lower()

                    if real_norm == target_norm:
                        if os.path.exists(target):
                            statuses.append(("Working", CP_GREEN))
                        else:
                            statuses.append(("Broken Target", CP_RED))
                    else:
                        statuses.append(("Points Elsewhere", CP_ORANGE))
                except:
                    statuses.append(("Error", CP_RED))

        # Determine aggregate status
        colors = [s[1] for s in statuses]
        if all(c == CP_GREEN for c in colors):
            return "Copied" if copy_mode else "Working", CP_GREEN
        if any(c == CP_RED for c in colors):
            return "Critical Error", CP_RED
        if any(c == CP_ORANGE for c in colors):
            return "Issue Detected", CP_ORANGE
        return "Partial/Missing", CP_YELLOW

    def delete_link(self, index):
        link = self.get_filtered_links()[index]
        reply = QMessageBox.question(self, "Confirm", f"Delete entry '{link['name']}'?", 
                                   QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            self.links.remove(link)
            self.save_data()
            self.refresh_ui()
            self.status_bar.setText("Entry deleted.")

    def edit_link(self, index):
        link = self.get_filtered_links()[index]
        
        def on_save(name, items, copy_mode):
            link["name"] = name
            link["items"] = items
            link["copy_mode"] = copy_mode
            self.save_data()
            self.refresh_ui()
            self.status_bar.setText(f"Updated entry: {name}")

        AddLinkDialog(self, on_save, edit_data=link).exec()

    def open_both_folders(self, index):
        link_entry = self.get_filtered_links()[index]
        items = link_entry.get("items", [])
        if not items:
            return

        dlg = OpenFoldersDialog(self, link_entry.get("name", "Entry"), items)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.selected_paths:
            self._open_paths(dlg.selected_paths)

    def _open_paths(self, paths):
        try:
            for raw_path in paths:
                if not raw_path:
                    continue
                path = os.path.normpath(raw_path)
                if os.name == 'nt':
                    # Use explorer /select to highlight the file/folder in its parent
                    subprocess.Popen(f'explorer /select,"{path}"')
                else:
                    if hasattr(os, 'startfile'):
                        os.startfile(path)
                    else:
                        open_path = path if os.path.isdir(path) else os.path.dirname(path)
                        subprocess.Popen(['xdg-open', open_path])
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to open folders:\n{str(e)}")

    def _expand_items(self, items):
        """Expand items that have multiple 'fakes' into (target, fake, link_type, item) tuples."""
        expanded = []
        for item in items:
            for fake in get_item_fakes(item):
                expanded.append((item["target"], fake, item.get("type", "folder"), item))
        return expanded

    def create_link(self, index):
        link_entry = self.get_filtered_links()[index]
        items = link_entry.get("items", [])
        copy_mode = link_entry.get("copy_mode", False)
        
        if not items:
            return

        expanded_items = self._expand_items(items)
        if not expanded_items:
            return

        # 1. PRE-CHECK FOR CONFLICTS
        conflicts = []
        for target_raw, fake_raw, link_type, item in expanded_items:
            fake = os.path.normpath(fake_raw)
            if link_type == "selective":
                for rel in item.get("selected_files", []):
                    dst = os.path.normpath(os.path.join(fake, rel))
                    if os.path.exists(dst) or os.path.lexists(dst):
                        conflicts.append(dst)
            else:
                if os.path.exists(fake) or os.path.lexists(fake):
                    conflicts.append(fake)
        
        if conflicts:
            msg = f"The following {len(conflicts)} item(s) already exist:\n\n"
            msg += "\n".join([f"• {c}" for c in conflicts[:10]])
            if len(conflicts) > 10:
                msg += f"\n... and {len(conflicts)-10} more."
            msg += "\n\nOverwrite all and proceed?"
            
            reply = QMessageBox.question(self, "Conflict Detected", msg, 
                                       QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply != QMessageBox.StandardButton.Yes:
                return

        # 2. Count total operations for progress
        total_ops = 0
        for target_raw, fake_raw, link_type, item in expanded_items:
            if link_type == "selective":
                total_ops += len(item.get("selected_files", []))
            else:
                total_ops += 1

        # 3. Open status dialog and execute
        status_dlg = OperationStatusDialog(self, total_ops)
        status_dlg.show()
        QApplication.processEvents()

        success_count = 0
        error_logs = []
        current_op = 0
        
        for target_raw, fake_raw, link_type, item in expanded_items:
            target = os.path.normpath(target_raw)
            fake = os.path.normpath(fake_raw)

            if not os.path.exists(target):
                if link_type == "selective":
                    for rel in item.get("selected_files", []):
                        current_op += 1
                        status_dlg.log_item(f"Target missing: {target}", "error")
                        error_logs.append(f"Target missing: {target}")
                        status_dlg.set_progress(current_op)
                else:
                    current_op += 1
                    status_dlg.log_item(f"Target missing: {target}", "error")
                    error_logs.append(f"Target missing: {target}")
                    status_dlg.set_progress(current_op)
                continue

            # SELECTIVE TYPE: batch all mklink commands
            if link_type == "selective":
                selected = item.get("selected_files", [])
                if not selected:
                    error_logs.append(f"No files selected for selective link: {target}")
                    continue

                # Pre-process: remove existing, ensure dirs
                batch_cmds = []  # for Windows batch file
                batch_pairs = [] # (src, dst, rel) for tracking
                for rel in selected:
                    current_op += 1
                    src = os.path.normpath(os.path.join(target, rel))
                    dst = os.path.normpath(os.path.join(fake, rel))
                    
                    if not os.path.exists(src):
                        status_dlg.log_item(f"Source missing: {rel}", "error")
                        error_logs.append(f"Source file missing: {src}")
                        status_dlg.set_progress(current_op)
                        continue

                    # Remove existing
                    try:
                        if os.path.exists(dst) or os.path.lexists(dst):
                            os.remove(dst)
                    except Exception as e:
                        status_dlg.log_item(f"Remove failed: {rel}", "error")
                        error_logs.append(f"Failed to remove {dst}: {str(e)}")
                        status_dlg.set_progress(current_op)
                        continue

                    # Ensure parent dir
                    try:
                        parent = os.path.dirname(dst)
                        if parent and not os.path.exists(parent):
                            os.makedirs(parent, exist_ok=True)
                    except Exception as e:
                        status_dlg.log_item(f"Dir create failed: {rel}", "error")
                        error_logs.append(f"Failed to create dirs for {dst}: {str(e)}")
                        status_dlg.set_progress(current_op)
                        continue

                    if copy_mode:
                        try:
                            shutil.copy2(src, dst)
                            success_count += 1
                            status_dlg.log_item(f"✔ Copied: {rel}", "success")
                        except Exception as e:
                            error_logs.append(f"Copy failed for {dst}: {str(e)}")
                            status_dlg.log_item(f"✘ {rel}", "error")
                        status_dlg.set_progress(current_op)
                    else:
                        if os.name == 'nt':
                            batch_cmds.append(f'mklink "{dst}" "{src}"')
                            batch_pairs.append((src, dst, rel, current_op))
                        else:
                            try:
                                os.symlink(src, dst)
                                success_count += 1
                                status_dlg.log_item(f"✔ {rel}", "success")
                            except Exception as e:
                                error_logs.append(f"Symlink failed for {dst}: {str(e)}")
                                status_dlg.log_item(f"✘ {rel}", "error")
                            status_dlg.set_progress(current_op)

                # Execute batch on Windows
                if os.name == 'nt' and batch_cmds:
                    status_dlg.log_item(f"Running batch: {len(batch_cmds)} mklink commands...", "info")
                    QApplication.processEvents()

                    # Write batch file
                    import tempfile
                    bat_path = os.path.join(tempfile.gettempdir(), "mklink_batch.bat")
                    with open(bat_path, "w") as bf:
                        bf.write("@echo off\n")
                        for cmd in batch_cmds:
                            bf.write(cmd + "\n")

                    # Try running normally first
                    result = subprocess.run(
                        f'cmd /c "{bat_path}"',
                        capture_output=True, text=True, shell=True
                    )

                    needs_elevation = False
                    if result.returncode != 0:
                        out = (result.stderr + result.stdout).lower()
                        if "privilege" in out or "access is denied" in out:
                            needs_elevation = True

                    if needs_elevation:
                        status_dlg.log_item("Requesting admin elevation (one prompt)...", "info")
                        QApplication.processEvents()
                        ret = ctypes.windll.shell32.ShellExecuteW(
                            None, "runas", "cmd.exe",
                            f'/c "{bat_path}"', None, 0  # SW_HIDE
                        )
                        if ret > 32:
                            # Wait a moment for the elevated process
                            import time
                            time.sleep(1)

                    # Verify results per-file
                    for src, dst, rel, op_idx in batch_pairs:
                        if os.path.exists(dst) or os.path.lexists(dst):
                            success_count += 1
                            status_dlg.log_item(f"✔ {rel}", "success")
                        else:
                            error_logs.append(f"Mklink failed for {dst}")
                            status_dlg.log_item(f"✘ {rel}", "error")
                        status_dlg.set_progress(op_idx)

                    # Cleanup
                    try:
                        os.remove(bat_path)
                    except:
                        pass

                continue

            # NON-SELECTIVE TYPES (folder / file)
            current_op += 1
            
            # Remove existing
            try:
                if os.path.exists(fake) or os.path.lexists(fake):
                    if os.path.isdir(fake) and not os.path.islink(fake) and not self.is_junction(fake):
                        shutil.rmtree(fake)
                    else:
                        if os.path.isdir(fake): os.rmdir(fake)
                        else: os.remove(fake)
            except Exception as e:
                error_logs.append(f"Failed to remove {fake}: {str(e)}")
                status_dlg.log_item(f"✘ Remove failed: {os.path.basename(fake)}", "error")
                status_dlg.set_progress(current_op)
                continue

            # Create
            try:
                parent_dir = os.path.dirname(fake)
                if parent_dir and not os.path.exists(parent_dir):
                    os.makedirs(parent_dir, exist_ok=True)

                if copy_mode:
                    if os.path.isdir(target):
                        shutil.copytree(target, fake, dirs_exist_ok=True)
                    else:
                        shutil.copy2(target, fake)
                    success_count += 1
                    status_dlg.log_item(f"✔ Copied: {os.path.basename(fake)}", "success")
                else:
                    if os.name == 'nt':
                        if link_type == "folder":
                            cmd = f'mklink /J "{fake}" "{target}"'
                        else:
                            cmd = f'mklink "{fake}" "{target}"'
                        
                        result = subprocess.run(f'cmd /c {cmd}', capture_output=True, text=True, shell=True)
                        
                        if result.returncode == 0:
                            success_count += 1
                            status_dlg.log_item(f"✔ Linked: {os.path.basename(fake)}", "success")
                        else:
                            err = result.stderr.strip() or result.stdout.strip()
                            if "privilege" in err.lower() or "access is denied" in err.lower():
                                status_dlg.log_item(f"⚡ Elevating: {os.path.basename(fake)}", "info")
                                QApplication.processEvents()
                                params = f'/c {cmd}'
                                ret = ctypes.windll.shell32.ShellExecuteW(None, "runas", "cmd.exe", params, None, 0)
                                if ret > 32:
                                    import time
                                    time.sleep(0.5)
                                    if os.path.exists(fake) or os.path.lexists(fake):
                                        success_count += 1
                                        status_dlg.log_item(f"✔ Linked (elevated): {os.path.basename(fake)}", "success")
                                    else:
                                        error_logs.append(f"Elevation may have failed for: {fake}")
                                        status_dlg.log_item(f"✘ Elevation unclear: {os.path.basename(fake)}", "error")
                                else:
                                    error_logs.append(f"Elevation failed for: {fake}")
                                    status_dlg.log_item(f"✘ Elevation failed: {os.path.basename(fake)}", "error")
                            else:
                                error_logs.append(f"Cmd failed for {fake}: {err}")
                                status_dlg.log_item(f"✘ Failed: {os.path.basename(fake)}", "error")
                    else:
                        try:
                            os.symlink(target, fake)
                            success_count += 1
                            status_dlg.log_item(f"✔ Linked: {os.path.basename(fake)}", "success")
                        except Exception as sym_err:
                            error_logs.append(f"Symlink creation failed for {fake}: {str(sym_err)}")
                            status_dlg.log_item(f"✘ Failed: {os.path.basename(fake)}", "error")
            except Exception as e:
                error_logs.append(f"Unexpected error for {fake}: {str(e)}")
                status_dlg.log_item(f"✘ Error: {os.path.basename(fake)}", "error")
            
            status_dlg.set_progress(current_op)
        
        # 3. FINALIZE STATUS DIALOG
        status_dlg.finish(success_count, len(error_logs), error_logs)
        self.refresh_ui()

    def sync_back_to_target(self, index):
        link_entry = self.get_filtered_links()[index]
        items = link_entry.get("items", [])
        if not items:
            return

        reply = QMessageBox.question(
            self, "Confirm Sync",
            f"Are you sure you want to sync files BACK from the link directories to the target folders for '{link_entry['name']}'?\n"
            "This will overwrite modified files in the original target folder.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        expanded_items = self._expand_items(items)
        if not expanded_items:
            return

        # Count total operations
        total_ops = 0
        for target_raw, fake_raw, link_type, item in expanded_items:
            if link_type == "selective":
                total_ops += len(item.get("selected_files", []))
            elif link_type == "folder":
                # Scan source files in fake to sync to target
                fake_dir = fake_raw
                count = 0
                if os.path.exists(fake_dir) and os.path.isdir(fake_dir):
                    for root, _, files in os.walk(fake_dir):
                        count += len(files)
                total_ops += max(count, 1)
            else:
                total_ops += 1

        status_dlg = OperationStatusDialog(self, total_ops)
        status_dlg.setWindowTitle("🔄 Syncing Back to Target")
        status_dlg.show()
        QApplication.processEvents()

        success_count = 0
        error_logs = []
        current_op = 0

        for target_raw, fake_raw, link_type, item in expanded_items:
            target = os.path.normpath(target_raw)
            fake = os.path.normpath(fake_raw)

            if not os.path.exists(fake):
                current_op += 1
                status_dlg.log_item(f"Link source missing: {fake}", "error")
                error_logs.append(f"Link source missing: {fake}")
                status_dlg.set_progress(current_op)
                continue

            # Ensure target parent dir exists
            try:
                parent_dir = os.path.dirname(target)
                if parent_dir and not os.path.exists(parent_dir):
                    os.makedirs(parent_dir, exist_ok=True)
            except Exception as e:
                current_op += 1
                status_dlg.log_item(f"Failed to create target parent dir: {str(e)}", "error")
                error_logs.append(f"Failed to create target parent dir: {str(e)}")
                status_dlg.set_progress(current_op)
                continue

            if link_type == "file":
                current_op += 1
                try:
                    shutil.copy2(fake, target)
                    success_count += 1
                    status_dlg.log_item(f"✔ Synced file: {os.path.basename(target)}", "success")
                except Exception as e:
                    error_logs.append(f"Failed to sync file {target}: {str(e)}")
                    status_dlg.log_item(f"✘ Sync failed: {os.path.basename(target)}", "error")
                status_dlg.set_progress(current_op)

            elif link_type == "selective":
                selected = item.get("selected_files", [])
                for rel in selected:
                    current_op += 1
                    src_f = os.path.join(fake, rel)
                    dst_f = os.path.join(target, rel)
                    if not os.path.exists(src_f):
                        status_dlg.log_item(f"File missing at source: {rel}", "error")
                        error_logs.append(f"File missing at source link path: {src_f}")
                        status_dlg.set_progress(current_op)
                        continue
                    try:
                        dst_parent = os.path.dirname(dst_f)
                        if dst_parent and not os.path.exists(dst_parent):
                            os.makedirs(dst_parent, exist_ok=True)
                        shutil.copy2(src_f, dst_f)
                        success_count += 1
                        status_dlg.log_item(f"✔ Synced: {rel}", "success")
                    except Exception as e:
                        error_logs.append(f"Failed to sync {dst_f}: {str(e)}")
                        status_dlg.log_item(f"✘ Sync failed: {rel}", "error")
                    status_dlg.set_progress(current_op)

            else: # folder
                # Walk all files inside fake directory and copy back to target
                try:
                    walk_paths = []
                    for root, _, files in os.walk(fake):
                        for fn in files:
                            walk_paths.append(os.path.relpath(os.path.join(root, fn), fake))
                    
                    if not walk_paths:
                        # empty dir
                        current_op += 1
                        status_dlg.set_progress(current_op)
                    else:
                        for rel in walk_paths:
                            current_op += 1
                            src_f = os.path.join(fake, rel)
                            dst_f = os.path.join(target, rel)
                            try:
                                dst_parent = os.path.dirname(dst_f)
                                if dst_parent and not os.path.exists(dst_parent):
                                    os.makedirs(dst_parent, exist_ok=True)
                                shutil.copy2(src_f, dst_f)
                                success_count += 1
                                status_dlg.log_item(f"✔ Synced: {rel}", "success")
                            except Exception as e:
                                error_logs.append(f"Failed to sync {dst_f}: {str(e)}")
                                status_dlg.log_item(f"✘ Sync failed: {rel}", "error")
                            status_dlg.set_progress(current_op)
                except Exception as e:
                    current_op += 1
                    error_logs.append(f"Failed to read folder {fake}: {str(e)}")
                    status_dlg.log_item(f"✘ Read failed: {os.path.basename(fake)}", "error")
                    status_dlg.set_progress(current_op)

        status_dlg.finish(success_count, len(error_logs), error_logs)
        self.refresh_ui()

    def get_filtered_links(self):
        query = self.search_entry.text().lower()
        return [l for l in self.links if query in l['name'].lower()]

    def _status_priority(self, status_color):
        """Sort key so entries with issues always appear first."""
        if status_color == CP_RED:
            return 0
        if status_color == CP_ORANGE:
            return 1
        if status_color == CP_YELLOW:
            return 2
        if status_color == CP_GREEN:
            return 3
        return 4

    def refresh_ui(self):
        # Clear list
        while self.scroll_layout.count():
            child = self.scroll_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
        
        filtered = self.get_filtered_links()
        
        if not filtered:
            lbl = QLabel("No entries found.")
            lbl.setStyleSheet(f"color: {CP_SUBTEXT}; font-style: italic;")
            self.scroll_layout.addWidget(lbl)
            return

        # Compute statuses and sort so issues always appear at the top (preserving original filtered index)
        entries_with_status = []
        for i, link_entry in enumerate(filtered):
            status_text, status_color = self.check_status(link_entry)
            entries_with_status.append((self._status_priority(status_color), i, link_entry, status_text, status_color))
        entries_with_status.sort(key=lambda x: (x[0], x[1]))

        issue_count = sum(1 for x in entries_with_status if x[4] != CP_GREEN)
        if issue_count > 0:
            self.status_bar.setText(f"{len(entries_with_status)} entries • {issue_count} with issue(s) shown first")
            self.status_bar.setStyleSheet(f"color: {CP_ORANGE}; font-size: 9pt; font-weight: bold;")
        else:
            self.status_bar.setText(f"{len(entries_with_status)} entries • All healthy")
            self.status_bar.setStyleSheet(f"color: {CP_GREEN}; font-size: 9pt;")

        for _, i, link_entry, status_text, status_color in entries_with_status:
            # Container
            item_frame = QFrame()
            item_frame.setStyleSheet(f"background-color: {CP_PANEL}; border-radius: 0px; border: 1px solid {CP_DIM};")
            item_layout = QHBoxLayout(item_frame)
            
            # Info
            info_layout = QVBoxLayout()
            name_lbl = QLabel(f"<html>{link_entry['name']}  <span style='color:{status_color}; font-size:9pt;'>({status_text})</span></html>")
            name_lbl.setTextFormat(Qt.TextFormat.RichText)
            name_lbl.setStyleSheet("font-weight: bold; font-size: 11pt; border: none;")
            info_layout.addWidget(name_lbl)

            # Details (multi-item paths)
            paths_text = "<html>"
            for item in link_entry.get("items", []):
                type_letter = item['type'][0].upper()
                fakes = get_item_fakes(item)
                extra = ""
                if item['type'] == 'selective':
                    sel_count = len(item.get('selected_files', []))
                    extra = f" <span style='color:{CP_CYAN};'>({sel_count} files)</span>"
                if len(fakes) > 1:
                    extra += f" <span style='color:#c39bd3;'>({len(fakes)} links)</span>"
                paths_text += f"<span style='color:#3498db'>[{type_letter}] Target:</span> {item['target']}{extra}<br>"
                for idx_f, fpath in enumerate(fakes):
                    if len(fakes) > 1:
                        branch = "└─" if idx_f == len(fakes) - 1 else "├─"
                        prefix = f"&nbsp;&nbsp;{branch} Link:"
                    else:
                        prefix = "Link:"
                    paths_text += f"<span style='color:#9b59b6'>{prefix}</span> {fpath}<br>"
            paths_text += "</html>"
            
            paths_lbl = QLabel(paths_text)
            paths_lbl.setTextFormat(Qt.TextFormat.RichText)
            paths_lbl.setWordWrap(True)
            paths_lbl.setStyleSheet(f"color: {CP_SUBTEXT}; font-size: 8pt; border: none; padding-top: 5px;")
            info_layout.addWidget(paths_lbl)
            
            item_layout.addLayout(info_layout, stretch=1)

            # Buttons
            btn_layout = QHBoxLayout()
            btn_layout.setSpacing(6)
            
            # Helper to create inline SVG icons
            from PyQt6.QtGui import QPixmap
            def create_svg_icon(svg_data, color):
                # Replace fill/stroke colors in the SVG dynamically if needed
                colored_svg = svg_data.replace("currentColor", color)
                pm = QPixmap()
                pm.loadFromData(colored_svg.encode('utf-8'), "svg")
                return QIcon(pm)

            # Icon sizes
            icon_sz = QSize(16, 16)
            btn_sz = QSize(32, 32)

            # Raw SVGs
            # Link/Fix SVG
            link_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"></path>
                <path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"></path>
            </svg>"""

            # Sync SVG
            sync_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M21.5 2v6h-6M21.34 15.57a10 10 0 1 1-.57-8.38l5.67-5.67"></path>
            </svg>"""

            # Folder Open SVG
            folder_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"></path>
            </svg>"""

            # Edit SVG
            edit_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"></path>
                <path d="M18.5 2.5a2.121 2.121 0 1 1 3 3L12 15l-4 1 1-4 9.5-9.5z"></path>
            </svg>"""

            # Delete/Trash SVG
            trash_svg = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <polyline points="3 6 5 6 21 6"></polyline>
                <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"></path>
                <line x1="10" y1="11" x2="10" y2="17"></line>
                <line x1="14" y1="11" x2="14" y2="17"></line>
            </svg>"""

            if status_text not in ("Working", "Copied"):
                fix_btn = QPushButton()
                fix_btn.setFixedSize(btn_sz)
                fix_btn.setIcon(create_svg_icon(link_svg, CP_CYAN))
                fix_btn.setIconSize(icon_sz)
                fix_btn.setToolTip("Fix / Create Link")
                fix_btn.setStyleSheet(f"""
                    QPushButton {{ border-color: {CP_CYAN}; background-color: {CP_DIM}; }}
                    QPushButton:hover {{ background-color: {CP_CYAN}; }}
                """)
                # Re-color icon to black when hovered
                fix_btn.enterEvent = lambda event, b=fix_btn: b.setIcon(create_svg_icon(link_svg, "#000000"))
                fix_btn.leaveEvent = lambda event, b=fix_btn: b.setIcon(create_svg_icon(link_svg, CP_CYAN))
                fix_btn.clicked.connect(lambda checked, idx=i: self.create_link(idx))
                btn_layout.addWidget(fix_btn)

            if link_entry.get("copy_mode", False) and status_text != "Copied":
                sync_target_btn = QPushButton()
                sync_target_btn.setFixedSize(btn_sz)
                sync_target_btn.setIcon(create_svg_icon(sync_svg, CP_GREEN))
                sync_target_btn.setIconSize(icon_sz)
                sync_target_btn.setToolTip("Sync back to Target")
                sync_target_btn.setStyleSheet(f"""
                    QPushButton {{ border-color: {CP_GREEN}; background-color: {CP_DIM}; }}
                    QPushButton:hover {{ background-color: {CP_GREEN}; }}
                """)
                sync_target_btn.enterEvent = lambda event, b=sync_target_btn: b.setIcon(create_svg_icon(sync_svg, "#000000"))
                sync_target_btn.leaveEvent = lambda event, b=sync_target_btn: b.setIcon(create_svg_icon(sync_svg, CP_GREEN))
                sync_target_btn.clicked.connect(lambda checked, idx=i: self.sync_back_to_target(idx))
                btn_layout.addWidget(sync_target_btn)

            # Open Both Button
            open_btn = QPushButton()
            open_btn.setFixedSize(btn_sz)
            open_btn.setIcon(create_svg_icon(folder_svg, "#9b59b6"))
            open_btn.setIconSize(icon_sz)
            open_btn.setToolTip("Open Folders")
            open_btn.setStyleSheet(f"""
                QPushButton {{ border-color: #9b59b6; background-color: {CP_DIM}; }}
                QPushButton:hover {{ background-color: #9b59b6; }}
            """)
            open_btn.enterEvent = lambda event, b=open_btn: b.setIcon(create_svg_icon(folder_svg, "#000000"))
            open_btn.leaveEvent = lambda event, b=open_btn: b.setIcon(create_svg_icon(folder_svg, "#9b59b6"))
            open_btn.clicked.connect(lambda checked, idx=i: self.open_both_folders(idx))
            btn_layout.addWidget(open_btn)

            edit_btn = QPushButton()
            edit_btn.setFixedSize(btn_sz)
            edit_btn.setIcon(create_svg_icon(edit_svg, CP_ORANGE))
            edit_btn.setIconSize(icon_sz)
            edit_btn.setToolTip("Edit Entry")
            edit_btn.setStyleSheet(f"""
                QPushButton {{ border-color: {CP_ORANGE}; background-color: {CP_DIM}; }}
                QPushButton:hover {{ background-color: {CP_ORANGE}; }}
            """)
            edit_btn.enterEvent = lambda event, b=edit_btn: b.setIcon(create_svg_icon(edit_svg, "#000000"))
            edit_btn.leaveEvent = lambda event, b=edit_btn: b.setIcon(create_svg_icon(edit_svg, CP_ORANGE))
            edit_btn.clicked.connect(lambda checked, idx=i: self.edit_link(idx))
            btn_layout.addWidget(edit_btn)

            del_btn = QPushButton()
            del_btn.setFixedSize(btn_sz)
            del_btn.setIcon(create_svg_icon(trash_svg, CP_RED))
            del_btn.setIconSize(icon_sz)
            del_btn.setToolTip("Delete Entry")
            del_btn.setStyleSheet(f"""
                QPushButton {{ border-color: {CP_RED}; background-color: {CP_DIM}; }}
                QPushButton:hover {{ background-color: {CP_RED}; }}
            """)
            del_btn.enterEvent = lambda event, b=del_btn: b.setIcon(create_svg_icon(trash_svg, "#ffffff"))
            del_btn.leaveEvent = lambda event, b=del_btn: b.setIcon(create_svg_icon(trash_svg, CP_RED))
            del_btn.clicked.connect(lambda checked, idx=i: self.delete_link(idx))
            btn_layout.addWidget(del_btn)

            item_layout.addLayout(btn_layout)
            self.scroll_layout.addWidget(item_frame)

        self.scroll_layout.addStretch()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(APP_ICON_FILE))
    app.setStyleSheet(STYLESHEET)
    window = SymlinkManager()
    window.show()
    sys.exit(app.exec())

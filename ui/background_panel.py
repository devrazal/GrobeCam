"""
GrobeCam — Background Panel (v2 — Premium)
Scrollable sidebar with background selection: quick actions, image/video library, color picker.
"""

import os
import shutil
import cv2
import numpy as np

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QGridLayout, QFileDialog, QColorDialog,
    QFrame, QSizePolicy
)
from PyQt6.QtCore import Qt, pyqtSignal, QThread, pyqtSlot
from PyQt6.QtGui import QPixmap, QImage, QColor, QFont, QLinearGradient, QPainter, QBrush

BACKGROUNDS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "backgrounds")
VIDEO_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm"}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


class ThumbnailLoader(QThread):
    """Background thread to load thumbnails without blocking the UI."""
    thumbnail_ready = pyqtSignal(str, QPixmap)

    def __init__(self, path: str, size: tuple = (120, 68)):
        super().__init__()
        self._path = path
        self._size = size

    def run(self):
        try:
            ext = os.path.splitext(self._path)[1].lower()
            if ext in VIDEO_EXTENSIONS:
                cap = cv2.VideoCapture(self._path)
                ret, frame = cap.read()
                cap.release()
                if not ret:
                    return
            else:
                frame = cv2.imread(self._path)
                if frame is None:
                    return

            th, tw = self._size[1], self._size[0]
            frame_resized = cv2.resize(frame, (tw, th))
            rgb = cv2.cvtColor(frame_resized, cv2.COLOR_BGR2RGB)
            img = QImage(rgb.data, tw, th, tw * 3, QImage.Format.Format_RGB888)
            pixmap = QPixmap.fromImage(img)
            self.thumbnail_ready.emit(self._path, pixmap)
        except Exception:
            pass


class ThumbCard(QWidget):
    """A clickable thumbnail card for the background grid."""
    clicked = pyqtSignal(str)

    def __init__(self, path: str, parent=None):
        super().__init__(parent)
        self._path = path
        self._selected = False
        self.setFixedSize(120, 76)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(os.path.basename(path))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._img_label = QLabel()
        self._img_label.setFixedSize(120, 76)
        self._img_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._img_label.setStyleSheet("""
            QLabel {
                background-color: #1c1c2e;
                border-radius: 8px;
                border: 2px solid #2e2e48;
                color: #404060;
                font-size: 10px;
            }
        """)
        self._img_label.setText("⏳")
        layout.addWidget(self._img_label)

        # Video badge overlay
        ext = os.path.splitext(path)[1].lower()
        if ext in VIDEO_EXTENSIONS:
            badge = QLabel("▶", self)
            badge.setStyleSheet(
                "background: #7c3aed; color: white; border-radius: 8px;"
                "font-size: 9px; font-weight: 700; padding: 2px 5px;"
            )
            badge.setFixedSize(20, 18)
            badge.move(5, 5)

    def set_pixmap(self, pixmap: QPixmap):
        self._img_label.setPixmap(pixmap.scaled(
            120, 76,
            Qt.AspectRatioMode.KeepAspectRatioByExpanding,
            Qt.TransformationMode.SmoothTransformation
        ))
        self._img_label.setText("")

    def set_selected(self, selected: bool):
        self._selected = selected
        border = "#7c3aed" if selected else "#2e2e48"
        glow = "border: 2px solid #7c3aed;" if selected else "border: 2px solid #2e2e48;"
        self._img_label.setStyleSheet(f"""
            QLabel {{
                background-color: #1c1c2e;
                border-radius: 8px;
                {glow}
                color: #404060;
                font-size: 10px;
            }}
        """)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self._path)


class BackgroundPanel(QWidget):
    """
    Premium sidebar panel for background selection.
    Emits signals when user picks a background type/file.
    """

    bg_none        = pyqtSignal()
    bg_blur_light  = pyqtSignal()
    bg_blur_medium = pyqtSignal()
    bg_blur_heavy  = pyqtSignal()
    bg_green       = pyqtSignal()
    bg_image       = pyqtSignal(str)
    bg_video       = pyqtSignal(str)
    bg_color       = pyqtSignal(tuple)

    PRESET_COLORS = [
        ("#0a0a0a", "Black"),
        ("#f0f0f0", "White"),
        ("#1e2130", "Midnight"),
        ("#0f2744", "Navy"),
        ("#0f3320", "Forest"),
        ("#3d0f1f", "Burgundy"),
        ("#1a1040", "Deep Purple"),
        ("#1e1e2e", "Charcoal"),
    ]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("bg_panel")
        self.setMinimumWidth(210)
        self.setMaximumWidth(300)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
        self.setStyleSheet("background-color: #12121f;")

        self._thumb_cards: dict = {}
        self._loaders: list = []
        self._selected_path = ""

        self._build_ui()
        self._load_backgrounds()

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------

    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # ── Header ─────────────────────────────────────────────────
        header = QWidget()
        header.setFixedHeight(52)
        header.setStyleSheet("""
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                stop:0 #1a0a30, stop:1 #12121f);
            border-bottom: 1px solid #1e1e32;
        """)
        hrow = QHBoxLayout(header)
        hrow.setContentsMargins(14, 0, 14, 0)

        icon_lbl = QLabel("🖼")
        icon_lbl.setStyleSheet("font-size: 18px; background: transparent;")
        hrow.addWidget(icon_lbl)

        title_lbl = QLabel("BACKGROUNDS")
        title_lbl.setStyleSheet("""
            color: #9d5cff;
            font-size: 11px;
            font-weight: 700;
            letter-spacing: 2px;
            background: transparent;
            padding-left: 6px;
        """)
        hrow.addWidget(title_lbl)
        hrow.addStretch()
        outer.addWidget(header)

        # ── Scrollable content ─────────────────────────────────────
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        content = QWidget()
        content.setStyleSheet("background: transparent;")
        self._content_layout = QVBoxLayout(content)
        self._content_layout.setContentsMargins(10, 12, 10, 10)
        self._content_layout.setSpacing(12)

        scroll.setWidget(content)
        outer.addWidget(scroll)

        # ── Quick Actions ──────────────────────────────────────────
        self._add_section_header("⚡  Quick Actions")

        quick_grid = QGridLayout()
        quick_grid.setSpacing(6)
        quick_grid.setContentsMargins(0, 0, 0, 0)

        def make_quick(label, callback):
            btn = QPushButton(label)
            btn.setObjectName("bg_quick")
            btn.setCheckable(True)
            btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            btn.setFixedHeight(36)
            btn.clicked.connect(callback)
            return btn

        self._btn_none        = make_quick("🎥  None",        self._on_none)
        self._btn_blur_light  = make_quick("💨  Blur Light",  self._on_blur_light)
        self._btn_blur_med    = make_quick("💨  Blur Med",    self._on_blur_medium)
        self._btn_blur_heavy  = make_quick("💨  Blur Heavy",  self._on_blur_heavy)
        self._btn_green       = make_quick("🟢  Green Screen",self._on_green)

        self._quick_btns = [
            self._btn_none, self._btn_blur_light,
            self._btn_blur_med, self._btn_blur_heavy, self._btn_green
        ]

        quick_grid.addWidget(self._btn_none, 0, 0, 1, 2)
        quick_grid.addWidget(self._btn_blur_light,  1, 0)
        quick_grid.addWidget(self._btn_blur_med,    1, 1)
        quick_grid.addWidget(self._btn_blur_heavy,  2, 0)
        quick_grid.addWidget(self._btn_green,       2, 1)
        self._content_layout.addLayout(quick_grid)

        # ── Divider ────────────────────────────────────────────────
        self._content_layout.addWidget(self._make_divider())

        # ── My Backgrounds ─────────────────────────────────────────
        self._add_section_header("📂  My Backgrounds")

        add_btn = QPushButton("＋  Add Image or Video")
        add_btn.setObjectName("flat")
        add_btn.setFixedHeight(36)
        add_btn.clicked.connect(self._add_background_file)
        self._content_layout.addWidget(add_btn)

        grid_container = QWidget()
        grid_container.setStyleSheet("background: transparent;")
        self._thumb_grid = QGridLayout(grid_container)
        self._thumb_grid.setSpacing(6)
        self._thumb_grid.setAlignment(
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
        )
        self._content_layout.addWidget(grid_container)

        self._no_bg_lbl = QLabel("No backgrounds yet.\nClick + to add images.")
        self._no_bg_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._no_bg_lbl.setStyleSheet(
            "color: #2e2e4a; font-size: 11px; font-style: italic;"
            "background: #181828; border: 1px dashed #252545;"
            "border-radius: 8px; padding: 20px 10px;"
        )
        self._content_layout.addWidget(self._no_bg_lbl)

        # ── Divider ────────────────────────────────────────────────
        self._content_layout.addWidget(self._make_divider())

        # ── Solid Color ────────────────────────────────────────────
        self._add_section_header("🎨  Solid Color")

        swatches_row = QHBoxLayout()
        swatches_row.setSpacing(5)
        swatches_row.setContentsMargins(0, 0, 0, 0)
        for hex_color, name in self.PRESET_COLORS:
            btn = QPushButton()
            btn.setObjectName("swatch")
            btn.setToolTip(name)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {hex_color};
                    border-radius: 14px;
                    border: 2px solid #333355;
                    min-width: 28px; max-width: 28px;
                    min-height: 28px; max-height: 28px;
                }}
                QPushButton:hover {{
                    border: 2px solid #9d5cff;
                }}
            """)
            r, g, b = self._hex_to_rgb(hex_color)
            btn.clicked.connect(lambda checked, rgb=(r, g, b): self._on_color(rgb))
            swatches_row.addWidget(btn)

        swatches_row.addStretch()
        self._content_layout.addLayout(swatches_row)

        custom_btn = QPushButton("🎨  Custom Color…")
        custom_btn.setObjectName("bg_quick")
        custom_btn.setFixedHeight(36)
        custom_btn.clicked.connect(self._pick_custom_color)
        self._content_layout.addWidget(custom_btn)

        self._content_layout.addStretch()

    def _add_section_header(self, text: str):
        lbl = QLabel(text)
        lbl.setStyleSheet("""
            QLabel {
                color: #4a4a6a;
                font-size: 10px;
                font-weight: 700;
                letter-spacing: 1.2px;
                padding: 2px 0;
                background: transparent;
            }
        """)
        self._content_layout.addWidget(lbl)

    def _make_divider(self) -> QFrame:
        div = QFrame()
        div.setFrameShape(QFrame.Shape.HLine)
        div.setStyleSheet(
            "background: #1e1e32; max-height: 1px; border: none; margin: 2px 0;"
        )
        return div

    def _hex_to_rgb(self, hex_color: str) -> tuple:
        h = hex_color.lstrip("#")
        return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))

    # ------------------------------------------------------------------
    # Thumbnail loading
    # ------------------------------------------------------------------

    def _load_backgrounds(self):
        os.makedirs(BACKGROUNDS_DIR, exist_ok=True)
        files = []
        for fname in sorted(os.listdir(BACKGROUNDS_DIR)):
            ext = os.path.splitext(fname)[1].lower()
            if ext in IMAGE_EXTENSIONS or ext in VIDEO_EXTENSIONS:
                files.append(os.path.join(BACKGROUNDS_DIR, fname))

        if files:
            self._no_bg_lbl.setVisible(False)
        for i, path in enumerate(files):
            self._add_thumb_card(path, i)

    def _add_thumb_card(self, path: str, index: int):
        if path in self._thumb_cards:
            return
        self._no_bg_lbl.setVisible(False)
        card = ThumbCard(path)
        card.clicked.connect(self._on_bg_file_clicked)
        row = index // 2
        col = index % 2
        self._thumb_grid.addWidget(card, row, col)
        self._thumb_cards[path] = card

        loader = ThumbnailLoader(path)
        loader.thumbnail_ready.connect(self._on_thumbnail_ready)
        loader.start()
        self._loaders.append(loader)

    @pyqtSlot(str, QPixmap)
    def _on_thumbnail_ready(self, path: str, pixmap: QPixmap):
        if path in self._thumb_cards:
            self._thumb_cards[path].set_pixmap(pixmap)

    def _add_background_file(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Select Background",
            os.path.expanduser("~/Pictures"),
            "Media Files (*.jpg *.jpeg *.png *.webp *.bmp *.mp4 *.mov *.avi *.mkv)"
        )
        for path in paths:
            if os.path.isfile(path):
                dest = os.path.join(BACKGROUNDS_DIR, os.path.basename(path))
                if not os.path.exists(dest):
                    shutil.copy2(path, dest)
                count = len(self._thumb_cards)
                self._add_thumb_card(dest, count)

    # ------------------------------------------------------------------
    # Signal emitters
    # ------------------------------------------------------------------

    def _clear_quick_selection(self):
        for btn in self._quick_btns:
            btn.setChecked(False)
        for card in self._thumb_cards.values():
            card.set_selected(False)

    def _on_none(self):
        self._clear_quick_selection()
        self._btn_none.setChecked(True)
        self.bg_none.emit()

    def _on_blur_light(self):
        self._clear_quick_selection()
        self._btn_blur_light.setChecked(True)
        self.bg_blur_light.emit()

    def _on_blur_medium(self):
        self._clear_quick_selection()
        self._btn_blur_med.setChecked(True)
        self.bg_blur_medium.emit()

    def _on_blur_heavy(self):
        self._clear_quick_selection()
        self._btn_blur_heavy.setChecked(True)
        self.bg_blur_heavy.emit()

    def _on_green(self):
        self._clear_quick_selection()
        self._btn_green.setChecked(True)
        self.bg_green.emit()

    def _on_bg_file_clicked(self, path: str):
        self._clear_quick_selection()
        self._selected_path = path
        if path in self._thumb_cards:
            self._thumb_cards[path].set_selected(True)
        ext = os.path.splitext(path)[1].lower()
        if ext in VIDEO_EXTENSIONS:
            self.bg_video.emit(path)
        else:
            self.bg_image.emit(path)

    def _on_color(self, rgb: tuple):
        self._clear_quick_selection()
        self.bg_color.emit(rgb)

    def _pick_custom_color(self):
        color = QColorDialog.getColor(
            QColor(80, 80, 120), self, "Choose Background Color"
        )
        if color.isValid():
            rgb = (color.red(), color.green(), color.blue())
            self._clear_quick_selection()
            self.bg_color.emit(rgb)

    def select_blur_medium(self):
        """Programmatically select medium blur (used for default startup)."""
        self._on_blur_medium()

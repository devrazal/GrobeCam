"""
GrobeCam — QSS Stylesheet (v2 — Premium Redesign)
Refined dark theme with gradient accents, glassmorphism cards,
smooth transitions, and polished typography.
"""

STYLESHEET = """
/* ================================================================
   GrobeCam v2 — Deep Space Dark Theme
   Base: #12121f  |  Surface: #1c1c2e  |  Card: #252538
   Accent: #7c3aed  |  Accent2: #06b6d4 (cyan)
   ================================================================ */

/* ── Base ─────────────────────────────────────────────────────── */
QMainWindow, QDialog {
    background-color: #12121f;
    color: #cdd6f4;
}

QWidget {
    background-color: #12121f;
    color: #cdd6f4;
    font-family: "Segoe UI", "Inter", "Arial", sans-serif;
    font-size: 13px;
}

/* ── Panels & Frames ──────────────────────────────────────────── */
QFrame#panel {
    background-color: #1c1c2e;
    border-radius: 12px;
    border: 1px solid #2a2a42;
}

QFrame#card {
    background-color: #252538;
    border-radius: 10px;
    border: 1px solid #333355;
}

QGroupBox {
    background-color: #1c1c2e;
    border: 1px solid #2e2e48;
    border-radius: 10px;
    margin-top: 16px;
    padding-top: 10px;
    font-weight: 600;
    color: #7a7a9a;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 2px 8px;
    background-color: #1c1c2e;
    color: #9a6fcc;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1px;
}

/* ── Buttons ──────────────────────────────────────────────────── */
QPushButton {
    background-color: #252538;
    color: #b0b8d8;
    border: 1px solid #333355;
    border-radius: 8px;
    padding: 7px 16px;
    font-size: 13px;
    font-weight: 500;
    min-height: 32px;
}

QPushButton:hover {
    background-color: #2e2e48;
    border-color: #5a3aad;
    color: #e0e8ff;
}

QPushButton:pressed {
    background-color: #6d28d9;
    border-color: #6d28d9;
    color: white;
}

QPushButton:disabled {
    background-color: #181828;
    color: #404060;
    border-color: #222236;
}

/* Primary — Purple gradient */
QPushButton#primary {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #7c3aed, stop:1 #6d28d9);
    color: white;
    border: none;
    font-weight: 700;
    font-size: 13px;
    border-radius: 8px;
}

QPushButton#primary:hover {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #8b4cf0, stop:1 #7c3aed);
    border: none;
}

QPushButton#primary:pressed {
    background-color: #5b21b6;
    border: none;
}

/* Danger — Red */
QPushButton#danger {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #dc2626, stop:1 #b91c1c);
    color: white;
    border: none;
    font-weight: 700;
    border-radius: 8px;
}

QPushButton#danger:hover {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #ef4444, stop:1 #dc2626);
    border: none;
}

QPushButton#danger:pressed {
    background-color: #991b1b;
    border: none;
}

/* Success — Green */
QPushButton#success {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #059669, stop:1 #047857);
    color: white;
    border: none;
    font-weight: 700;
    border-radius: 8px;
}

QPushButton#success:hover {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #10b981, stop:1 #059669);
    border: none;
}

/* Flat dashed */
QPushButton#flat {
    background-color: transparent;
    border: 1px dashed #333355;
    color: #6a6a8a;
    border-radius: 8px;
}

QPushButton#flat:hover {
    background-color: #1e1e34;
    border-color: #7c3aed;
    color: #cdd6f4;
}

/* Background quick-select buttons */
QPushButton#bg_quick {
    background-color: #1e1e30;
    color: #9090b8;
    border: 1px solid #2e2e48;
    border-radius: 8px;
    padding: 7px 10px;
    font-size: 12px;
    font-weight: 500;
}

QPushButton#bg_quick:hover {
    background-color: #272742;
    border-color: #7c3aed;
    color: #e0e0ff;
}

QPushButton#bg_quick:pressed,
QPushButton#bg_quick:checked {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #7c3aed, stop:1 #5b21b6);
    color: white;
    border-color: #7c3aed;
}

/* Color swatch buttons */
QPushButton#swatch {
    border-radius: 16px;
    border: 2px solid transparent;
    min-width: 32px;
    max-width: 32px;
    min-height: 32px;
    max-height: 32px;
    padding: 0;
}

QPushButton#swatch:hover {
    border: 3px solid #9d5cff;
}

/* Mobile camera connect button */
QPushButton#mobile_btn {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #0891b2, stop:1 #0e7490);
    color: white;
    border: none;
    font-weight: 700;
    border-radius: 8px;
    font-size: 12px;
}

QPushButton#mobile_btn:hover {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #06b6d4, stop:1 #0891b2);
}

/* ── Tabs ─────────────────────────────────────────────────────── */
QTabWidget::pane {
    border: 1px solid #2a2a42;
    border-radius: 10px;
    background-color: #1c1c2e;
    top: -1px;
}

QTabWidget::tab-bar {
    alignment: left;
}

QTabBar::tab {
    background-color: #12121f;
    color: #606080;
    border: 1px solid #252538;
    border-bottom: none;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
    padding: 9px 14px;
    min-width: 75px;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.3px;
}

QTabBar::tab:selected {
    background-color: #1c1c2e;
    color: #cdd6f4;
    border-bottom: 2px solid #7c3aed;
    font-weight: 700;
}

QTabBar::tab:hover:!selected {
    background-color: #1c1c2e;
    color: #aaaacc;
    border-color: #333355;
}

/* ── Sliders ──────────────────────────────────────────────────── */
QSlider::groove:horizontal {
    background-color: #252538;
    height: 6px;
    border-radius: 3px;
}

QSlider::sub-page:horizontal {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #7c3aed, stop:1 #06b6d4);
    height: 6px;
    border-radius: 3px;
}

QSlider::add-page:horizontal {
    background-color: #252538;
    height: 6px;
    border-radius: 3px;
}

QSlider::handle:horizontal {
    background-color: #9d5cff;
    border: 2px solid #7c3aed;
    width: 18px;
    height: 18px;
    border-radius: 9px;
    margin: -6px 0;
}

QSlider::handle:horizontal:hover {
    background-color: #b07aff;
    border-color: #9d5cff;
}

/* ── Progress Bars ────────────────────────────────────────────── */
QProgressBar {
    background-color: #252538;
    border: none;
    border-radius: 5px;
    height: 8px;
    text-align: center;
    color: transparent;
}

QProgressBar::chunk {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #7c3aed, stop:1 #06b6d4);
    border-radius: 5px;
}

QProgressBar#danger_bar::chunk {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #dc2626, stop:1 #b91c1c);
}

QProgressBar#warning_bar::chunk {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #d97706, stop:1 #b45309);
}

QProgressBar#calib_bar::chunk {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #06b6d4, stop:1 #0891b2);
}

/* ── Labels ───────────────────────────────────────────────────── */
QLabel {
    color: #cdd6f4;
    background-color: transparent;
}

QLabel#section_header {
    color: #6060a0;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1.5px;
    padding: 4px 0 2px 0;
}

QLabel#stat_value {
    color: #cdd6f4;
    font-size: 18px;
    font-weight: 700;
}

QLabel#stat_label {
    color: #404060;
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 0.8px;
}

QLabel#hint {
    color: #484868;
    font-size: 11px;
    font-style: italic;
    line-height: 1.5;
}

QLabel#badge_live {
    color: #10b981;
    font-size: 11px;
    font-weight: 700;
    background-color: #0a1f16;
    border: 1px solid #059669;
    border-radius: 4px;
    padding: 2px 6px;
}

QLabel#badge_rec {
    color: #ef4444;
    font-size: 11px;
    font-weight: 700;
    background-color: #1f0a0a;
    border: 1px solid #dc2626;
    border-radius: 4px;
    padding: 2px 6px;
}

QLabel#model_badge {
    color: #9d5cff;
    font-size: 11px;
    font-weight: 700;
    background-color: #180c2e;
    border: 1px solid #5b21b6;
    border-radius: 4px;
    padding: 2px 8px;
}

/* ── CheckBox & RadioButton ───────────────────────────────────── */
QCheckBox {
    color: #b0b8d8;
    spacing: 9px;
    font-size: 13px;
}

QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border-radius: 5px;
    border: 2px solid #333355;
    background-color: #1c1c2e;
}

QCheckBox::indicator:checked {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #7c3aed, stop:1 #5b21b6);
    border-color: #7c3aed;
}

QCheckBox::indicator:hover {
    border-color: #7c3aed;
}

QRadioButton {
    color: #b0b8d8;
    spacing: 9px;
    font-size: 13px;
}

QRadioButton::indicator {
    width: 16px;
    height: 16px;
    border-radius: 8px;
    border: 2px solid #333355;
    background-color: #1c1c2e;
}

QRadioButton::indicator:checked {
    background-color: #7c3aed;
    border-color: #9d5cff;
}

QRadioButton::indicator:hover {
    border-color: #7c3aed;
}

/* ── ComboBox ─────────────────────────────────────────────────── */
QComboBox {
    background-color: #1e1e32;
    color: #cdd6f4;
    border: 1px solid #2e2e4a;
    border-radius: 8px;
    padding: 6px 12px;
    min-height: 30px;
    font-size: 13px;
}

QComboBox:hover {
    border-color: #5b3aad;
    background-color: #252540;
}

QComboBox:focus {
    border-color: #7c3aed;
}

QComboBox::drop-down {
    border: none;
    width: 24px;
}

QComboBox::down-arrow {
    image: none;
    border-left: 5px solid transparent;
    border-right: 5px solid transparent;
    border-top: 6px solid #7c3aed;
    margin-right: 6px;
}

QComboBox QAbstractItemView {
    background-color: #1e1e32;
    color: #cdd6f4;
    border: 1px solid #2e2e4a;
    border-radius: 8px;
    selection-background-color: #7c3aed;
    selection-color: white;
    padding: 4px;
    outline: none;
}

/* ── ScrollBar ────────────────────────────────────────────────── */
QScrollArea {
    border: none;
    background-color: transparent;
}

QScrollBar:vertical {
    background-color: #12121f;
    width: 6px;
    border-radius: 3px;
    margin: 0;
}

QScrollBar::handle:vertical {
    background-color: #2e2e4a;
    border-radius: 3px;
    min-height: 30px;
}

QScrollBar::handle:vertical:hover {
    background-color: #7c3aed;
}

QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical { height: 0; }

QScrollBar::add-page:vertical,
QScrollBar::sub-page:vertical { background: none; }

QScrollBar:horizontal {
    background-color: #12121f;
    height: 6px;
    border-radius: 3px;
}

QScrollBar::handle:horizontal {
    background-color: #2e2e4a;
    border-radius: 3px;
    min-width: 30px;
}

QScrollBar::handle:horizontal:hover {
    background-color: #7c3aed;
}

QScrollBar::add-line:horizontal,
QScrollBar::sub-line:horizontal { width: 0; }

/* ── Menu Bar & Menus ─────────────────────────────────────────── */
QMenuBar {
    background-color: #0e0e1c;
    color: #9090b8;
    border-bottom: 1px solid #1e1e32;
    padding: 2px 4px;
    font-size: 13px;
}

QMenuBar::item {
    padding: 5px 12px;
    border-radius: 6px;
}

QMenuBar::item:selected {
    background-color: #252538;
    color: #e0e8ff;
}

QMenu {
    background-color: #1c1c2e;
    color: #cdd6f4;
    border: 1px solid #2e2e48;
    border-radius: 10px;
    padding: 6px;
    font-size: 13px;
}

QMenu::item {
    padding: 8px 22px;
    border-radius: 6px;
}

QMenu::item:selected {
    background-color: #7c3aed;
    color: white;
}

QMenu::separator {
    height: 1px;
    background-color: #2e2e48;
    margin: 5px 12px;
}

/* ── Status Bar ───────────────────────────────────────────────── */
QStatusBar {
    background-color: #0e0e1c;
    color: #404060;
    border-top: 1px solid #1e1e32;
    font-size: 11px;
    min-height: 30px;
}

QStatusBar::item {
    border: none;
}

/* ── Tooltips ─────────────────────────────────────────────────── */
QToolTip {
    background-color: #1c1c2e;
    color: #cdd6f4;
    border: 1px solid #3a3a5e;
    border-radius: 8px;
    padding: 6px 10px;
    font-size: 12px;
}

/* ── Splitter ─────────────────────────────────────────────────── */
QSplitter::handle {
    background-color: #1a1a2e;
    width: 2px;
}

QSplitter::handle:hover {
    background-color: #7c3aed;
}

/* ── LineEdit ─────────────────────────────────────────────────── */
QLineEdit {
    background-color: #1e1e32;
    color: #cdd6f4;
    border: 1px solid #2e2e4a;
    border-radius: 8px;
    padding: 7px 12px;
    font-size: 13px;
}

QLineEdit:focus {
    border-color: #7c3aed;
    background-color: #22223a;
}

QLineEdit::placeholder {
    color: #404060;
}

/* ── Thumbnail cards (background panel) ───────────────────────── */
QLabel#thumb_card {
    border-radius: 8px;
    border: 2px solid transparent;
}

QLabel#thumb_card:hover {
    border-color: #7c3aed;
}

/* ── Splash ───────────────────────────────────────────────────── */
QSplashScreen {
    background-color: #12121f;
}

/* ── Mobile badge ─────────────────────────────────────────────── */
QLabel#mobile_info {
    background-color: #0c1a22;
    border: 1px solid #0e4a6a;
    border-radius: 8px;
    color: #67e8f9;
    font-size: 11px;
    padding: 8px;
    line-height: 1.6;
}
"""

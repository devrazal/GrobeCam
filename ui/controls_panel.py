"""
GrobeCam — Controls Panel
Tabbed panel with 3 tabs: Adjustments, Performance, Output.
"""

import os

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QSlider, QCheckBox, QRadioButton, QButtonGroup, QProgressBar,
    QTabWidget, QComboBox, QGroupBox, QFileDialog, QSizePolicy,
    QSpacerItem, QFrame, QLineEdit, QListView, QScrollArea
)
from PyQt6.QtCore import Qt, pyqtSignal, QTimer, QSettings
from PyQt6.QtGui import QFont


def make_label(text: str, small: bool = False, muted: bool = False) -> QLabel:
    lbl = QLabel(text)
    color = "#585878" if muted else "#cdd6f4"
    size = "11px" if small else "13px"
    lbl.setStyleSheet(f"color: {color}; font-size: {size}; background: transparent;")
    return lbl


class SliderRow(QWidget):
    """A slider with label and live value display."""
    value_changed = pyqtSignal(int)

    def __init__(self, label: str, min_val: int, max_val: int,
                 default: int, suffix: str = "", parent=None):
        super().__init__(parent)
        self.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 4)
        layout.setSpacing(4)

        # Top row: label + value
        top = QHBoxLayout()
        self._lbl = make_label(label)
        self._val_lbl = QLabel(f"{default}{suffix}")
        self._val_lbl.setStyleSheet(
            "color: #7c3aed; font-weight: 700; font-size: 13px; background: transparent;"
        )
        top.addWidget(self._lbl)
        top.addStretch()
        top.addWidget(self._val_lbl)
        layout.addLayout(top)

        # Slider
        self._slider = QSlider(Qt.Orientation.Horizontal)
        self._slider.setMinimum(min_val)
        self._slider.setMaximum(max_val)
        self._slider.setValue(default)
        self._slider.setFixedHeight(20)
        self._slider.valueChanged.connect(self._on_change)
        layout.addWidget(self._slider)

        self._suffix = suffix

    def _on_change(self, value: int):
        self._val_lbl.setText(f"{value}{self._suffix}")
        self.value_changed.emit(value)

    def value(self) -> int:
        return self._slider.value()

    def set_value(self, v: int):
        self._slider.setValue(v)


class ControlsPanel(QWidget):
    """
    Tabbed control panel with:
      Tab 1 — Adjustments: sliders for feather, smoothing, sensitivity, color match, mirror
      Tab 2 — Performance: quality radio buttons, CPU/RAM bars, auto-quality
      Tab 3 — Output: virtual camera toggle, recording, camera/resolution selection
    """

    # Signals
    feather_changed = pyqtSignal(int)
    smoothing_changed = pyqtSignal(float)
    sensitivity_changed = pyqtSignal(float)
    color_match_changed = pyqtSignal(bool)
    mirror_changed = pyqtSignal(bool)

    quality_changed = pyqtSignal(str)
    auto_quality_changed = pyqtSignal(bool)

    vcam_toggle_requested = pyqtSignal(bool)
    record_toggle_requested = pyqtSignal(bool)
    output_folder_changed = pyqtSignal(str)
    camera_index_changed = pyqtSignal(int)
    resolution_changed = pyqtSignal(int, int)

    # New accuracy signals
    model_changed = pyqtSignal(str)          # 'rvm' | 'mediapipe' | 'hsv'
    guided_filter_changed = pyqtSignal(bool) # edge refinement on/off
    optical_flow_changed = pyqtSignal(bool)  # temporal warp on/off
    calibrate_requested = pyqtSignal()       # start background calibration
    mobile_stream_requested = pyqtSignal(str)  # phone camera URL

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumWidth(280)
        self.setMaximumWidth(360)
        self.setStyleSheet("background-color: #1a1a2a;")

        self._recording = False
        self._vcam_active = False
        self._bg_calibrator_active = False  # True while calibration is running
        self._rec_timer = QTimer(self)
        self._rec_timer.timeout.connect(self._tick_rec_timer)
        self._rec_seconds = 0

        self._output_dir = os.path.abspath("./recordings")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Header
        header = QLabel("CONTROLS")
        header.setStyleSheet("""
            QLabel {
                background: #161622;
                color: #7c3aed;
                font-size: 11px;
                font-weight: 700;
                letter-spacing: 1.5px;
                padding: 14px 14px 12px 14px;
                border-bottom: 1px solid #2a2a3e;
            }
        """)
        layout.addWidget(header)

        # Tabs
        self._tabs = QTabWidget()
        self._tabs.setDocumentMode(False)
        layout.addWidget(self._tabs)

        self._build_adjustments_tab()
        self._build_performance_tab()
        self._build_output_tab()

    # ------------------------------------------------------------------
    # Tab 1: Adjustments
    # ------------------------------------------------------------------

    def _build_adjustments_tab(self):
        tab = QWidget()
        tab.setStyleSheet("background: #1a1a2a;")
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(12, 14, 12, 12)
        layout.setSpacing(12)

        # Feather slider
        self._feather_slider = SliderRow("Edge Feather", 1, 41, 21, "px")
        self._feather_slider.value_changed.connect(
            lambda v: self.feather_changed.emit(v if v % 2 == 1 else v + 1)
        )
        layout.addWidget(self._feather_slider)

        # Temporal smoothing slider (0–100 → 0.0–1.0)
        self._smooth_slider = SliderRow("Temporal Smoothing", 0, 100, 65, "%")
        self._smooth_slider.value_changed.connect(
            lambda v: self.smoothing_changed.emit(v / 100.0)
        )
        layout.addWidget(self._smooth_slider)

        # Sensitivity slider
        self._sens_slider = SliderRow("Mask Sensitivity", 0, 100, 70, "%")
        self._sens_slider.value_changed.connect(
            lambda v: self.sensitivity_changed.emit(v / 100.0)
        )
        layout.addWidget(self._sens_slider)

        # ── Divider ────────────────────────────────────────────────
        div = QFrame()
        div.setFrameShape(QFrame.Shape.HLine)
        div.setStyleSheet("background: #252538; max-height: 1px; border: none; margin: 4px 0;")
        layout.addWidget(div)

        # ── AI Model ────────────────────────────────────────────────
        ai_box = QGroupBox("AI Model")
        ai_box.setStyleSheet("""
            QGroupBox {
                background: #1c1c2e;
                border: 1px solid #2e2e48;
                border-radius: 10px;
                margin-top: 18px;
                padding-top: 14px;
                padding-left: 8px;
                padding-right: 8px;
                padding-bottom: 8px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top left;
                left: 10px;
                top: 2px;
                padding: 2px 8px;
                background: #1c1c2e;
                color: #9a6fcc;
                font-size: 10px;
                font-weight: 700;
                letter-spacing: 1px;
            }
        """)
        ai_layout = QVBoxLayout(ai_box)
        ai_layout.setSpacing(10)
        ai_layout.setContentsMargins(8, 22, 8, 8)

        # Model selector row
        model_row = QHBoxLayout()
        model_row.setSpacing(8)
        m_lbl = make_label("Model:")
        m_lbl.setFixedWidth(46)
        model_row.addWidget(m_lbl)
        self._model_combo = QComboBox()
        self._model_combo.setView(QListView())
        self._model_combo.addItem("🏆 RVM (Best Quality)", "rvm")
        self._model_combo.addItem("⚡ MediaPipe (Fast)", "mediapipe")
        self._model_combo.addItem("🔴 HSV Fallback (No AI)", "hsv")
        self._model_combo.currentIndexChanged.connect(
            lambda i: self.model_changed.emit(self._model_combo.itemData(i))
        )
        model_row.addWidget(self._model_combo, 1)
        ai_layout.addLayout(model_row)

        # Status label — separate row, own height
        self._model_status_lbl = QLabel("Loading best model...")
        self._model_status_lbl.setStyleSheet(
            "color: #585870; font-size: 11px; background: transparent;"
            "padding: 0px; margin: 0px;"
        )
        self._model_status_lbl.setFixedHeight(18)
        self._model_status_lbl.setWordWrap(False)
        ai_layout.addWidget(self._model_status_lbl)

        # Separator inside box
        inner_sep = QFrame()
        inner_sep.setFrameShape(QFrame.Shape.HLine)
        inner_sep.setStyleSheet("background: #252540; max-height: 1px; border: none;")
        ai_layout.addWidget(inner_sep)

        # Guided filter toggle
        self._chk_guided = QCheckBox("Guided Filter (sharp hair edges)")
        self._chk_guided.setChecked(True)
        self._chk_guided.setStyleSheet("color: #b0b8d8; font-size: 12px;")
        self._chk_guided.stateChanged.connect(
            lambda s: self.guided_filter_changed.emit(s == Qt.CheckState.Checked.value)
        )
        ai_layout.addWidget(self._chk_guided)

        # Optical flow toggle
        self._chk_optflow = QCheckBox("Optical Flow (no ghost trails)")
        self._chk_optflow.setChecked(True)
        self._chk_optflow.setStyleSheet("color: #b0b8d8; font-size: 12px;")
        self._chk_optflow.stateChanged.connect(
            lambda s: self.optical_flow_changed.emit(s == Qt.CheckState.Checked.value)
        )
        ai_layout.addWidget(self._chk_optflow)

        layout.addWidget(ai_box)

        # ── Background Calibration ──────────────────────────────────
        calib_box = QGroupBox("Background Calibration")
        calib_box.setStyleSheet("""
            QGroupBox {
                background: #1c1c2e;
                border: 1px solid #2e2e48;
                border-radius: 10px;
                margin-top: 18px;
                padding-top: 14px;
                padding-left: 8px;
                padding-right: 8px;
                padding-bottom: 8px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top left;
                left: 10px;
                top: 2px;
                padding: 2px 8px;
                background: #1c1c2e;
                color: #9a6fcc;
                font-size: 10px;
                font-weight: 700;
                letter-spacing: 1px;
            }
        """)
        calib_layout = QVBoxLayout(calib_box)
        calib_layout.setSpacing(8)
        calib_layout.setContentsMargins(8, 22, 8, 8)

        calib_hint = make_label(
            "Step out of frame for 3 seconds, then click calibrate.",
            small=True, muted=True
        )
        calib_hint.setWordWrap(True)
        calib_layout.addWidget(calib_hint)

        self._btn_calibrate = QPushButton("🎯  Calibrate Background")
        self._btn_calibrate.setObjectName("primary")
        self._btn_calibrate.setFixedHeight(34)
        self._btn_calibrate.clicked.connect(self._on_calibrate_clicked)
        calib_layout.addWidget(self._btn_calibrate)

        self._calib_progress = QProgressBar()
        self._calib_progress.setRange(0, 100)
        self._calib_progress.setValue(0)
        self._calib_progress.setFixedHeight(8)
        self._calib_progress.setTextVisible(False)
        self._calib_progress.setVisible(False)
        calib_layout.addWidget(self._calib_progress)

        self._calib_status_lbl = make_label("", small=True, muted=True)
        calib_layout.addWidget(self._calib_status_lbl)

        layout.addWidget(calib_box)

        # ── Divider ───────────────────────────────────────────────────
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("background-color: #2a2a3e; max-height: 1px; border: none;")
        layout.addWidget(line)

        # Color match + mirror
        self._chk_color_match = QCheckBox("Color Match (match lighting to BG)")
        self._chk_color_match.setStyleSheet("color: #cdd6f4;")
        self._chk_color_match.stateChanged.connect(
            lambda s: self.color_match_changed.emit(s == Qt.CheckState.Checked.value)
        )
        layout.addWidget(self._chk_color_match)

        self._chk_mirror = QCheckBox("Mirror Preview")
        self._chk_mirror.setChecked(True)
        self._chk_mirror.setStyleSheet("color: #cdd6f4;")
        self._chk_mirror.stateChanged.connect(
            lambda s: self.mirror_changed.emit(s == Qt.CheckState.Checked.value)
        )
        layout.addWidget(self._chk_mirror)

        layout.addStretch()

        hint = make_label(
            "💡 RVM gives the best quality.\nMediaPipe is faster on weak CPUs.",
            small=True, muted=True
        )
        hint.setWordWrap(True)
        layout.addWidget(hint)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(tab)
        self._tabs.addTab(scroll, "🎛 Adjust")

    # ------------------------------------------------------------------
    # Tab 2: Performance
    # ------------------------------------------------------------------

    def _build_performance_tab(self):
        tab = QWidget()
        tab.setStyleSheet("background: #1a1a2a;")
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(12, 14, 12, 12)
        layout.setSpacing(12)

        # Quality mode group
        quality_box = QGroupBox("Quality Mode")
        quality_box.setStyleSheet("""
            QGroupBox {{
                background: #1c1c2e;
                border: 1px solid #2e2e48;
                border-radius: 10px;
                margin-top: 18px;
                padding-top: 14px;
                padding-left: 8px;
                padding-right: 8px;
                padding-bottom: 8px;
            }}
            QGroupBox::title {{
                subcontrol-origin: margin;
                subcontrol-position: top left;
                left: 10px;
                top: 2px;
                padding: 2px 8px;
                background: #1c1c2e;
                color: #9a6fcc;
                font-size: 10px;
                font-weight: 700;
                letter-spacing: 1px;
            }}
        """)
        qbox_layout = QVBoxLayout(quality_box)
        qbox_layout.setSpacing(6)

        self._quality_group = QButtonGroup(self)
        modes = [
            ("performance", "⚡ Performance", "256×192, skip every other frame"),
            ("balanced", "⚖ Balanced", "320×240, every frame"),
            ("quality", "💎 Quality", "480×360, full accuracy"),
            ("ultra", "🚀 Ultra (Recommended)", "640×360, pristine detail (High-End PC)"),
        ]
        for key, label, hint in modes:
            row = QVBoxLayout()
            row.setSpacing(1)
            rb = QRadioButton(label)
            rb.setStyleSheet("color: #cdd6f4; font-size: 13px;")
            if key == "ultra":
                rb.setChecked(True)
            rb.clicked.connect(lambda checked, k=key: self.quality_changed.emit(k))
            hint_lbl = make_label(f"  {hint}", small=True, muted=True)
            row.addWidget(rb)
            row.addWidget(hint_lbl)
            self._quality_group.addButton(rb)
            qbox_layout.addLayout(row)

        layout.addWidget(quality_box)

        # Auto quality
        self._chk_auto_quality = QCheckBox("Auto Quality (adjusts based on CPU load)")
        self._chk_auto_quality.setStyleSheet("color: #cdd6f4;")
        self._chk_auto_quality.stateChanged.connect(
            lambda s: self.auto_quality_changed.emit(s == Qt.CheckState.Checked.value)
        )
        layout.addWidget(self._chk_auto_quality)

        # CPU bar
        layout.addWidget(make_label("CPU Usage"))
        self._cpu_bar = QProgressBar()
        self._cpu_bar.setRange(0, 100)
        self._cpu_bar.setValue(0)
        self._cpu_bar.setFixedHeight(12)
        self._cpu_bar.setTextVisible(False)
        layout.addWidget(self._cpu_bar)

        # RAM bar
        layout.addWidget(make_label("RAM Usage"))
        self._ram_bar = QProgressBar()
        self._ram_bar.setRange(0, 2048)  # Up to 2GB
        self._ram_bar.setValue(0)
        self._ram_bar.setFixedHeight(12)
        self._ram_bar.setTextVisible(False)
        layout.addWidget(self._ram_bar)

        # FPS display
        fps_row = QHBoxLayout()
        fps_row.addWidget(make_label("Current FPS"))
        self._fps_lbl = QLabel("0.0")
        self._fps_lbl.setStyleSheet(
            "color: #7c3aed; font-size: 22px; font-weight: 700; background: transparent;"
        )
        fps_row.addStretch()
        fps_row.addWidget(self._fps_lbl)
        layout.addLayout(fps_row)

        # Recommendation + model type
        self._rec_label = make_label("", small=True, muted=True)
        self._rec_label.setWordWrap(True)
        layout.addWidget(self._rec_label)

        self._model_type_lbl = make_label("Model: loading...", small=True, muted=True)
        layout.addWidget(self._model_type_lbl)

        layout.addStretch()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(tab)
        self._tabs.addTab(scroll, "⚡ Perf")

    # ------------------------------------------------------------------
    # Tab 3: Output
    # ------------------------------------------------------------------

    def _build_output_tab(self):
        tab = QWidget()
        tab.setStyleSheet("background: #1a1a2a;")
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(12, 14, 12, 12)
        layout.setSpacing(14)

        # --- Virtual Camera section ---
        vcam_box = QGroupBox("Virtual Camera")
        vcam_box.setStyleSheet("""
            QGroupBox {{
                background: #1c1c2e;
                border: 1px solid #2e2e48;
                border-radius: 10px;
                margin-top: 18px;
                padding-top: 14px;
                padding-left: 8px;
                padding-right: 8px;
                padding-bottom: 8px;
            }}
            QGroupBox::title {{
                subcontrol-origin: margin;
                subcontrol-position: top left;
                left: 10px;
                top: 2px;
                padding: 2px 8px;
                background: #1c1c2e;
                color: #9a6fcc;
                font-size: 10px;
                font-weight: 700;
                letter-spacing: 1px;
            }}
        """)
        vcam_layout = QVBoxLayout(vcam_box)
        vcam_layout.setSpacing(8)

        self._btn_vcam = QPushButton("▶  Start Virtual Camera")
        self._btn_vcam.setObjectName("primary")
        self._btn_vcam.setFixedHeight(36)
        self._btn_vcam.clicked.connect(self._toggle_vcam)
        vcam_layout.addWidget(self._btn_vcam)

        self._vcam_status_lbl = make_label("Device: Not connected", small=True, muted=True)
        vcam_layout.addWidget(self._vcam_status_lbl)

        vcam_hint = make_label(
            "Select 'GrobeCam' or 'OBS Virtual Camera'\nin Zoom / Meet / Teams",
            small=True, muted=True
        )
        vcam_hint.setWordWrap(True)
        vcam_layout.addWidget(vcam_hint)

        layout.addWidget(vcam_box)

        # --- Recording section ---
        rec_box = QGroupBox("Recording")
        rec_box.setStyleSheet("""
            QGroupBox {{
                background: #1c1c2e;
                border: 1px solid #2e2e48;
                border-radius: 10px;
                margin-top: 18px;
                padding-top: 14px;
                padding-left: 8px;
                padding-right: 8px;
                padding-bottom: 8px;
            }}
            QGroupBox::title {{
                subcontrol-origin: margin;
                subcontrol-position: top left;
                left: 10px;
                top: 2px;
                padding: 2px 8px;
                background: #1c1c2e;
                color: #9a6fcc;
                font-size: 10px;
                font-weight: 700;
                letter-spacing: 1px;
            }}
        """)
        rec_layout = QVBoxLayout(rec_box)
        rec_layout.setSpacing(8)

        self._btn_rec = QPushButton("⏺  Start Recording")
        self._btn_rec.setObjectName("success")
        self._btn_rec.setFixedHeight(36)
        self._btn_rec.clicked.connect(self._toggle_recording)
        rec_layout.addWidget(self._btn_rec)

        self._rec_timer_lbl = QLabel("00:00:00")
        self._rec_timer_lbl.setStyleSheet(
            "color: #888aaa; font-size: 16px; font-family: Consolas; "
            "font-weight: bold; background: transparent;"
        )
        self._rec_timer_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        rec_layout.addWidget(self._rec_timer_lbl)

        # Output folder row
        folder_row = QHBoxLayout()
        self._folder_lbl = QLabel(self._short_path(self._output_dir))
        self._folder_lbl.setStyleSheet("color: #888aaa; font-size: 11px; background: transparent;")
        self._folder_lbl.setWordWrap(True)
        folder_row.addWidget(self._folder_lbl, 1)
        change_btn = QPushButton("📁")
        change_btn.setFixedSize(32, 28)
        change_btn.setToolTip("Change output folder")
        change_btn.clicked.connect(self._change_output_folder)
        folder_row.addWidget(change_btn)
        rec_layout.addLayout(folder_row)

        open_btn = QPushButton("Open Recordings Folder")
        open_btn.setFixedHeight(28)
        open_btn.clicked.connect(self._open_recordings)
        rec_layout.addWidget(open_btn)

        layout.addWidget(rec_box)

        # --- Camera section ---
        cam_box = QGroupBox("Camera")
        cam_box.setStyleSheet("""
            QGroupBox {{
                background: #1c1c2e;
                border: 1px solid #2e2e48;
                border-radius: 10px;
                margin-top: 18px;
                padding-top: 14px;
                padding-left: 8px;
                padding-right: 8px;
                padding-bottom: 8px;
            }}
            QGroupBox::title {{
                subcontrol-origin: margin;
                subcontrol-position: top left;
                left: 10px;
                top: 2px;
                padding: 2px 8px;
                background: #1c1c2e;
                color: #9a6fcc;
                font-size: 10px;
                font-weight: 700;
                letter-spacing: 1px;
            }}
        """)
        cam_layout = QVBoxLayout(cam_box)
        cam_layout.setSpacing(8)

        cam_row = QHBoxLayout()
        cam_row.addWidget(make_label("Camera:"))
        self._cam_combo = QComboBox()
        self._cam_combo.setView(QListView())
        for i in range(5):
            self._cam_combo.addItem(f"Camera {i}", i)
        self._cam_combo.currentIndexChanged.connect(self._on_camera_changed)
        cam_row.addWidget(self._cam_combo, 1)
        cam_layout.addLayout(cam_row)

        refresh_btn = QPushButton("🔄 Refresh Cameras")
        refresh_btn.setFixedHeight(30)
        refresh_btn.clicked.connect(self._refresh_cameras)
        cam_layout.addWidget(refresh_btn)

        res_row = QHBoxLayout()
        res_row.addWidget(make_label("Resolution:"))
        self._res_combo = QComboBox()
        self._res_combo.setView(QListView())
        self._res_combo.addItem("1280×720 (HD)", (1280, 720))
        self._res_combo.addItem("640×480 (SD)", (640, 480))
        self._res_combo.addItem("320×240 (Low)", (320, 240))
        self._res_combo.currentIndexChanged.connect(self._on_resolution_changed)
        res_row.addWidget(self._res_combo, 1)
        cam_layout.addLayout(res_row)

        layout.addWidget(cam_box)

        # ── Mobile Camera ──────────────────────────────────────────
        mob_box = QGroupBox("📱 Mobile as Camera")
        mob_box.setStyleSheet("""
            QGroupBox {
                background: #0c1a22; border: 1px solid #0e4a6a;
                border-radius: 10px; margin-top: 12px; padding: 10px;
                color: #067a96; font-size: 10px; font-weight: 700;
            }
            QGroupBox::title { subcontrol-origin: margin; left: 10px;
                                color: #06b6d4; background: #0c1a22; padding: 0 6px; }
        """)
        mob_layout = QVBoxLayout(mob_box)
        mob_layout.setSpacing(8)

        info = make_label(
            "Use your phone as a high-quality webcam via Wi-Fi.\n"
            "Both phone and PC must be on the same Wi-Fi network.",
            small=True, muted=True
        )
        info.setWordWrap(True)
        info.setStyleSheet(
            "color: #3a8a9a; font-size: 11px; background: transparent; line-height: 1.5;"
        )
        mob_layout.addWidget(info)

        # App option buttons
        apps_label = make_label("📲  Recommended apps:", small=True)
        apps_label.setStyleSheet("color: #06b6d4; font-weight: 700; font-size: 11px; background: transparent;")
        mob_layout.addWidget(apps_label)

        app_info = QLabel(
            "  <b>DroidCam</b> (Android/iOS) — Most compatible, free\n"
            "  <b>IP Webcam</b> (Android) — Best quality control, free\n"
            "  <b>EpocCam</b> (iPhone) — Best for iOS, free tier"
        )
        app_info.setWordWrap(True)
        app_info.setStyleSheet(
            "color: #4a9aaa; font-size: 11px; background: #081418;"
            "border: 1px solid #0e3a4a; border-radius: 7px; padding: 8px;"
        )
        mob_layout.addWidget(app_info)

        # RTSP URL input
        rtsp_label = make_label("📡  Phone stream URL (IP Webcam):", small=True)
        rtsp_label.setStyleSheet("color: #06b6d4; font-size: 11px; background: transparent; font-weight: 600;")
        mob_layout.addWidget(rtsp_label)

        url_row = QHBoxLayout()
        self._mobile_url_edit = QLineEdit()
        self._mobile_url_edit.setPlaceholderText("http://192.168.1.X:8080/video")
        self._mobile_url_edit.setStyleSheet(
            "background: #081820; border: 1px solid #0e4a6a; border-radius: 7px;"
            "color: #67e8f9; font-size: 12px; padding: 6px 10px;"
        )
        url_row.addWidget(self._mobile_url_edit, 1)

        self._btn_mobile_connect = QPushButton("Connect")
        self._btn_mobile_connect.setObjectName("mobile_btn")
        self._btn_mobile_connect.setFixedWidth(80)
        self._btn_mobile_connect.setFixedHeight(34)
        self._btn_mobile_connect.clicked.connect(self._on_mobile_connect)
        url_row.addWidget(self._btn_mobile_connect)
        mob_layout.addLayout(url_row)

        steps_label = make_label(
            "💡 Steps: Install app → open it → note the IP address shown "
            "→ paste here → Connect. GrobeCam will use your phone camera.",
            small=True, muted=True
        )
        steps_label.setWordWrap(True)
        steps_label.setStyleSheet(
            "color: #2a6a7a; font-size: 10px; font-style: italic; background: transparent;"
        )
        mob_layout.addWidget(steps_label)

        layout.addWidget(mob_box)
        layout.addStretch()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(tab)
        self._tabs.addTab(scroll, "📤 Output")

    # ------------------------------------------------------------------
    # Slot handlers
    # ------------------------------------------------------------------

    def _toggle_vcam(self):
        self._vcam_active = not self._vcam_active
        self.vcam_toggle_requested.emit(self._vcam_active)
        if self._vcam_active:
            self._btn_vcam.setText("⏹  Stop Virtual Camera")
            self._btn_vcam.setObjectName("danger")
        else:
            self._btn_vcam.setText("▶  Start Virtual Camera")
            self._btn_vcam.setObjectName("primary")
        self._btn_vcam.setStyleSheet("")  # Force style refresh

    def _toggle_recording(self):
        self._recording = not self._recording
        self.record_toggle_requested.emit(self._recording)
        if self._recording:
            self._btn_rec.setText("⏹  Stop Recording")
            self._btn_rec.setObjectName("danger")
            self._btn_rec.setStyleSheet("")
            self._rec_seconds = 0
            self._rec_timer.start(1000)
            self._rec_timer_lbl.setStyleSheet(
                "color: #ef4444; font-size: 16px; font-family: Consolas; "
                "font-weight: bold; background: transparent;"
            )
        else:
            self._btn_rec.setText("⏺  Start Recording")
            self._btn_rec.setObjectName("success")
            self._btn_rec.setStyleSheet("")
            self._rec_timer.stop()
            self._rec_timer_lbl.setStyleSheet(
                "color: #888aaa; font-size: 16px; font-family: Consolas; "
                "font-weight: bold; background: transparent;"
            )
            self._rec_timer_lbl.setText("00:00:00")

    def _tick_rec_timer(self):
        self._rec_seconds += 1
        h = self._rec_seconds // 3600
        m = (self._rec_seconds % 3600) // 60
        s = self._rec_seconds % 60
        self._rec_timer_lbl.setText(f"{h:02d}:{m:02d}:{s:02d}")

    def _change_output_folder(self):
        folder = QFileDialog.getExistingDirectory(
            self, "Choose Output Folder", self._output_dir
        )
        if folder:
            self._output_dir = folder
            self.output_folder_changed.emit(folder)
            self._lbl_output_folder.setText(self._short_path(folder))

    def _on_mobile_connect(self):
        """Connect to a phone camera stream URL (IP Webcam / DroidCam)."""
        url = self._mobile_url_edit.text().strip()
        if not url:
            self._mobile_url_edit.setPlaceholderText("⚠️ Paste your phone's stream URL first")
            return

        # Basic validation
        if not (url.startswith("http") or url.startswith("rtsp")):
            self._mobile_url_edit.setStyleSheet(
                "background: #200a0a; border: 1px solid #8a2020; border-radius: 7px;"
                "color: #ff6060; font-size: 12px; padding: 6px 10px;"
            )
            self._mobile_url_edit.setPlaceholderText("⚠️ URL must start with http:// or rtsp://")
            return

        # Success style
        self._mobile_url_edit.setStyleSheet(
            "background: #081820; border: 1px solid #0a8040; border-radius: 7px;"
            "color: #67e8f9; font-size: 12px; padding: 6px 10px;"
        )
        self._btn_mobile_connect.setText("✔ Connected")
        self._btn_mobile_connect.setStyleSheet(
            "background: #064020; color: #10b981; border: 1px solid #059669;"
            "border-radius: 8px; font-weight: 700;"
        )

        # Emit same signal as camera index changed but with URL string
        # Pipeline handles str vs int in set_camera_index
        self.camera_index_changed.emit(-2)      # Sentinel: switch to URL mode
        # Store URL so pipeline can retrieve it
        self._mobile_stream_url = url
        # Actual URL handoff via signal with string value — main_window will relay
        self.mobile_stream_requested.emit(url)

    def _open_recordings(self):
        import subprocess
        os.makedirs(self._output_dir, exist_ok=True)
        subprocess.Popen(f'explorer "{self._output_dir}"', shell=True)

    def _on_camera_changed(self, index: int):
        cam_index = self._cam_combo.itemData(index)
        if cam_index is not None:
            self.camera_index_changed.emit(cam_index)

    def _on_resolution_changed(self, index: int):
        res = self._res_combo.itemData(index)
        if res:
            self.resolution_changed.emit(res[0], res[1])

    def _refresh_cameras(self):
        """Detect available cameras and update combo box."""
        import cv2
        found = []
        for i in range(5):
            cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)
            if cap.isOpened():
                found.append(i)
                cap.release()

        self._cam_combo.blockSignals(True)
        self._cam_combo.clear()
        for i in found:
            self._cam_combo.addItem(f"Camera {i}", i)
        if not found:
            self._cam_combo.addItem("Camera 0", 0)
        self._cam_combo.blockSignals(False)

    def _short_path(self, path: str) -> str:
        """Shorten a path for display."""
        if len(path) > 35:
            return "…" + path[-33:]
        return path

    def _on_calibrate_clicked(self):
        """Start background calibration sequence."""
        self._bg_calibrator_active = True
        self._btn_calibrate.setEnabled(False)
        self._btn_calibrate.setText("⏳  Capturing...")
        self._calib_progress.setValue(0)
        self._calib_progress.setVisible(True)
        self._calib_status_lbl.setText("Step out of frame now...")
        self._calib_status_lbl.setStyleSheet(
            "color: #d97706; font-size: 11px; background: transparent;"
        )
        self.calibrate_requested.emit()

    def update_calibration_progress(self, progress: float):
        """Update calibration progress bar (0.0–1.0). Call from main window."""
        if progress < 0:
            return
        self._calib_progress.setValue(int(progress * 100))
        if progress >= 1.0:
            self._bg_calibrator_active = False
            self._btn_calibrate.setEnabled(True)
            self._btn_calibrate.setText("🎯  Calibrate Background")
            self._calib_status_lbl.setText("✅ Calibrated — AI accuracy improved!")
            self._calib_status_lbl.setStyleSheet(
                "color: #22c55e; font-size: 11px; background: transparent;"
            )
            self._calib_progress.setVisible(False)

    # ------------------------------------------------------------------
    # Public: update from pipeline stats
    # ------------------------------------------------------------------

    def update_stats(self, stats: dict):
        """Update performance tab displays from stats dict."""
        cpu = stats.get("cpu", 0.0)
        ram = stats.get("ram_mb", 0.0)
        fps = stats.get("fps", 0.0)
        model_type = stats.get("model_type", "")
        calibrated = stats.get("bg_calibrated", False)

        self._cpu_bar.setValue(int(cpu))
        if cpu > 80:
            self._cpu_bar.setObjectName("danger_bar")
        elif cpu > 60:
            self._cpu_bar.setObjectName("warning_bar")
        else:
            self._cpu_bar.setObjectName("")
        self._cpu_bar.setStyleSheet("")

        self._ram_bar.setValue(int(ram))
        self._fps_lbl.setText(f"{fps:.1f}")

        # Update model type label
        model_labels = {"rvm": "🏆 RVM", "mediapipe": "⚡ MediaPipe", "hsv": "🔴 HSV Fallback"}
        self._model_type_lbl.setText(f"Active: {model_labels.get(model_type, model_type)}")

        # Update model status in adjust tab
        if model_type:
            self._model_status_lbl.setText(
                f"✅ {model_labels.get(model_type, model_type)} active"
            )
            self._model_status_lbl.setStyleSheet(
                "color: #22c55e; font-size: 11px; background: transparent;"
            )

        # Update calibration status
        if calibrated and not self._bg_calibrator_active:
            self._calib_status_lbl.setText("✅ Calibrated")
            self._calib_status_lbl.setStyleSheet(
                "color: #22c55e; font-size: 11px; background: transparent;"
            )
            self._calib_progress.setVisible(False)

        # Color FPS
        if fps >= 25:
            self._fps_lbl.setStyleSheet(
                "color: #22c55e; font-size: 22px; font-weight: 700; background: transparent;"
            )
        elif fps >= 15:
            self._fps_lbl.setStyleSheet(
                "color: #d97706; font-size: 22px; font-weight: 700; background: transparent;"
            )
        else:
            self._fps_lbl.setStyleSheet(
                "color: #ef4444; font-size: 22px; font-weight: 700; background: transparent;"
            )

    def update_vcam_status(self, active: bool, device_name: str = ""):
        """Update the virtual camera status label."""
        self._vcam_active = active
        if active:
            self._vcam_status_lbl.setText(f"Device: {device_name or 'Active'}")
            self._vcam_status_lbl.setStyleSheet(
                "color: #22c55e; font-size: 11px; background: transparent;"
            )
            self._btn_vcam.setText("⏹  Stop Virtual Camera")
            self._btn_vcam.setObjectName("danger")
        else:
            self._vcam_status_lbl.setText("Device: Not connected")
            self._vcam_status_lbl.setStyleSheet(
                "color: #585878; font-size: 11px; background: transparent;"
            )
            self._btn_vcam.setText("▶  Start Virtual Camera")
            self._btn_vcam.setObjectName("primary")
        self._btn_vcam.setStyleSheet("")

    def stop_recording_ui(self):
        """Force-stop the recording UI (called when disk full etc.)."""
        if self._recording:
            self._toggle_recording()

    def get_mirror(self) -> bool:
        return self._chk_mirror.isChecked()

    def get_feather(self) -> int:
        v = self._feather_slider.value()
        return v if v % 2 == 1 else v + 1

    def get_smoothing(self) -> float:
        return self._smooth_slider.value() / 100.0

    def get_sensitivity(self) -> float:
        return self._sens_slider.value() / 100.0

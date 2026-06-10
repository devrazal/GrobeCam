"""
GrobeCam — Stats Bar (v2 — Premium)
A refined bottom status bar with live system statistics,
gradient pill badges, and a model type indicator.
"""

from PyQt6.QtWidgets import QStatusBar, QLabel, QWidget, QHBoxLayout, QFrame
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont


class StatsBar(QStatusBar):
    """
    Sleek bottom stats bar.
    Layout:
      [📷 W×H]  |  [FPS ◈]  |  [AI Xms]  |  [CPU X%]  |  [RAM XMB]
      |  [Model]  |  [● VCam]  |  [● REC]         GrobeCam v1.0.0
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizeGripEnabled(False)
        self.setFixedHeight(32)

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        row = QHBoxLayout(container)
        row.setContentsMargins(14, 0, 14, 0)
        row.setSpacing(0)

        def mono(text="", color="#505070"):
            lbl = QLabel(text)
            lbl.setFont(QFont("Consolas", 10))
            lbl.setStyleSheet(f"color: {color}; background: transparent; padding: 0 2px;")
            return lbl

        def bold(text="", color="#7070a0"):
            lbl = QLabel(text)
            lbl.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
            lbl.setStyleSheet(f"color: {color}; background: transparent; padding: 0 2px;")
            return lbl

        def pipe():
            sep = QLabel("│")
            sep.setStyleSheet("color: #252540; background: transparent; padding: 0 8px;")
            return sep

        def dot_sep():
            sep = QLabel("·")
            sep.setStyleSheet("color: #303050; background: transparent; padding: 0 5px;")
            return sep

        # ── Camera resolution ──────────────────────────────────────
        row.addWidget(mono("📷 ", "#404060"))
        self._lbl_res = mono("–×–", "#606080")
        row.addWidget(self._lbl_res)
        row.addWidget(pipe())

        # ── FPS ────────────────────────────────────────────────────
        row.addWidget(mono("FPS ", "#505070"))
        self._lbl_fps = bold("–", "#8080a0")
        row.addWidget(self._lbl_fps)
        row.addWidget(dot_sep())

        # ── AI latency ─────────────────────────────────────────────
        row.addWidget(mono("AI ", "#505070"))
        self._lbl_ai = bold("–ms", "#8080a0")
        row.addWidget(self._lbl_ai)
        row.addWidget(pipe())

        # ── CPU ────────────────────────────────────────────────────
        row.addWidget(mono("CPU ", "#505070"))
        self._lbl_cpu = bold("–%", "#8080a0")
        row.addWidget(self._lbl_cpu)
        row.addWidget(dot_sep())

        # ── RAM ────────────────────────────────────────────────────
        row.addWidget(mono("RAM ", "#505070"))
        self._lbl_ram = bold("–MB", "#8080a0")
        row.addWidget(self._lbl_ram)
        row.addWidget(pipe())

        # ── Active model pill ──────────────────────────────────────
        self._lbl_model = QLabel("  ◈ –  ")
        self._lbl_model.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        self._lbl_model.setStyleSheet(
            "color: #9d5cff; background: #180c2e; border: 1px solid #4a1a8a;"
            "border-radius: 5px; padding: 1px 7px; margin: 4px 4px;"
        )
        row.addWidget(self._lbl_model)
        row.addWidget(pipe())

        # ── Virtual cam badge ──────────────────────────────────────
        self._lbl_vcam = QLabel("○ VCam")
        self._lbl_vcam.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        self._lbl_vcam.setStyleSheet(
            "color: #404060; background: transparent; padding: 0 4px;"
        )
        row.addWidget(self._lbl_vcam)

        # ── Recording badge ────────────────────────────────────────
        self._lbl_rec = QLabel("")
        self._lbl_rec.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        self._lbl_rec.setStyleSheet("color: #ef4444; background: transparent; padding: 0 4px;")
        row.addWidget(self._lbl_rec)

        row.addStretch()

        # ── Branding ───────────────────────────────────────────────
        brand = QLabel("GrobeCam  v1.0.0")
        brand.setFont(QFont("Segoe UI", 10))
        brand.setStyleSheet(
            "color: #252545; background: transparent; padding: 0 2px; letter-spacing: 0.5px;"
        )
        row.addWidget(brand)

        self.addPermanentWidget(container, 1)

    # ── Model label map ────────────────────────────────────────────
    _MODEL_LABELS = {
        "rvm":       ("◈ RVM",       "#9d5cff", "#180c2e", "#4a1a8a"),
        "mediapipe": ("◈ MediaPipe", "#06b6d4", "#0c1a22", "#0e4a6a"),
        "hsv":       ("◈ HSV",       "#d97706", "#1a1200", "#6a4200"),
    }

    def update_stats(self, stats: dict):
        """Update all stat labels. Called every 1 second from main window."""
        # Resolution
        w, h = stats.get("cam_w", 0), stats.get("cam_h", 0)
        self._lbl_res.setText(f"{w}×{h}" if w and h else "–×–")

        # FPS — colour coded
        fps = stats.get("fps", 0.0)
        self._lbl_fps.setText(f"{fps:.1f}")
        if fps >= 25:
            self._lbl_fps.setStyleSheet(
                "color: #10b981; font-weight: 700; background: transparent;")
        elif fps >= 15:
            self._lbl_fps.setStyleSheet(
                "color: #f59e0b; font-weight: 700; background: transparent;")
        else:
            self._lbl_fps.setStyleSheet(
                "color: #ef4444; font-weight: 700; background: transparent;")

        # AI latency
        ai = stats.get("ai_ms", 0.0)
        self._lbl_ai.setText(f"{ai:.0f}ms")
        ai_color = "#10b981" if ai < 40 else ("#f59e0b" if ai < 80 else "#ef4444")
        self._lbl_ai.setStyleSheet(
            f"color: {ai_color}; font-weight: 700; background: transparent;")

        # CPU
        cpu = stats.get("cpu", 0.0)
        self._lbl_cpu.setText(f"{cpu:.0f}%")
        cpu_color = "#10b981" if cpu < 60 else ("#f59e0b" if cpu < 80 else "#ef4444")
        self._lbl_cpu.setStyleSheet(
            f"color: {cpu_color}; font-weight: 700; background: transparent;")

        # RAM
        ram = stats.get("ram_mb", 0.0)
        self._lbl_ram.setText(f"{ram:.0f}MB")

        # Model pill
        model = stats.get("model_type", "")
        if model in self._MODEL_LABELS:
            text, fg, bg, border = self._MODEL_LABELS[model]
            self._lbl_model.setText(f"  {text}  ")
            self._lbl_model.setStyleSheet(
                f"color: {fg}; background: {bg}; border: 1px solid {border};"
                "border-radius: 5px; padding: 1px 7px; margin: 4px 4px;"
                "font-weight: 700; font-size: 10px;"
            )
        else:
            self._lbl_model.setText("  ◈ –  ")

        # Virtual cam
        if stats.get("vcam_active", False):
            self._lbl_vcam.setText("● VCam ON")
            self._lbl_vcam.setStyleSheet(
                "color: #10b981; font-weight: 700; background: transparent; padding: 0 4px;")
        else:
            self._lbl_vcam.setText("○ VCam")
            self._lbl_vcam.setStyleSheet(
                "color: #303050; background: transparent; padding: 0 4px;")

        # Recording
        if stats.get("recording", False):
            self._lbl_rec.setText(f"  ● REC {stats.get('rec_elapsed', '00:00:00')}")
            self._lbl_rec.setStyleSheet(
                "color: #ef4444; font-weight: 700; background: #1f0808;"
                "border: 1px solid #7f1d1d; border-radius: 5px; padding: 1px 7px; margin: 4px 2px;")
        else:
            self._lbl_rec.setText("")
            self._lbl_rec.setStyleSheet("background: transparent; border: none;")

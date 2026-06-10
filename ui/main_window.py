"""
GrobeCam — Main Window
Primary application window with menu bar, layout, system tray, and pipeline integration.
Wires together the preview widget, background panel, controls panel, and stats bar.
"""

import os
import sys
import numpy as np
import cv2

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QSplitter, QApplication, QMessageBox, QFileDialog,
    QSystemTrayIcon, QMenu, QDialog, QLabel
)
from PyQt6.QtCore import Qt, QTimer, QSettings, pyqtSignal, QObject, QThread, QSize
from PyQt6.QtGui import QIcon, QAction, QPixmap, QImage, QKeySequence, QColor, QPainter, QLinearGradient, QBrush, QPen

from ui.preview_widget import PreviewWidget
from ui.background_panel import BackgroundPanel
from ui.controls_panel import ControlsPanel
from ui.stats_bar import StatsBar
from core.pipeline import Pipeline


# ---------------------------------------------------------------------------
# Thread-safe frame bridge: pipeline thread → Qt main thread
# ---------------------------------------------------------------------------

class FrameBridge(QObject):
    """Emits signals from the pipeline thread to the Qt main thread safely."""
    frame_ready = pyqtSignal(object)    # np.ndarray (BGR)
    stats_ready = pyqtSignal(dict)
    error_occurred = pyqtSignal(str)


class MainWindow(QMainWindow):
    """
    GrobeCam main application window.

    Layout:
        ┌─────────────────────────────────────┐
        │ Menu Bar                            │
        ├────────────────┬──────────┬─────────┤
        │  Background    │ Preview  │Controls │
        │  Panel (20%)   │ (55%)    │ (25%)   │
        ├────────────────┴──────────┴─────────┤
        │ Stats Bar                           │
        └─────────────────────────────────────┘
    """

    def __init__(self):
        super().__init__()
        self._settings = QSettings("GrobeCam", "GrobeCam")
        self._pipeline: Pipeline | None = None
        self._bridge = FrameBridge()

        self._setup_window()
        self._build_ui()
        self._build_menu()
        self._build_tray()
        self._connect_signals()
        self._restore_settings()
        self._start_pipeline()
        self._apply_startup_defaults()
        self._check_for_updates()

    # ------------------------------------------------------------------
    # Window Setup
    # ------------------------------------------------------------------

    def _setup_window(self):
        self.setWindowTitle("GrobeCam — AI Background Remover")
        self.setMinimumSize(1100, 680)
        self.resize(1320, 780)

        # App icon (camera emoji rendered to pixmap)
        icon_pixmap = self._make_app_icon()
        self.setWindowIcon(QIcon(icon_pixmap))

    def _make_app_icon(self) -> QPixmap:
        """Generate a premium camera icon using QPainter."""
        px = QPixmap(64, 64)
        px.fill(QColor(18, 18, 31, 0))  # transparent base

        painter = QPainter(px)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Draw rounded square background with metallic gradient
        grad = QLinearGradient(0, 0, 64, 64)
        grad.setColorAt(0.0, QColor("#7c3aed"))  # Purple
        grad.setColorAt(1.0, QColor("#06b6d4"))  # Cyan
        painter.setBrush(QBrush(grad))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(4, 4, 56, 56, 16, 16)

        # Draw white camera glyph outline
        painter.setPen(QPen(QColor("white"), 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        painter.setBrush(QBrush(QColor("#12121f")))
        
        # Camera body
        painter.drawRoundedRect(16, 25, 32, 21, 4, 4)
        # Viewfinder top bump
        painter.drawRoundedRect(25, 20, 14, 5, 1, 1)
        
        # Lens outer ring
        painter.setPen(QPen(QColor("#06b6d4"), 2))
        painter.drawEllipse(24, 28, 15, 15)

        # Lens reflection dot
        painter.setBrush(QBrush(QColor("white")))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(31, 31, 3, 3)

        painter.end()
        return px

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        central.setStyleSheet("background-color: #12121f;")

        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(8, 8, 8, 8)  # Premium padding around components
        main_layout.setSpacing(8)                    # Clean spacing between elements

        # Horizontal splitter: BG panel | Preview | Controls
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(8)                   # Thick grab-handle
        splitter.setStyleSheet("""
            QSplitter::handle {
                background-color: transparent;
            }
            QSplitter::handle:hover {
                background-color: #7c3aed;
                border-radius: 4px;
            }
        """)

        # Background panel (left)
        self._bg_panel = BackgroundPanel()
        splitter.addWidget(self._bg_panel)

        # Preview (center)
        self._preview = PreviewWidget()
        self._preview.set_state_starting()
        splitter.addWidget(self._preview)

        # Controls panel (right)
        self._controls = ControlsPanel()
        splitter.addWidget(self._controls)

        # Set proportions: 20% BG, 55% Preview, 25% Controls
        splitter.setSizes([260, 680, 320])
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setStretchFactor(2, 0)

        main_layout.addWidget(splitter, 1)

        # Stats bar
        self._stats_bar = StatsBar()
        self.setStatusBar(self._stats_bar)

    # ------------------------------------------------------------------
    # Auto-Updater
    # ------------------------------------------------------------------

    def _check_for_updates(self):
        from core.updater import UpdateChecker
        self._updater_thread = UpdateChecker(self)
        self._updater_thread.update_available.connect(self._on_update_available)
        self._updater_thread.start()

    def _on_update_available(self, version: str, notes: str, download_url: str):
        msg = QMessageBox(self)
        msg.setWindowTitle("Update Available")
        msg.setIcon(QMessageBox.Icon.Information)
        msg.setText(f"<b>A new version of GrobeCam ({version}) is available!</b><br><br>Do you want to update now? The application will restart automatically.")
        msg.setDetailedText(notes)
        msg.setStandardButtons(QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        
        if msg.exec() == QMessageBox.StandardButton.Yes:
            from core.updater import apply_update
            # Stop pipeline before overwriting
            if hasattr(self, '_pipeline'):
                self._pipeline.stop()
            apply_update(download_url)

    # ------------------------------------------------------------------
    # Shutdown
    # ------------------------------------------------------------------

    # ------------------------------------------------------------------
    # Menu Bar
    # ------------------------------------------------------------------

    def _build_menu(self):
        menubar = self.menuBar()

        # File menu
        file_menu = menubar.addMenu("File")

        act_open_img = QAction("Open Background Image…", self)
        act_open_img.setShortcut(QKeySequence("Ctrl+O"))
        act_open_img.triggered.connect(self._menu_open_bg_image)
        file_menu.addAction(act_open_img)

        act_open_vid = QAction("Open Video Background…", self)
        act_open_vid.triggered.connect(self._menu_open_bg_video)
        file_menu.addAction(act_open_vid)

        act_open_rec = QAction("Open Recordings Folder", self)
        act_open_rec.triggered.connect(self._menu_open_recordings)
        file_menu.addAction(act_open_rec)

        file_menu.addSeparator()

        act_quit = QAction("Quit GrobeCam", self)
        act_quit.setShortcut(QKeySequence("Ctrl+Q"))
        act_quit.triggered.connect(self._quit_app)
        file_menu.addAction(act_quit)

        # Camera menu
        cam_menu = menubar.addMenu("Camera")

        cam_group_label = QAction("Select Camera:", self)
        cam_group_label.setEnabled(False)
        cam_menu.addAction(cam_group_label)

        self._cam_actions = []
        for i in range(4):
            act = QAction(f"  Camera {i}", self)
            act.setCheckable(True)
            if i == 0:
                act.setChecked(True)
            act.triggered.connect(lambda checked, idx=i: self._set_camera(idx))
            cam_menu.addAction(act)
            self._cam_actions.append(act)

        cam_menu.addSeparator()
        res_menu = cam_menu.addMenu("Resolution")
        for label, w, h in [("1280×720 (HD)", 1280, 720),
                             ("640×480 (SD)", 640, 480),
                             ("320×240 (Low)", 320, 240)]:
            act = QAction(label, self)
            act.triggered.connect(lambda checked, rw=w, rh=h: self._set_resolution(rw, rh))
            res_menu.addAction(act)

        # View menu
        view_menu = menubar.addMenu("View")

        self._act_mirror = QAction("Toggle Mirror Preview", self)
        self._act_mirror.setCheckable(True)
        self._act_mirror.setChecked(True)
        self._act_mirror.triggered.connect(self._toggle_mirror)
        view_menu.addAction(self._act_mirror)

        self._act_stats = QAction("Toggle Stats Bar", self)
        self._act_stats.setCheckable(True)
        self._act_stats.setChecked(True)
        self._act_stats.triggered.connect(
            lambda: self._stats_bar.setVisible(self._act_stats.isChecked())
        )
        view_menu.addAction(self._act_stats)

        # Help menu
        help_menu = menubar.addMenu("Help")

        act_about = QAction("About GrobeCam", self)
        act_about.triggered.connect(self._show_about)
        help_menu.addAction(act_about)

        act_version = QAction("Check for Updates (v1.0.0)", self)
        act_version.setEnabled(False)
        help_menu.addAction(act_version)

    # ------------------------------------------------------------------
    # System Tray
    # ------------------------------------------------------------------

    def _build_tray(self):
        icon_px = self._make_app_icon()
        self._tray = QSystemTrayIcon(QIcon(icon_px), self)
        self._tray.setToolTip("GrobeCam — AI Background Remover")

        tray_menu = QMenu()
        act_show = QAction("Show GrobeCam", self)
        act_show.triggered.connect(self.show)
        tray_menu.addAction(act_show)

        act_vcam = QAction("Toggle Virtual Camera", self)
        act_vcam.triggered.connect(self._tray_toggle_vcam)
        tray_menu.addAction(act_vcam)

        tray_menu.addSeparator()

        act_quit_tray = QAction("Quit", self)
        act_quit_tray.triggered.connect(self._quit_app)
        tray_menu.addAction(act_quit_tray)

        self._tray.setContextMenu(tray_menu)
        self._tray.activated.connect(self._tray_activated)
        self._tray.show()

    def _tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.show()
            self.raise_()
            self.activateWindow()

    def _tray_toggle_vcam(self):
        self._controls._toggle_vcam()

    # ------------------------------------------------------------------
    # Signal Connections
    # ------------------------------------------------------------------

    def _connect_signals(self):
        # Bridge → UI (always on main thread)
        self._bridge.frame_ready.connect(self._on_frame)
        self._bridge.stats_ready.connect(self._on_stats)
        self._bridge.error_occurred.connect(self._on_error)

        # Background panel → compositor
        self._bg_panel.bg_none.connect(lambda: self._pipeline and self._pipeline.compositor.set_none())
        self._bg_panel.bg_blur_light.connect(lambda: self._pipeline and self._pipeline.compositor.set_blur_background("light"))
        self._bg_panel.bg_blur_medium.connect(lambda: self._pipeline and self._pipeline.compositor.set_blur_background("medium"))
        self._bg_panel.bg_blur_heavy.connect(lambda: self._pipeline and self._pipeline.compositor.set_blur_background("heavy"))
        self._bg_panel.bg_green.connect(lambda: self._pipeline and self._pipeline.compositor.set_green_screen())
        self._bg_panel.bg_image.connect(self._on_bg_image)
        self._bg_panel.bg_video.connect(self._on_bg_video)
        self._bg_panel.bg_color.connect(self._on_bg_color)

        # Controls panel → pipeline/segmenter
        self._controls.feather_changed.connect(self._on_feather)
        self._controls.smoothing_changed.connect(self._on_smoothing)
        self._controls.sensitivity_changed.connect(self._on_sensitivity)
        self._controls.color_match_changed.connect(self._on_color_match)
        self._controls.mirror_changed.connect(self._on_mirror)
        self._controls.quality_changed.connect(self._on_quality)
        self._controls.auto_quality_changed.connect(self._on_auto_quality)
        self._controls.vcam_toggle_requested.connect(self._on_vcam_toggle)
        self._controls.record_toggle_requested.connect(self._on_record_toggle)
        self._controls.output_folder_changed.connect(self._on_output_folder)
        self._controls.camera_index_changed.connect(self._on_camera_changed)
        self._controls.resolution_changed.connect(self._set_resolution)

        # New accuracy signals
        self._controls.model_changed.connect(self._on_model_changed)
        self._controls.guided_filter_changed.connect(self._on_guided_filter_changed)
        self._controls.optical_flow_changed.connect(self._on_optical_flow_changed)
        self._controls.calibrate_requested.connect(self._on_calibrate_requested)
        self._controls.mobile_stream_requested.connect(self._on_mobile_stream)

        # Calibration progress poll timer (250ms)
        self._calib_timer = QTimer(self)
        self._calib_timer.setInterval(250)
        self._calib_timer.timeout.connect(self._poll_calibration)

        # Preview mirror signal
        self._preview.mirror_toggled.connect(self._on_mirror)

    # ------------------------------------------------------------------
    # Pipeline start/stop
    # ------------------------------------------------------------------

    def _start_pipeline(self):
        """Create and start the processing pipeline."""
        self._pipeline = Pipeline(
            on_frame_callback=self._bridge.frame_ready.emit,
            on_stats_callback=self._bridge.stats_ready.emit,
            on_error_callback=self._bridge.error_occurred.emit,
        )
        self._pipeline.start()

    def _apply_startup_defaults(self):
        """Set sensible defaults and apply saved settings."""
        # Start with blur medium by default
        QTimer.singleShot(500, self._bg_panel.select_blur_medium)

    # ------------------------------------------------------------------
    # Settings persistence
    # ------------------------------------------------------------------

    def _restore_settings(self):
        """Restore last session settings from QSettings."""
        geom = self._settings.value("geometry")
        if geom:
            self.restoreGeometry(geom)

    def _save_settings(self):
        """Persist current settings to QSettings."""
        self._settings.setValue("geometry", self.saveGeometry())
        if self._pipeline:
            self._settings.setValue("mirror", self._controls.get_mirror())

    # ------------------------------------------------------------------
    # Frame and Stats callbacks (always on main thread via bridge)
    # ------------------------------------------------------------------

    def _on_frame(self, frame: np.ndarray):
        """Receive a new processed frame and push it to the preview widget."""
        self._preview.update_frame(frame)
        fps = self._pipeline.get_current_fps() if self._pipeline else 0.0
        self._preview.set_fps(fps)

    def _on_stats(self, stats: dict):
        """Receive pipeline stats and update all UI displays."""
        self._stats_bar.update_stats(stats)
        self._controls.update_stats(stats)
        self._preview.set_vcam_active(stats.get("vcam_active", False))
        self._preview.set_recording(stats.get("recording", False))

    def _on_error(self, message: str):
        """Show error messages from the pipeline."""
        self._preview.set_state_error(message)
        self._tray.showMessage(
            "GrobeCam", message,
            QSystemTrayIcon.MessageIcon.Warning, 4000
        )

    # ------------------------------------------------------------------
    # Background selection handlers
    # ------------------------------------------------------------------

    def _on_bg_image(self, path: str):
        if self._pipeline:
            ok = self._pipeline.compositor.set_image_background(path)
            if not ok:
                self._show_warning("Could not load background image.\nSwitching to blur mode.")
                self._pipeline.compositor.set_blur_background("medium")

    def _on_bg_video(self, path: str):
        if self._pipeline:
            ok = self._pipeline.compositor.set_video_background(path)
            if not ok:
                self._show_warning("Could not load video background.\nSwitching to blur mode.")
                self._pipeline.compositor.set_blur_background("medium")

    def _on_bg_color(self, rgb: tuple):
        if self._pipeline:
            self._pipeline.compositor.set_color_background(rgb)

    # ------------------------------------------------------------------
    # Adjustments handlers
    # ------------------------------------------------------------------

    def _on_feather(self, value: int):
        if self._pipeline:
            self._pipeline.segmenter.set_feather_kernel(value)

    def _on_smoothing(self, value: float):
        if self._pipeline:
            self._pipeline.segmenter.set_temporal_alpha(value)

    def _on_sensitivity(self, value: float):
        if self._pipeline:
            self._pipeline.segmenter.set_sensitivity(value)

    def _on_color_match(self, enabled: bool):
        if self._pipeline:
            self._pipeline.compositor.set_color_match(enabled)

    def _on_mirror(self, enabled: bool):
        if self._pipeline:
            self._pipeline.set_mirror(enabled)
        self._preview.set_mirror(enabled)
        self._act_mirror.setChecked(enabled)

    # ------------------------------------------------------------------
    # Performance handlers
    # ------------------------------------------------------------------

    def _on_quality(self, quality: str):
        if self._pipeline:
            self._pipeline.segmenter.set_quality(quality)

    def _on_auto_quality(self, enabled: bool):
        if self._pipeline:
            self._pipeline.segmenter.set_auto_quality(enabled)

    def _on_model_changed(self, model: str):
        """Switch AI segmentation model (rvm / mediapipe / hsv)."""
        if self._pipeline:
            self._pipeline.set_model(model)

    def _on_guided_filter_changed(self, enabled: bool):
        """Toggle guided filter edge refinement."""
        if self._pipeline:
            self._pipeline.set_guided_filter(enabled)

    def _on_optical_flow_changed(self, enabled: bool):
        """Toggle optical flow temporal warping."""
        if self._pipeline:
            self._pipeline.set_optical_flow(enabled)

    def _on_mobile_stream(self, url: str):
        """Switch the camera source to a phone stream URL."""
        if not self._pipeline:
            return
        ok = self._pipeline.set_mobile_camera(url)
        if not ok:
            self._show_warning(
                f"Could not connect to phone camera.\n\n"
                f"URL: {url}\n\n"
                "Make sure:\n"
                "  • Phone and PC are on the same Wi-Fi\n"
                "  • IP Webcam / DroidCam app is running on your phone\n"
                "  • The IP address in the URL matches what the app shows"
            )

    def _on_calibrate_requested(self):
        """Start background calibration sequence."""
        if not self._pipeline:
            return
        self._pipeline.start_bg_calibration(
            on_complete=self._on_calibration_complete
        )
        self._calib_timer.start()

    def _poll_calibration(self):
        """Poll calibration progress and update the progress bar."""
        if not self._pipeline:
            self._calib_timer.stop()
            return
        progress = self._pipeline.get_calibration_progress()
        if progress < 0:
            self._calib_timer.stop()
            return
        self._controls.update_calibration_progress(progress)
        if progress >= 1.0:
            self._calib_timer.stop()

    def _on_calibration_complete(self, success: bool):
        """Called from pipeline thread when calibration finishes."""
        # Must update UI on the main thread — use QTimer.singleShot
        QTimer.singleShot(0, lambda: self._controls.update_calibration_progress(1.0))
        if success:
            QTimer.singleShot(0, lambda: self._tray.showMessage(
                "GrobeCam",
                "Background calibrated! AI accuracy has improved.",
                QSystemTrayIcon.MessageIcon.Information, 3000
            ))

    # ------------------------------------------------------------------
    # Virtual camera handlers
    # ------------------------------------------------------------------

    def _on_vcam_toggle(self, start: bool):
        if not self._pipeline:
            return
        vcam = self._pipeline.virtual_cam
        if not vcam.is_available():
            self._show_vcam_install_warning()
            self._controls.update_vcam_status(False)
            return
        if start:
            ok = vcam.start()
            if ok:
                self._controls.update_vcam_status(True, vcam.get_device_name())
                self._tray.showMessage(
                    "GrobeCam", f"Virtual camera started: {vcam.get_device_name()}",
                    QSystemTrayIcon.MessageIcon.Information, 3000
                )
            else:
                self._show_warning(
                    "Failed to start virtual camera.\n"
                    "Make sure OBS Virtual Camera is installed.\n"
                    "Install OBS Studio and enable its virtual camera."
                )
                self._controls.update_vcam_status(False)
        else:
            vcam.stop()
            self._controls.update_vcam_status(False)

    def _show_vcam_install_warning(self):
        msg = QMessageBox(self)
        msg.setWindowTitle("Virtual Camera Not Available")
        msg.setIcon(QMessageBox.Icon.Warning)
        msg.setText(
            "<b>pyvirtualcam is not installed.</b><br><br>"
            "To use the virtual camera feature:<br>"
            "1. Install OBS Studio from <b>obsproject.com</b><br>"
            "2. Enable OBS Virtual Camera in OBS<br>"
            "3. Run: <code>pip install pyvirtualcam</code><br>"
            "4. Restart GrobeCam"
        )
        msg.exec()

    # ------------------------------------------------------------------
    # Recording handlers
    # ------------------------------------------------------------------

    def _on_record_toggle(self, start: bool):
        if not self._pipeline:
            return
        recorder = self._pipeline.recorder
        if start:
            w, h = self._pipeline.get_actual_resolution()
            if w == 0:
                w, h = 1280, 720
            ok = recorder.start(w, h, fps=30)
            if not ok:
                self._show_warning("Could not start recording.\nCheck disk space and permissions.")
                self._controls.stop_recording_ui()
        else:
            path = recorder.stop()
            if path:
                self._tray.showMessage(
                    "GrobeCam", f"Recording saved:\n{os.path.basename(path)}",
                    QSystemTrayIcon.MessageIcon.Information, 4000
                )

    def _on_output_folder(self, folder: str):
        if self._pipeline:
            self._pipeline.recorder.set_output_dir(folder)

    # ------------------------------------------------------------------
    # Camera handlers
    # ------------------------------------------------------------------

    def _set_camera(self, index: int):
        for i, act in enumerate(self._cam_actions):
            act.setChecked(i == index)
        if self._pipeline:
            self._pipeline.set_camera_index(index)

    def _on_camera_changed(self, index: int):
        self._set_camera(index)

    def _set_resolution(self, width: int, height: int):
        if self._pipeline:
            self._pipeline.set_resolution(width, height)

    # ------------------------------------------------------------------
    # Menu actions
    # ------------------------------------------------------------------

    def _menu_open_bg_image(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open Background Image",
            os.path.expanduser("~/Pictures"),
            "Images (*.jpg *.jpeg *.png *.webp *.bmp)"
        )
        if path:
            self._on_bg_image(path)

    def _menu_open_bg_video(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open Video Background",
            os.path.expanduser("~/Videos"),
            "Videos (*.mp4 *.mov *.avi *.mkv)"
        )
        if path:
            self._on_bg_video(path)

    def _menu_open_recordings(self):
        import subprocess
        folder = os.path.abspath("./recordings")
        os.makedirs(folder, exist_ok=True)
        subprocess.Popen(f'explorer "{folder}"', shell=True)

    def _toggle_mirror(self):
        enabled = self._act_mirror.isChecked()
        self._on_mirror(enabled)

    def _show_about(self):
        msg = QMessageBox(self)
        msg.setWindowTitle("About GrobeCam")
        msg.setIcon(QMessageBox.Icon.Information)
        msg.setText(
            "<h2>GrobeCam v1.0.0</h2>"
            "<p>AI-powered background remover for PC.</p>"
            "<p>Works with Zoom, Google Meet, Microsoft Teams, and OBS Studio.</p>"
            "<p><b>Tech Stack:</b> Python, PyQt6, MediaPipe, OpenCV</p>"
            "<p><b>License:</b> MIT — Free and Open Source</p>"
            "<p>100% free, no subscriptions, no cloud.</p>"
        )
        msg.exec()

    # ------------------------------------------------------------------
    # Utility
    # ------------------------------------------------------------------

    def _show_warning(self, message: str):
        msg = QMessageBox(self)
        msg.setWindowTitle("GrobeCam Warning")
        msg.setIcon(QMessageBox.Icon.Warning)
        msg.setText(message)
        msg.exec()

    # ------------------------------------------------------------------
    # Window close / quit
    # ------------------------------------------------------------------

    def closeEvent(self, event):
        """Fully quit the application when the window is closed."""
        self._quit_app()
        event.accept()

    def _quit_app(self):
        """Fully quit: stop pipeline, save settings, exit."""
        self._save_settings()
        if self._pipeline:
            if self._pipeline.recorder.is_recording():
                self._pipeline.recorder.stop()
            self._pipeline.virtual_cam.release()
            self._pipeline.stop()
        self._tray.hide()
        QApplication.quit()

"""
GrobeCam — Live Preview Widget (v2 — Premium Redesign)
Displays the processed video feed with premium glassmorphic overlay indicators (LIVE, REC, FPS).
Handles aspect-ratio preservation, mirror mode, and custom high-fidelity placeholder vector graphics.
"""

import numpy as np
import cv2
from datetime import datetime

from PyQt6.QtWidgets import QLabel, QWidget, QVBoxLayout, QSizePolicy, QMenu, QFileDialog, QApplication
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QRect, QPoint, QSize
from PyQt6.QtGui import (
    QImage, QPixmap, QPainter, QColor, QFont, QPen,
    QBrush, QRadialGradient, QLinearGradient, QAction,
    QConicalGradient, QPainterPath
)


class SpinnerWidget(QWidget):
    """Animated loading spinner with a glowing gradient tail shown during camera initialization."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._angle = 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(25)  # Fast, smooth animation frame rate

    def _tick(self):
        self._angle = (self._angle + 5) % 360
        self.update()

    def paintEvent(self, event):
        if not self.isVisible():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        cx = self.width() / 2
        cy = self.height() / 2
        r = min(cx, cy) - 4

        # Draw dark track background
        track_pen = QPen(QColor("#252538"), 3)
        painter.setPen(track_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(QPoint(int(cx), int(cy)), int(r), int(r))

        # Draw glowing spinner with conical gradient
        grad = QConicalGradient(cx, cy, -self._angle)
        grad.setColorAt(0.0, QColor("#7c3aed"))       # Vibrant Purple
        grad.setColorAt(0.3, QColor("#06b6d4"))       # Bright Cyan
        grad.setColorAt(0.7, QColor(6, 182, 212, 0))  # Fade to transparent
        grad.setColorAt(1.0, QColor(124, 58, 237, 0))

        pen = QPen(QBrush(grad), 3)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawArc(int(cx - r), int(cy - r), int(r * 2), int(r * 2), 0, 360 * 16)

    def stop(self):
        self._timer.stop()
        self.hide()


class PreviewWidget(QWidget):
    """
    Live video preview widget displaying processed frames from the pipeline.

    Features:
        - Maintains 16:9 aspect ratio with letter/pillarboxing and rounded corners clipping
        - Overlay: Premium glassmorphic LIVE badge (top-left), REC badge (top-right), FPS (bottom-center)
        - Mirror mode toggle
        - Right-click context menu matching the deep dark theme
        - Custom vector-drawn camera placeholder (no cheap text emojis)
        - Custom vector-drawn alert shield for error state
    """

    screenshot_requested = pyqtSignal(np.ndarray)
    mirror_toggled = pyqtSignal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(480, 270)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        
        # Stylesheet matching deep space dark theme
        self.setStyleSheet("""
            PreviewWidget {
                background-color: #0f0f1a;
                border: 1px solid #2a2a42;
                border-radius: 12px;
            }
        """)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)

        # Current displayed pixmap
        self._pixmap: QPixmap | None = None

        # Last raw frame (BGR numpy array) for screenshot
        self._last_frame: np.ndarray | None = None

        # State
        self._state = "starting"  # 'starting' | 'live' | 'error'
        self._error_message = ""
        self._vcam_active = False
        self._recording = False
        self._fps_display = 0.0
        self._mirror = True

        # Overlay blink timer for REC badge
        self._blink_visible = True
        self._blink_timer = QTimer(self)
        self._blink_timer.timeout.connect(self._blink_tick)
        self._blink_timer.start(600)

        # Spinner
        self._spinner = SpinnerWidget(self)
        self._spinner.setGeometry(self.width() // 2 - 25, self.height() // 2 - 25, 50, 50)

        # Premium typography
        self._font_badge = QFont("Segoe UI", 9, QFont.Weight.Bold)
        self._font_badge.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.5)
        self._font_fps = QFont("Consolas", 9, QFont.Weight.Bold)
        self._font_message = QFont("Segoe UI", 16, QFont.Weight.Bold)
        self._font_sub = QFont("Segoe UI", 11)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        cx = self.width() // 2 - 25
        cy = self.height() // 2 - 25
        self._spinner.setGeometry(cx, cy, 50, 50)

    def _blink_tick(self):
        self._blink_visible = not self._blink_visible
        if self._recording:
            self.update()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def update_frame(self, bgr_frame: np.ndarray):
        """Receive a new BGR frame from the pipeline and schedule a repaint."""
        self._last_frame = bgr_frame
        h, w = bgr_frame.shape[:2]

        # Convert BGR → RGB
        rgb = cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB)
        img = QImage(rgb.data, w, h, w * 3, QImage.Format.Format_RGB888)
        self._pixmap = QPixmap.fromImage(img)

        if self._state != "live":
            self._state = "live"
            self._spinner.stop()

        self.update()

    def set_state_starting(self):
        """Show 'Camera Starting…' placeholder with spinner."""
        self._state = "starting"
        self._pixmap = None
        self._spinner.show()
        self.update()

    def set_state_error(self, message: str):
        """Show 'No Camera Found' error state."""
        self._state = "error"
        self._error_message = message
        self._pixmap = None
        self._spinner.stop()
        self.update()

    def set_vcam_active(self, active: bool):
        self._vcam_active = active
        self.update()

    def set_recording(self, recording: bool):
        self._recording = recording
        self.update()

    def set_fps(self, fps: float):
        self._fps_display = fps

    def set_mirror(self, enabled: bool):
        self._mirror = enabled

    # ------------------------------------------------------------------
    # Paint Events
    # ------------------------------------------------------------------

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        w = self.width()
        h = self.height()

        # Enforce rounded borders for everything drawn inside the preview area
        clip_path = QPainterPath()
        clip_path.addRoundedRect(0, 0, w, h, 12, 12)
        painter.setClipPath(clip_path)

        # Clear background
        painter.fillRect(0, 0, w, h, QColor("#0f0f1a"))

        if self._state == "live" and self._pixmap is not None:
            self._draw_video(painter, w, h)
            self._draw_overlays(painter, w, h)

        elif self._state == "starting":
            self._draw_placeholder(painter, w, h, "Camera Starting…", "Initializing AI model & stream…", is_error=False)

        elif self._state == "error":
            self._draw_placeholder(painter, w, h, "No Camera Found",
                                   self._error_message or "Check your webcam connection and try again.", is_error=True)

    def _draw_video(self, painter: QPainter, w: int, h: int):
        """Draw the video frame maintaining 16:9 aspect ratio."""
        px_w = self._pixmap.width()
        px_h = self._pixmap.height()
        aspect = px_w / px_h if px_h > 0 else 16 / 9

        target_w = w
        target_h = int(w / aspect)
        if target_h > h:
            target_h = h
            target_w = int(h * aspect)

        x = (w - target_w) // 2
        y = (h - target_h) // 2
        painter.drawPixmap(x, y, target_w, target_h, self._pixmap)

    def _draw_overlays(self, painter: QPainter, w: int, h: int):
        """Draw glassmorphic badges over the video frame."""
        margin = 16

        # --- LIVE badge (top-left) ---
        if self._vcam_active:
            self._draw_badge(painter, margin, margin, "● LIVE", "#10b981", "#059669")

        # --- REC badge (top-right) ---
        if self._recording and self._blink_visible:
            badge_w = 68
            self._draw_badge(painter, w - margin - badge_w, margin, "● REC", "#ef4444", "#dc2626")

        # --- FPS counter (bottom-center) ---
        fps_text = f"{self._fps_display:.1f} FPS"
        painter.setFont(self._font_fps)
        fm = painter.fontMetrics()
        txt_w = fm.horizontalAdvance(fps_text) + 16
        txt_h = fm.height() + 8
        fx = (w - txt_w) // 2
        fy = h - margin - txt_h

        # Translucent glassmorphic frame for FPS
        painter.setBrush(QBrush(QColor(15, 15, 26, 200)))
        painter.setPen(QPen(QColor("#2a2a42"), 1.2))
        painter.drawRoundedRect(fx, fy, txt_w, txt_h, txt_h // 2, txt_h // 2)
        
        # FPS text color matches overall premium cyan/purple accent balance
        painter.setPen(QColor("#06b6d4"))
        painter.drawText(fx + 8, fy + txt_h - fm.descent() - 4, fps_text)

    def _draw_badge(self, painter: QPainter, x: int, y: int,
                    text: str, text_color: str, accent_color: str):
        """Draw a pill-shaped translucent badge with subtle glowing border."""
        painter.setFont(self._font_badge)
        fm = painter.fontMetrics()
        tw = fm.horizontalAdvance(text)
        bw = tw + 16
        bh = fm.height() + 8

        # Glassmorphic background
        bg_col = QColor(accent_color)
        bg_col.setAlpha(35)
        painter.setBrush(QBrush(bg_col))

        # Thin bright border
        border_col = QColor(text_color)
        border_col.setAlpha(180)
        painter.setPen(QPen(border_col, 1.2))

        radius = bh // 2
        painter.drawRoundedRect(x, y, bw, bh, radius, radius)

        # Text
        painter.setPen(QColor(text_color))
        painter.drawText(x + 8, int(y + bh - fm.descent() - 4), text)

    def _draw_placeholder(self, painter: QPainter, w: int, h: int,
                           title: str, subtitle: str, is_error: bool = False):
        """Draws a premium splash screen with vector graphics (instead of emoji placeholders)."""
        # Elegant deep space gradient
        grad = QLinearGradient(0, 0, 0, h)
        grad.setColorAt(0.0, QColor("#141424"))
        grad.setColorAt(1.0, QColor("#090910"))
        painter.fillRect(0, 0, w, h, QBrush(grad))

        cx = w // 2
        cy = h // 2 - 30

        if not is_error:
            # --- STARTING STATE VECTOR GRAPHIC (Cyber Camera Lens) ---
            # Ambient radial glow
            glow = QRadialGradient(cx, cy, 70)
            glow.setColorAt(0.0, QColor(124, 58, 237, 50))  # Purple Glow
            glow.setColorAt(0.8, QColor(124, 58, 237, 5))
            glow.setColorAt(1.0, QColor(124, 58, 237, 0))
            painter.setBrush(QBrush(glow))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(cx - 70, cy - 70, 140, 140)

            # Outer Glass Circle
            painter.setBrush(QBrush(QColor("#1c1c30")))
            painter.setPen(QPen(QColor("#3a3a5e"), 1.5))
            painter.drawEllipse(cx - 36, cy - 36, 72, 72)

            # Camera Body Outline
            body_pen = QPen(QColor("#7c3aed"), 2)
            painter.setPen(body_pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(cx - 24, cy - 14, 48, 28, 5, 5)
            # Viewfinder bump
            painter.drawRoundedRect(cx - 10, cy - 19, 20, 6, 1.5, 1.5)

            # Glowing Lens Ring
            painter.setPen(QPen(QColor("#06b6d4"), 2))
            painter.drawEllipse(cx - 10, cy - 1, 20, 20)
            
            # Inner Glass Reflection
            lens_grad = QLinearGradient(cx - 6, cy + 3, cx + 6, cy + 15)
            lens_grad.setColorAt(0, QColor("#1e293b"))
            lens_grad.setColorAt(1, QColor("#090d16"))
            painter.setBrush(QBrush(lens_grad))
            painter.drawEllipse(cx - 6, cy + 3, 12, 12)

            # Highlight Glare
            painter.setBrush(QBrush(QColor(255, 255, 255, 200)))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(cx - 3, cy + 6, 3, 3)

        else:
            # --- ERROR STATE VECTOR GRAPHIC (Alert Shield) ---
            # Ambient radial glow
            glow = QRadialGradient(cx, cy, 70)
            glow.setColorAt(0.0, QColor(239, 68, 68, 50))  # Red Glow
            glow.setColorAt(0.8, QColor(239, 68, 68, 5))
            glow.setColorAt(1.0, QColor(239, 68, 68, 0))
            painter.setBrush(QBrush(glow))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(cx - 70, cy - 70, 140, 140)

            # Shield Outer Glass
            painter.setBrush(QBrush(QColor("#241c22")))
            painter.setPen(QPen(QColor("#4a2e36"), 1.5))
            painter.drawEllipse(cx - 36, cy - 36, 72, 72)

            # Vector Alert Triangle
            path = QPainterPath()
            path.moveTo(cx, cy - 18)
            path.lineTo(cx - 18, cy + 12)
            path.lineTo(cx + 18, cy + 12)
            path.closeSubpath()

            painter.setBrush(QBrush(QColor("#ef4444")))
            painter.setPen(QPen(QColor("#fca5a5"), 1.5))
            painter.drawPath(path)

            # Exclamation Mark
            painter.setPen(QPen(QColor("white"), 2.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(cx, cy - 6, cx, cy + 3)
            painter.drawPoint(cx, cy + 8)

        # Title Styling
        painter.setFont(self._font_message)
        painter.setPen(QColor("#f1f5f9"))
        fm = painter.fontMetrics()
        tw = fm.horizontalAdvance(title)
        painter.drawText((w - tw) // 2, cy + 65, title)

        # Subtitle Styling
        painter.setFont(self._font_sub)
        painter.setPen(QColor("#64748b"))
        fm2 = painter.fontMetrics()
        tw2 = fm2.horizontalAdvance(subtitle)
        painter.drawText((w - tw2) // 2, cy + 90, subtitle)

    # ------------------------------------------------------------------
    # Context Menu & Actions
    # ------------------------------------------------------------------

    def _show_context_menu(self, pos: QPoint):
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu {
                background-color: #1c1c2e;
                border: 1px solid #2e2e48;
                border-radius: 8px;
                padding: 4px;
            }
            QMenu::item {
                padding: 8px 20px;
                border-radius: 5px;
                color: #cdd6f4;
            }
            QMenu::item:selected {
                background-color: #7c3aed;
                color: white;
            }
        """)

        act_screenshot = QAction("📷  Save Screenshot", self)
        act_screenshot.triggered.connect(self._save_screenshot)

        act_mirror = QAction(f"🔁  Mirror {'OFF' if self._mirror else 'ON'}", self)
        act_mirror.triggered.connect(self._toggle_mirror)

        act_copy = QAction("📋  Copy Frame", self)
        act_copy.triggered.connect(self._copy_frame)

        menu.addAction(act_screenshot)
        menu.addAction(act_mirror)
        menu.addSeparator()
        menu.addAction(act_copy)
        menu.exec(self.mapToGlobal(pos))

    def _save_screenshot(self):
        if self._last_frame is None:
            return
        filename, _ = QFileDialog.getSaveFileName(
            self, "Save Screenshot", f"screenshot_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png",
            "Images (*.png *.jpg)"
        )
        if filename:
            cv2.imwrite(filename, self._last_frame)

    def _toggle_mirror(self):
        self._mirror = not self._mirror
        self.mirror_toggled.emit(self._mirror)

    def _copy_frame(self):
        if self._pixmap is None:
            return
        QApplication.clipboard().setPixmap(self._pixmap)

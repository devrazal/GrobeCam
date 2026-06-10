"""
GrobeCam — Application Entry Point
Initializes the Qt application, applies dark theme, shows splash screen,
and launches the main window.
"""

import sys
import os
import traceback

# ─── Suppress OpenCV + MediaPipe verbose logs ───────────────────────────────
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
os.environ.setdefault("GLOG_minloglevel", "3")
os.environ.setdefault("MEDIAPIPE_DISABLE_GPU", "1")

from PyQt6.QtWidgets import (
    QApplication, QSplashScreen, QMessageBox
)
from PyQt6.QtCore import Qt, QTimer, QSettings
from PyQt6.QtGui import QPixmap, QColor, QFont, QPainter, QLinearGradient, QBrush, QPen

from ui.styles import STYLESHEET


def make_splash_pixmap(w: int = 520, h: int = 280) -> QPixmap:
    """Generate a beautiful splash screen pixmap entirely in Qt."""
    px = QPixmap(w, h)
    px.fill(QColor("#1e1e2e"))

    painter = QPainter(px)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    # Gradient background
    grad = QLinearGradient(0, 0, w, h)
    grad.setColorAt(0, QColor("#1e1e2e"))
    grad.setColorAt(0.5, QColor("#20203a"))
    grad.setColorAt(1, QColor("#1a1a30"))
    painter.fillRect(0, 0, w, h, QBrush(grad))

    # Decorative purple glow circle
    glow_grad = QLinearGradient(w // 2 - 60, h // 2 - 60, w // 2 + 60, h // 2 + 60)
    glow_grad.setColorAt(0, QColor(124, 58, 237, 80))
    glow_grad.setColorAt(1, QColor(124, 58, 237, 0))
    painter.setBrush(QBrush(glow_grad))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawEllipse(w // 2 - 80, h // 2 - 100, 160, 160)

    # App name
    font_title = QFont("Segoe UI", 38, QFont.Weight.Bold)
    painter.setFont(font_title)
    painter.setPen(QColor("#cdd6f4"))
    fm = painter.fontMetrics()
    title = "GrobeCam"
    tw = fm.horizontalAdvance(title)
    painter.drawText((w - tw) // 2, h // 2 - 20, title)

    # Tagline
    font_tag = QFont("Segoe UI", 13)
    painter.setFont(font_tag)
    painter.setPen(QColor("#7c3aed"))
    tagline = "AI Background Remover  •  v1.0.0"
    fm2 = painter.fontMetrics()
    tw2 = fm2.horizontalAdvance(tagline)
    painter.drawText((w - tw2) // 2, h // 2 + 20, tagline)

    # Bottom border line (accent)
    pen = QPen(QColor("#7c3aed"), 3)
    painter.setPen(pen)
    painter.drawLine(40, h - 8, w - 40, h - 8)

    painter.end()
    return px


def apply_dark_palette(app: QApplication):
    """Apply a dark base palette to the QApplication."""
    from PyQt6.QtGui import QPalette
    palette = QPalette()
    dark = QColor("#1e1e2e")
    mid = QColor("#252535")
    light = QColor("#cdd6f4")
    accent = QColor("#7c3aed")

    palette.setColor(QPalette.ColorRole.Window, dark)
    palette.setColor(QPalette.ColorRole.WindowText, light)
    palette.setColor(QPalette.ColorRole.Base, mid)
    palette.setColor(QPalette.ColorRole.AlternateBase, dark)
    palette.setColor(QPalette.ColorRole.ToolTipBase, mid)
    palette.setColor(QPalette.ColorRole.ToolTipText, light)
    palette.setColor(QPalette.ColorRole.Text, light)
    palette.setColor(QPalette.ColorRole.Button, mid)
    palette.setColor(QPalette.ColorRole.ButtonText, light)
    palette.setColor(QPalette.ColorRole.BrightText, QColor("white"))
    palette.setColor(QPalette.ColorRole.Highlight, accent)
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("white"))
    palette.setColor(QPalette.ColorRole.Link, accent)

    app.setPalette(palette)


def global_exception_handler(exc_type, exc_value, exc_tb):
    """Catch unhandled exceptions and show a friendly dialog."""
    error_msg = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
    print(f"[UNHANDLED EXCEPTION]\n{error_msg}")

    # Write to error.log for production debugging
    from utils.paths import get_app_dir
    log_path = os.path.join(get_app_dir(), "error.log")
    try:
        with open(log_path, "a") as f:
            import datetime
            f.write(f"\n--- Crash at {datetime.datetime.now()} ---\n{error_msg}\n")
    except Exception:
        pass

    # Try to show a Qt dialog if the app is running
    app = QApplication.instance()
    if app:
        try:
            msg = QMessageBox()
            msg.setWindowTitle("GrobeCam — Unexpected Error")
            msg.setIcon(QMessageBox.Icon.Critical)
            msg.setText(
                "<b>An unexpected error occurred.</b><br><br>"
                "GrobeCam will attempt to continue.<br>"
                "If the problem persists, please restart the application."
            )
            msg.setDetailedText(error_msg)
            msg.exec()
        except Exception:
            pass


def main():
    # High DPI support
    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")

    app = QApplication(sys.argv)
    app.setApplicationName("GrobeCam")
    app.setApplicationVersion("1.0.0")
    app.setOrganizationName("GrobeCam")

    # Install global exception handler
    sys.excepthook = global_exception_handler

    # Apply dark palette + stylesheet
    apply_dark_palette(app)
    app.setStyleSheet(STYLESHEET)

    # Font
    font = app.font()
    font.setFamily("Segoe UI")
    font.setPointSize(10)
    app.setFont(font)

    # Splash screen
    splash_px = make_splash_pixmap(520, 280)
    splash = QSplashScreen(splash_px)
    splash.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
    splash.show()
    app.processEvents()

    # Model Downloader integration
    from core.downloader import ModelDownloader
    downloader = ModelDownloader()

    # Reference to keep window alive
    app._main_window = None

    def on_progress(text: str):
        splash.showMessage(text, Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignHCenter, QColor("#cdd6f4"))
        app.processEvents()

    def on_download_complete(success: bool):
        # Import and create main window ONLY after download finishes
        from ui.main_window import MainWindow
        app._main_window = MainWindow()
        
        # Handle Ctrl+C gracefully
        import signal
        signal.signal(signal.SIGINT, lambda *args: app._main_window._quit_app())

        app._main_window.show()
        app._main_window.raise_()
        app._main_window.activateWindow()
        splash.finish(app._main_window)

    downloader.progress_updated.connect(on_progress)
    downloader.download_complete.connect(on_download_complete)
    downloader.start()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()

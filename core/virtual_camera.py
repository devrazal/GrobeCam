"""
GrobeCam — Virtual Camera Output
Sends processed frames to a virtual camera device (OBS Virtual Camera / pyvirtualcam).
"""

import numpy as np
import threading


class VirtualCamera:
    """
    Wraps pyvirtualcam to output processed frames as a virtual webcam.
    Gracefully handles cases where pyvirtualcam is not installed.
    """

    def __init__(self, width: int = 1280, height: int = 720, fps: int = 30):
        self._width = width
        self._height = height
        self._fps = fps
        self._camera = None
        self._available = False
        self._device_name = "None"
        self._lock = threading.Lock()
        self._active = False

        self._try_init()

    def _try_init(self):
        """Attempt to initialize pyvirtualcam. Sets _available based on result."""
        try:
            import pyvirtualcam
            self._pyvirtualcam = pyvirtualcam
            self._available = True
            print("[VirtualCamera] pyvirtualcam is available.")
        except ImportError:
            self._pyvirtualcam = None
            self._available = False
            print("[VirtualCamera] pyvirtualcam not installed — virtual camera disabled.")

    def start(self) -> bool:
        """
        Open the virtual camera device.
        Returns True on success, False on failure.
        """
        if not self._available:
            return False

        with self._lock:
            if self._active:
                return True
            try:
                fmt = self._pyvirtualcam.PixelFormat.BGR
                self._camera = self._pyvirtualcam.Camera(
                    width=self._width,
                    height=self._height,
                    fps=self._fps,
                    fmt=fmt,
                    print_fps=False,
                )
                self._device_name = self._camera.device
                self._active = True
                print(f"[VirtualCamera] Opened device: {self._device_name}")
                return True
            except Exception as e:
                print(f"[VirtualCamera] Failed to open virtual camera: {e}")
                self._camera = None
                self._active = False
                return False

    def send_frame(self, bgr_frame: np.ndarray):
        """
        Send a BGR frame to the virtual camera.
        Handles resizing if frame dimensions don't match initialized size.
        """
        if not self._active or self._camera is None:
            return

        with self._lock:
            try:
                if bgr_frame.shape[1] != self._width or bgr_frame.shape[0] != self._height:
                    import cv2
                    bgr_frame = cv2.resize(bgr_frame, (self._width, self._height))

                self._camera.send(bgr_frame)
                self._camera.sleep_until_next_frame()
            except Exception as e:
                # Don't let virtual camera errors crash the pipeline
                pass

    def stop(self):
        """Stop and release the virtual camera device."""
        with self._lock:
            if self._camera is not None:
                try:
                    self._camera.__exit__(None, None, None)
                except Exception:
                    pass
                self._camera = None
            self._active = False
            self._device_name = "None"
            print("[VirtualCamera] Device released.")

    def is_available(self) -> bool:
        """Return True if pyvirtualcam is installed on this system."""
        return self._available

    def is_active(self) -> bool:
        """Return True if the virtual camera is currently running."""
        return self._active

    def get_device_name(self) -> str:
        """Return the name of the virtual camera device (e.g. 'OBS Virtual Camera')."""
        return self._device_name

    def set_resolution(self, width: int, height: int):
        """Update the output resolution. Requires stopping and restarting the camera."""
        was_active = self._active
        if was_active:
            self.stop()
        self._width = width
        self._height = height
        if was_active:
            self.start()

    def release(self):
        """Alias for stop() — used in cleanup sequences."""
        self.stop()

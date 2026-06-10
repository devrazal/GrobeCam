"""
GrobeCam — Main Video Pipeline Thread
Captures webcam frames, runs AI segmentation, composites the background,
and distributes the result to the UI preview, virtual camera, and recorder.
"""

import threading
import queue
import time
import cv2
import numpy as np

from core.segmenter import Segmenter
from core.compositor import Compositor
from core.virtual_camera import VirtualCamera
from core.recorder import Recorder
from core.performance import PerformanceMonitor
from core.guided_filter import GuidedFilterRefiner
from core.bg_subtractor import BackgroundSubtractor
from core.bg_calibrator import BackgroundCalibrator
from core.temporal_smoother import TemporalSmoother


class Pipeline(threading.Thread):
    """
    Background daemon thread that runs the full GrobeCam video pipeline.

    Frame flow:
        WebcamCapture → Segmenter → Compositor → [UI Queue, VirtualCamera, Recorder]

    Thread safety:
        All settings are changed via thread-safe methods.
        UI frames are sent via callback (must be called from pipeline thread,
        use Qt signals in the consumer to marshal to main thread).
    """

    def __init__(
        self,
        on_frame_callback,
        on_stats_callback,
        on_error_callback,
    ):
        super().__init__(daemon=True, name="GrobeCam-Pipeline")
        self._on_frame = on_frame_callback
        self._on_stats = on_stats_callback
        self._on_error = on_error_callback

        # State
        self._running = False
        self._paused = False
        self._lock = threading.Lock()

        # Camera settings
        self._camera_index = 0
        self._target_width = 1280
        self._target_height = 720
        self._target_fps = 30
        self._mobile_stream = False  # True when using phone camera URL

        # Actual camera resolution (reported after open)
        self._actual_width = 0
        self._actual_height = 0
        self._actual_fps = 0.0

        # Core components
        self.segmenter = Segmenter(quality="balanced")
        self.compositor = Compositor()
        self.virtual_cam = VirtualCamera(width=1280, height=720, fps=30)
        self.recorder = Recorder()
        self.perf = PerformanceMonitor()

        # Accuracy upgrade components
        self._guided_filter = GuidedFilterRefiner(radius=8, eps=0.008, use_color=True)
        self._bg_subtractor = BackgroundSubtractor(history=120)
        self._bg_calibrator = BackgroundCalibrator(capture_seconds=3.0)
        self._temporal_smoother = TemporalSmoother(alpha=0.65, use_optical_flow=True)

        # Attach to segmenter so get_mask() can use them all
        self.segmenter.guided_filter = self._guided_filter
        self.segmenter.bg_subtractor = self._bg_subtractor
        self.segmenter.bg_calibrator = self._bg_calibrator
        self.segmenter.temporal_smoother = self._temporal_smoother

        # Start background learning immediately
        self._bg_subtractor.start_learning()

        # FPS tracking (rolling window)
        self._fps_times: list = []
        self._fps_window = 30
        self._current_fps = 0.0
        self._last_ai_ms = 0.0
        self._stats_timer = 0.0

        # Mirror flag
        self._mirror = True

    # ------------------------------------------------------------------
    # Thread entry point
    # ------------------------------------------------------------------

    def run(self):
        """Main pipeline loop. Runs until stop() is called."""
        self._running = True
        cap = None
        restart_attempts = 0
        max_restarts = 5

        while self._running:
            try:
                cap = self._open_camera()
                if cap is None:
                    self._on_error("Camera not found. Please check your webcam connection.")
                    self._wait_for_camera(cap)
                    continue

                restart_attempts = 0
                self._pipeline_loop(cap)

            except Exception as e:
                import traceback
                err_str = f"Pipeline error: {e}\n{traceback.format_exc()}"
                print(err_str)
                restart_attempts += 1
                if restart_attempts <= max_restarts:
                    self._on_error(f"Camera error — reconnecting... (attempt {restart_attempts})")
                    time.sleep(3)
                else:
                    self._on_error("Camera failed repeatedly. Please restart GrobeCam.")
                    break
            finally:
                if cap is not None:
                    cap.release()
                    cap = None

        # Cleanup
        self.segmenter.release()
        self.virtual_cam.release()
        if self.recorder.is_recording():
            self.recorder.stop()
        self.perf.stop()

    def _pipeline_loop(self, cap: cv2.VideoCapture):
        """Inner loop that reads frames and processes them."""
        while self._running:
            if self._paused:
                time.sleep(0.05)
                continue

            ret, frame = cap.read()
            if not ret:
                raise RuntimeError("Camera read failed — device may have been disconnected.")

            # AI segmentation
            t0 = time.perf_counter()
            mask = self.segmenter.get_mask(frame)
            t1 = time.perf_counter()
            self._last_ai_ms = (t1 - t0) * 1000.0

            # Background composite
            output = self.compositor.composite(frame, mask)

            # Mirror
            with self._lock:
                mirror = self._mirror
            if mirror:
                output = cv2.flip(output, 1)

            # Send to virtual camera (non-blocking)
            if self.virtual_cam.is_active():
                self.virtual_cam.send_frame(output)

            # Send to recorder
            if self.recorder.is_recording():
                ok = self.recorder.write_frame(output)
                if not ok:
                    self._on_error("Disk full — recording stopped automatically.")
                    self.recorder.stop()

            # Send to UI (non-blocking drop)
            self._on_frame(output)

            # FPS tracking
            now = time.perf_counter()
            self._fps_times.append(now)
            if len(self._fps_times) > self._fps_window:
                self._fps_times.pop(0)
            if len(self._fps_times) >= 2:
                elapsed = self._fps_times[-1] - self._fps_times[0]
                self._current_fps = (len(self._fps_times) - 1) / elapsed if elapsed > 0 else 0.0

            # Stats callback (every 1 second)
            if now - self._stats_timer >= 1.0:
                self._stats_timer = now
                cpu = self.perf.get_cpu_percent()
                ram = self.perf.get_ram_mb()
                # Auto-quality adjustment
                self.segmenter.auto_adjust_quality(cpu)
                stats = {
                    "fps": round(self._current_fps, 1),
                    "ai_ms": round(self._last_ai_ms, 1),
                    "cpu": round(cpu, 1),
                    "ram_mb": round(ram, 1),
                    "cam_w": self._actual_width,
                    "cam_h": self._actual_height,
                    "recording": self.recorder.is_recording(),
                    "rec_elapsed": self.recorder.get_elapsed_str(),
                    "vcam_active": self.virtual_cam.is_active(),
                    "vcam_device": self.virtual_cam.get_device_name(),
                    "model_type": self.segmenter.get_model_type(),
                    "bg_calibrated": self._bg_calibrator.is_calibrated(),
                }
                self._on_stats(stats)

    def _open_camera(self) -> cv2.VideoCapture | None:
        """Open and configure the webcam or mobile stream. Returns VideoCapture or None."""
        with self._lock:
            idx = self._camera_index
            tw, th, tfps = self._target_width, self._target_height, self._target_fps
            is_url = isinstance(idx, str)

        if is_url:
            # Mobile stream via network (IP Webcam / DroidCam)
            cap = cv2.VideoCapture(idx, cv2.CAP_FFMPEG)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 2)
        else:
            cap = cv2.VideoCapture(idx, cv2.CAP_DSHOW)  # DirectShow on Windows

        if not cap.isOpened():
            cap = cv2.VideoCapture(idx)  # Fallback to default backend
        if not cap.isOpened():
            return None

        # Try to set requested resolution
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, tw)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, th)
        cap.set(cv2.CAP_PROP_FPS, tfps)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 2)  # Minimal buffer for low latency

        # Read actual values
        self._actual_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self._actual_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        self._actual_fps = cap.get(cv2.CAP_PROP_FPS)

        # Warm up: read and discard a few frames
        for _ in range(3):
            cap.read()

        print(
            f"[Pipeline] Camera {idx} opened: "
            f"{self._actual_width}x{self._actual_height} @ {self._actual_fps:.1f}fps"
        )
        return cap

    def _wait_for_camera(self, cap):
        """Wait and retry camera connection every 3 seconds."""
        for _ in range(10):
            if not self._running:
                return
            time.sleep(3)
            test = cv2.VideoCapture(self._camera_index)
            if test.isOpened():
                test.release()
                return
        self._running = False

    # ------------------------------------------------------------------
    # Control methods (thread-safe)
    # ------------------------------------------------------------------

    def stop(self):
        """Signal the pipeline to stop and wait for it to finish."""
        self._running = False
        self.join(timeout=3.0)

    def pause(self):
        """Pause frame processing (camera stays open)."""
        self._paused = True

    def resume(self):
        """Resume frame processing."""
        self._paused = False

    def set_camera_index(self, index: int):
        """Change the webcam device index. Takes effect on next restart."""
        with self._lock:
            self._camera_index = index

    def set_mirror(self, enabled: bool):
        """Enable or disable horizontal mirror of the preview."""
        with self._lock:
            self._mirror = enabled

    def set_resolution(self, width: int, height: int):
        """Set the target camera resolution."""
        with self._lock:
            self._target_width = width
            self._target_height = height

    def set_mobile_camera(self, url: str) -> bool:
        """
        Switch camera source to a phone stream URL (IP Webcam / DroidCam).
        Validates the stream is reachable before switching.

        Args:
            url: HTTP or RTSP stream URL from the phone app.
                 e.g. 'http://192.168.1.5:8080/video'
                      'rtsp://192.168.1.5:8080/h264_ulaw.sdp'

        Returns:
            True if the stream was reachable and camera was switched, False otherwise.
        """
        print(f"[Pipeline] Testing mobile camera stream: {url}")
        # Quick reachability test (try to open with a short timeout)
        test = cv2.VideoCapture(url, cv2.CAP_FFMPEG)
        test.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        ok = test.isOpened()
        if ok:
            ret, _ = test.read()
            ok = ret
        test.release()

        if not ok:
            print(f"[Pipeline] Mobile stream not reachable: {url}")
            return False

        with self._lock:
            self._camera_index = url   # str URL instead of int index
            self._mobile_stream = True
        print(f"[Pipeline] Switched to mobile camera: {url}")
        # Reset segmenter recurrent state for new camera
        self.segmenter.reset_state()
        return True

    def get_available_cameras(self) -> list:
        """
        Detect available camera indices (0–4).
        Returns a list of working camera indices.
        """
        found = []
        for i in range(5):
            cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)
            if cap.isOpened():
                found.append(i)
                cap.release()
        return found if found else [0]

    def get_actual_resolution(self) -> tuple:
        """Return (width, height) of the currently opened camera."""
        return (self._actual_width, self._actual_height)

    def get_actual_fps(self) -> float:
        """Return the camera's reported FPS."""
        return self._actual_fps

    def get_current_fps(self) -> float:
        """Return the pipeline's measured processing FPS."""
        return self._current_fps

    def start_bg_calibration(self, on_complete=None):
        """Start background calibration (person must step out of frame for 3 sec)."""
        self._bg_calibrator.start_capture(on_complete=on_complete)

    def reset_bg_calibration(self):
        """Clear the calibration reference."""
        self._bg_calibrator.reset()

    def set_model(self, model: str):
        """Switch AI model: 'rvm' | 'mediapipe' | 'hsv'"""
        self.segmenter.switch_model(model)
        self._temporal_smoother.reset()

    def set_guided_filter(self, enabled: bool):
        """Enable or disable guided filter edge refinement."""
        self.segmenter.set_guided_filter(enabled)

    def set_optical_flow(self, enabled: bool):
        """Enable or disable optical flow temporal warping."""
        self._temporal_smoother.set_optical_flow(enabled)

    def get_calibration_progress(self) -> float:
        """Return calibration progress 0.0–1.0, or -1 if not capturing."""
        if self._bg_calibrator.is_capturing():
            return self._bg_calibrator.get_progress()
        return -1.0

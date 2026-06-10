"""
GrobeCam — Recorder
Handles video recording using OpenCV's VideoWriter.
"""

import cv2
import os
import threading
import time
from datetime import datetime


class Recorder:
    """Records processed video frames to an MP4 file using OpenCV VideoWriter."""

    def __init__(self, output_dir: str = "./recordings"):
        self._output_dir = os.path.abspath(output_dir)
        self._writer: cv2.VideoWriter | None = None
        self._recording = False
        self._start_time: float = 0.0
        self._current_file: str = ""
        self._lock = threading.Lock()
        self._width = 1280
        self._height = 720
        self._fps = 30
        self._frames_written = 0
        os.makedirs(self._output_dir, exist_ok=True)

    def set_output_dir(self, path: str):
        """Change the output directory for recordings."""
        self._output_dir = os.path.abspath(path)
        os.makedirs(self._output_dir, exist_ok=True)

    def get_output_dir(self) -> str:
        """Return the current output directory."""
        return self._output_dir

    def start(self, width: int, height: int, fps: int = 30) -> bool:
        """
        Start a new recording session.
        Returns True on success, False on failure.
        """
        with self._lock:
            if self._recording:
                return False

            self._width = width
            self._height = height
            self._fps = fps

            timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
            filename = f"recording_{timestamp}.mp4"
            self._current_file = os.path.join(self._output_dir, filename)

            # Try mp4v codec first, then fallback
            fourcc = cv2.VideoWriter_fourcc(*"mp4v")
            self._writer = cv2.VideoWriter(
                self._current_file, fourcc, fps, (width, height)
            )

            if not self._writer.isOpened():
                # Try XVID as fallback
                fallback_file = self._current_file.replace(".mp4", ".avi")
                self._current_file = fallback_file
                fourcc = cv2.VideoWriter_fourcc(*"XVID")
                self._writer = cv2.VideoWriter(
                    self._current_file, fourcc, fps, (width, height)
                )
                if not self._writer.isOpened():
                    self._writer = None
                    return False

            self._recording = True
            self._start_time = time.perf_counter()
            self._frames_written = 0
            return True

    def write_frame(self, frame) -> bool:
        """
        Write a single frame to the current recording.
        Returns True if written, False if not recording or disk full.
        """
        with self._lock:
            if not self._recording or self._writer is None:
                return False
            try:
                # Check disk space (need at least 100MB free)
                stat = os.statvfs(self._output_dir) if hasattr(os, "statvfs") else None
                if stat and (stat.f_bavail * stat.f_frsize) < 100 * 1024 * 1024:
                    return False  # Caller should stop recording
                
                # Calculate how many frames should have been written by now
                elapsed = time.perf_counter() - self._start_time
                expected_frames = int(elapsed * self._fps)
                
                # Duplicate frames if pipeline is slower than target fps
                # Drop frames (do not write) if pipeline is faster
                while self._frames_written < expected_frames:
                    self._writer.write(frame)
                    self._frames_written += 1
                    
                return True
            except Exception:
                return False

    def stop(self) -> str:
        """
        Stop the recording and finalize the file.
        Returns the path of the saved file, or "" if nothing was recorded.
        """
        with self._lock:
            if not self._recording:
                return ""
            self._recording = False
            if self._writer is not None:
                self._writer.release()
                self._writer = None
            return self._current_file

    def is_recording(self) -> bool:
        """Return True if currently recording."""
        return self._recording

    def get_elapsed_seconds(self) -> float:
        """Return number of seconds elapsed since recording started."""
        if not self._recording:
            return 0.0
        return time.perf_counter() - self._start_time

    def get_elapsed_str(self) -> str:
        """Return elapsed time as HH:MM:SS string."""
        total = int(self.get_elapsed_seconds())
        h = total // 3600
        m = (total % 3600) // 60
        s = total % 60
        return f"{h:02d}:{m:02d}:{s:02d}"

    def get_current_file(self) -> str:
        """Return path to the file currently being written."""
        return self._current_file

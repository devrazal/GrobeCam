"""
GrobeCam — Background Compositor
Handles all background modes: static image, video loop, blur, solid color, green screen.
Composites the person foreground over the selected background using mask blending.
"""

import cv2
import numpy as np
import threading
import os
from PIL import Image


class Compositor:
    """
    Composites a segmented foreground (person) over various background types.

    Background modes:
        'none'        — pass-through (no background replacement)
        'image'       — static image file
        'video'       — looping video file (pre-buffered)
        'blur'        — Gaussian blur of original frame
        'color'       — solid fill color
        'greenscreen' — pure green (#00B140) background
    """

    BLUR_KERNELS = {
        "light": 31,
        "medium": 55,
        "heavy": 99,
    }

    def __init__(self):
        self._lock = threading.Lock()
        self._mode = "none"

        # Image background
        self._bg_image_path: str = ""
        self._bg_image_original: np.ndarray | None = None
        self._bg_image_cached: np.ndarray | None = None
        self._cached_size: tuple = (0, 0)

        # Video background
        self._video_path: str = ""
        self._video_frames: list = []   # Pre-buffered frames (BGR numpy arrays)
        self._video_index: int = 0
        self._video_fps: float = 30.0
        self._video_frame_count: int = 0

        # Blur background
        self._blur_strength: str = "medium"

        # Color background
        self._color_rgb: tuple = (0, 0, 0)  # (R, G, B)

        # Color matching
        self._color_match_enabled: bool = False

    # ------------------------------------------------------------------
    # Public: Set background mode
    # ------------------------------------------------------------------

    def set_none(self):
        """Pass-through mode: show original unprocessed frame."""
        with self._lock:
            self._mode = "none"

    def set_image_background(self, path: str) -> bool:
        """
        Load a static image as background.
        Returns True on success, False if the file cannot be loaded.
        """
        if not os.path.isfile(path):
            return False
        try:
            img = Image.open(path).convert("RGB")
            bgr = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
            with self._lock:
                self._bg_image_path = path
                self._bg_image_original = bgr
                self._bg_image_cached = None  # Force re-cache on next frame
                self._cached_size = (0, 0)
                self._mode = "image"
            return True
        except Exception as e:
            print(f"[Compositor] Cannot load image background '{path}': {e}")
            return False

    def set_video_background(self, path: str, max_buffer_frames: int = 90) -> bool:
        """
        Load a video as background, pre-buffering up to max_buffer_frames into RAM.
        Returns True on success, False if the file cannot be opened.
        """
        if not os.path.isfile(path):
            return False
        try:
            cap = cv2.VideoCapture(path)
            if not cap.isOpened():
                return False

            fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
            frames = []
            count = 0
            while count < max_buffer_frames:
                ret, frame = cap.read()
                if not ret:
                    break
                frames.append(frame)
                count += 1
            cap.release()

            if not frames:
                return False

            with self._lock:
                self._video_path = path
                self._video_frames = frames
                self._video_fps = fps
                self._video_frame_count = len(frames)
                self._video_index = 0
                self._mode = "video"
            print(f"[Compositor] Video background: buffered {len(frames)} frames @ {fps:.1f}fps")
            return True
        except Exception as e:
            print(f"[Compositor] Cannot load video background '{path}': {e}")
            return False

    def set_blur_background(self, strength: str = "medium"):
        """
        Set the background to a Gaussian blur of the original frame.
        strength: 'light' | 'medium' | 'heavy'
        """
        with self._lock:
            self._blur_strength = strength if strength in self.BLUR_KERNELS else "medium"
            self._mode = "blur"

    def set_color_background(self, rgb: tuple):
        """
        Set a solid color background.
        rgb: (R, G, B) tuple, each 0–255.
        """
        with self._lock:
            self._color_rgb = rgb
            self._mode = "color"

    def set_green_screen(self):
        """Set the background to a chroma-key-friendly pure green (#00B140)."""
        with self._lock:
            self._color_rgb = (0, 177, 64)  # RGB for #00B140
            self._mode = "greenscreen"

    def set_color_match(self, enabled: bool):
        """Toggle the subtle foreground color-grading to match background lighting."""
        with self._lock:
            self._color_match_enabled = enabled

    # ------------------------------------------------------------------
    # Internal: Build background frame
    # ------------------------------------------------------------------

    def _get_background(self, frame: np.ndarray) -> np.ndarray:
        """
        Return the background frame (BGR, same size as input frame) for the current mode.
        This is called once per composite() call. Must be called within the lock.
        """
        h, w = frame.shape[:2]
        mode = self._mode

        if mode == "none":
            return frame.copy()

        elif mode == "image":
            if self._bg_image_original is None:
                return np.zeros_like(frame)
            if self._cached_size != (w, h) or self._bg_image_cached is None:
                self._bg_image_cached = cv2.resize(
                    self._bg_image_original, (w, h), interpolation=cv2.INTER_LANCZOS4
                )
                self._cached_size = (w, h)
            return self._bg_image_cached.copy()

        elif mode == "video":
            if not self._video_frames:
                return np.zeros_like(frame)
            vframe = self._video_frames[self._video_index % self._video_frame_count]
            self._video_index = (self._video_index + 1) % self._video_frame_count
            if vframe.shape[1] != w or vframe.shape[0] != h:
                vframe = cv2.resize(vframe, (w, h), interpolation=cv2.INTER_LINEAR)
            return vframe.copy()

        elif mode == "blur":
            k = self.BLUR_KERNELS.get(self._blur_strength, 55)
            if k % 2 == 0:
                k += 1
            return cv2.GaussianBlur(frame, (k, k), 0)

        elif mode in ("color", "greenscreen"):
            r, g, b = self._color_rgb
            bg = np.full((h, w, 3), (b, g, r), dtype=np.uint8)  # OpenCV is BGR
            return bg

        return np.zeros_like(frame)

    def _apply_color_match(self, foreground_f32: np.ndarray, bg: np.ndarray) -> np.ndarray:
        """
        Subtle color grading: tint the foreground slightly to match background lighting.
        Uses a 10% blend of the background's average color as a tint overlay.
        """
        avg_color = bg.mean(axis=(0, 1))  # BGR average
        tint = np.full_like(foreground_f32, avg_color, dtype=np.float32)
        # 12% tint applied to foreground
        return cv2.addWeighted(foreground_f32, 0.88, tint, 0.12, 0)

    # ------------------------------------------------------------------
    # Public: Composite
    # ------------------------------------------------------------------

    def composite(self, frame: np.ndarray, mask: np.ndarray) -> np.ndarray:
        """
        Composite the person (foreground) over the selected background.

        Args:
            frame: BGR uint8 frame from camera.
            mask:  float32 mask (0.0=background, 1.0=person), same H×W as frame.

        Returns:
            BGR uint8 composited frame.
        """
        with self._lock:
            if self._mode == "none":
                return frame.copy()

            bg = self._get_background(frame)
            h, w = frame.shape[:2]

            # Ensure mask matches frame size
            if mask.shape != (h, w):
                mask = cv2.resize(mask, (w, h), interpolation=cv2.INTER_LINEAR)

            # Build 3-channel mask for broadcasting
            mask3 = np.stack([mask, mask, mask], axis=-1)  # (H, W, 3) float32

            # Convert to float32 for blending math
            fg_f = frame.astype(np.float32)
            bg_f = bg.astype(np.float32)

            # Optional: color-match foreground to background lighting
            if self._color_match_enabled:
                fg_f = self._apply_color_match(fg_f, bg)

            # Alpha compositing: foreground * mask + background * (1 - mask)
            foreground_part = fg_f * mask3
            background_part = bg_f * (1.0 - mask3)
            output = np.clip(foreground_part + background_part, 0, 255).astype(np.uint8)

            return output

    def get_mode(self) -> str:
        """Return the current background mode string."""
        return self._mode

    def get_bg_path(self) -> str:
        """Return the path of the currently loaded background file."""
        with self._lock:
            if self._mode == "image":
                return self._bg_image_path
            elif self._mode == "video":
                return self._video_path
            return ""

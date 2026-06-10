"""
GrobeCam — Background Calibrator
Captures a clean background reference (without the person) at session start.
Uses this reference to dramatically improve AI segmentation accuracy by:
  1. Forcing background pixels that match the reference → 0 (definitely background)
  2. Boosting pixels that differ from reference → person hint
"""

import cv2
import numpy as np
import threading
import time


class BackgroundCalibrator:
    """
    Captures a clean background reference image and uses it as a prior
    to improve segmentation accuracy.

    Workflow:
        1. User clicks "Calibrate" or app auto-calibrates at startup
        2. 3-second countdown shown in UI
        3. 30 frames averaged → stable background reference
        4. Each frame: compute pixel diff vs reference
        5. Pixels with low diff → background (mask → 0)
        6. Pixels with high diff → foreground hint

    This is the technique used by professional virtual camera software.
    """

    def __init__(self, capture_seconds: float = 3.0, fps: float = 30.0):
        self._lock = threading.Lock()
        self._capture_seconds = capture_seconds
        self._fps = fps
        self._frames_needed = int(capture_seconds * fps)
        self._frames_needed = max(20, min(90, self._frames_needed))

        self._bg_reference: np.ndarray | None = None  # float32 BGR [0,255]
        self._is_calibrated = False
        self._is_capturing = False
        self._capture_frames: list = []
        self._capture_progress = 0.0  # 0.0 → 1.0
        self._on_complete = None  # callback(success: bool)

        # Sensitivity: how different a pixel must be to be considered foreground
        self._diff_threshold = 25.0   # pixel intensity difference (0–255)
        self._blend_strength = 0.35   # how strongly calibration overrides AI mask

    # ------------------------------------------------------------------
    # Calibration capture
    # ------------------------------------------------------------------

    def start_capture(self, on_complete=None):
        """
        Start background capture sequence. Person must NOT be in frame.

        Args:
            on_complete: Optional callback(success: bool) called when done.
        """
        with self._lock:
            self._is_capturing = True
            self._capture_frames = []
            self._capture_progress = 0.0
            self._on_complete = on_complete
            print("[BGCalibrator] Capture started — please step out of frame.")

    def feed_frame(self, frame_bgr: np.ndarray) -> float:
        """
        Feed a frame during calibration capture.

        Args:
            frame_bgr: BGR camera frame.

        Returns:
            Progress 0.0–1.0, or -1.0 if not currently capturing.
        """
        with self._lock:
            if not self._is_capturing:
                return -1.0

            self._capture_frames.append(frame_bgr.astype(np.float32))
            self._capture_progress = len(self._capture_frames) / self._frames_needed

            if len(self._capture_frames) >= self._frames_needed:
                self._finalize_capture()

            return self._capture_progress

    def _finalize_capture(self):
        """Average captured frames to build a stable background reference."""
        if not self._capture_frames:
            self._is_capturing = False
            if self._on_complete:
                self._on_complete(False)
            return

        stacked = np.stack(self._capture_frames, axis=0)
        self._bg_reference = stacked.mean(axis=0).astype(np.float32)
        self._is_calibrated = True
        self._is_capturing = False
        self._capture_frames = []
        print(f"[BGCalibrator] Calibration complete. "
              f"Reference shape: {self._bg_reference.shape}")

        if self._on_complete:
            self._on_complete(True)

    # ------------------------------------------------------------------
    # Runtime: apply calibration to AI mask
    # ------------------------------------------------------------------

    def apply(self, frame_bgr: np.ndarray,
              ai_mask: np.ndarray) -> np.ndarray:
        """
        Apply the background reference to refine an AI mask.

        Args:
            frame_bgr: Current BGR camera frame (uint8).
            ai_mask:   AI segmentation mask float32 [0, 1].

        Returns:
            Refined float32 mask [0, 1].
        """
        with self._lock:
            if not self._is_calibrated or self._bg_reference is None:
                return ai_mask

            try:
                frame_f = frame_bgr.astype(np.float32)

                # Resize reference to match current frame if needed
                if self._bg_reference.shape[:2] != frame_f.shape[:2]:
                    h, w = frame_f.shape[:2]
                    ref = cv2.resize(self._bg_reference, (w, h))
                else:
                    ref = self._bg_reference

                # Compute per-pixel difference from reference
                diff = np.abs(frame_f - ref)
                diff_mag = diff.mean(axis=2)  # [H, W] mean across channels

                # Normalize diff to [0, 1]
                diff_norm = np.clip(diff_mag / self._diff_threshold, 0.0, 1.0)

                # Where diff is low → almost certainly background
                # Suppress the AI mask in those regions
                bg_confidence = 1.0 - diff_norm  # high where pixel matches reference

                # Only suppress where AI is uncertain (not where AI is very confident)
                suppress = bg_confidence * (1.0 - ai_mask) * self._blend_strength
                refined = ai_mask - suppress

                # Also boost where diff is high AND AI has some signal
                boost = diff_norm * ai_mask * (self._blend_strength * 0.5)
                refined = refined + boost

                return np.clip(refined, 0.0, 1.0).astype(np.float32)

            except Exception as e:
                print(f"[BGCalibrator] Apply error: {e}")
                return ai_mask

    # ------------------------------------------------------------------
    # Status / control
    # ------------------------------------------------------------------

    def reset(self):
        """Clear the calibration reference."""
        with self._lock:
            self._bg_reference = None
            self._is_calibrated = False
            self._is_capturing = False
            self._capture_frames = []
            self._capture_progress = 0.0
            print("[BGCalibrator] Reset.")

    def is_calibrated(self) -> bool:
        return self._is_calibrated

    def is_capturing(self) -> bool:
        return self._is_capturing

    def get_progress(self) -> float:
        """Return capture progress 0.0–1.0."""
        return self._capture_progress

    def set_diff_threshold(self, threshold: float):
        """Set pixel difference threshold (default 25). Lower = more sensitive."""
        with self._lock:
            self._diff_threshold = max(5.0, min(80.0, threshold))

    def set_blend_strength(self, strength: float):
        """Set how strongly calibration overrides the AI mask (0–1, default 0.35)."""
        with self._lock:
            self._blend_strength = max(0.0, min(1.0, strength))

"""
GrobeCam — Temporal Smoother with Optical Flow
Uses dense optical flow to warp the previous mask to align with the current frame
before temporal blending. Eliminates ghosting and trails when the person moves fast.

Without optical flow:  new_mask = alpha * ai_mask + (1-alpha) * prev_mask
  → prev_mask is from where the person WAS, causing ghost trails on movement

With optical flow:     new_mask = alpha * ai_mask + (1-alpha) * warped_prev_mask
  → warped_prev_mask is aligned to where the person IS NOW → no ghost trails
"""

import cv2
import numpy as np
import threading


class TemporalSmoother:
    """
    Optical flow-based temporal mask smoother.

    Uses Farneback dense optical flow to compute pixel motion between consecutive
    frames, then warps the previous mask to align with the current position before
    temporal blending. This provides smooth, ghost-free transitions.
    """

    def __init__(self, alpha: float = 0.65, use_optical_flow: bool = True):
        """
        Args:
            alpha:            Blend weight for new mask (0 = full smoothing, 1 = no smoothing).
            use_optical_flow: If True, warp previous mask with optical flow before blending.
                              If False, falls back to simple temporal blending (cheaper).
        """
        self._lock = threading.Lock()
        self._alpha = alpha
        self._use_optical_flow = use_optical_flow
        self._prev_mask: np.ndarray | None = None
        self._prev_gray: np.ndarray | None = None
        self._enabled = True

        # Farneback parameters — tuned for real-time performance
        self._fb_params = dict(
            pyr_scale=0.5,
            levels=2,
            winsize=12,
            iterations=2,
            poly_n=5,
            poly_sigma=1.1,
            flags=0,
        )

    def smooth(self, frame_bgr: np.ndarray,
               new_mask: np.ndarray) -> np.ndarray:
        """
        Apply temporal smoothing to a new mask.

        Args:
            frame_bgr: Current BGR camera frame (used for optical flow).
            new_mask:  Float32 mask [0, 1] from the AI model this frame.

        Returns:
            Temporally smoothed float32 mask [0, 1].
        """
        with self._lock:
            if not self._enabled:
                return new_mask

            curr_gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)

            if self._prev_mask is None or self._prev_gray is None:
                # First frame — no previous data
                self._prev_mask = new_mask.copy()
                self._prev_gray = curr_gray
                return new_mask

            if self._use_optical_flow:
                smoothed = self._flow_blend(curr_gray, new_mask)
            else:
                smoothed = self._simple_blend(new_mask)

            self._prev_mask = smoothed.copy()
            self._prev_gray = curr_gray

            return smoothed

    def _flow_blend(self, curr_gray: np.ndarray,
                    new_mask: np.ndarray) -> np.ndarray:
        """Warp previous mask using optical flow, then blend."""
        try:
            # Compute dense optical flow between previous and current frame
            flow = cv2.calcOpticalFlowFarneback(
                self._prev_gray, curr_gray, None, **self._fb_params
            )

            # Build remap coordinates using the flow field
            h, w = curr_gray.shape
            grid_x, grid_y = np.meshgrid(np.arange(w), np.arange(h))

            # Map coordinates: where did each pixel come from?
            map_x = (grid_x - flow[:, :, 0]).astype(np.float32)
            map_y = (grid_y - flow[:, :, 1]).astype(np.float32)

            # Warp previous mask to current frame position
            warped_prev = cv2.remap(
                self._prev_mask, map_x, map_y,
                interpolation=cv2.INTER_LINEAR,
                borderMode=cv2.BORDER_REPLICATE,
            )

            # Blend: new AI mask weighted against motion-aligned previous mask
            blended = (self._alpha * new_mask
                       + (1.0 - self._alpha) * warped_prev)
            return np.clip(blended, 0.0, 1.0).astype(np.float32)

        except Exception as e:
            # Optical flow failed — fall back to simple blend
            return self._simple_blend(new_mask)

    def _simple_blend(self, new_mask: np.ndarray) -> np.ndarray:
        """Simple exponential moving average blend (no optical flow)."""
        blended = (self._alpha * new_mask
                   + (1.0 - self._alpha) * self._prev_mask)
        return np.clip(blended, 0.0, 1.0).astype(np.float32)

    def reset(self):
        """Reset temporal state (call when camera switches or settings change)."""
        with self._lock:
            self._prev_mask = None
            self._prev_gray = None

    def set_alpha(self, alpha: float):
        """Set blend weight (0.0 = maximum smoothing, 1.0 = no smoothing)."""
        with self._lock:
            self._alpha = max(0.1, min(1.0, alpha))

    def set_optical_flow(self, enabled: bool):
        """Enable or disable optical flow warping."""
        with self._lock:
            self._use_optical_flow = enabled
            if not enabled:
                self._prev_gray = None  # Don't keep gray frames if not needed

    def set_enabled(self, enabled: bool):
        self._enabled = enabled
        if not enabled:
            self.reset()

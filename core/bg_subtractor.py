"""
GrobeCam — Background Subtractor
Uses OpenCV's MOG2 Gaussian Mixture Model to learn what the background looks like
and produce a coarse foreground "hint" that boosts AI segmentation accuracy.

This is especially useful for:
  - Dark clothing against dark backgrounds (AI loses confidence on body)
  - Any scene where the person's color matches the background
"""

import cv2
import numpy as np
import threading


class BackgroundSubtractor:
    """
    MOG2-based background subtractor that produces a foreground hint mask.

    Strategy:
      - Blend the AI segmentation mask with the MOG2 foreground hint
      - Pixels the AI is uncertain about are resolved by MOG2
      - Pixels MOG2 is uncertain about are resolved by the AI
      - Result: fewer missed body parts, fewer false positives

    Usage:
        sub = BackgroundSubtractor()
        sub.start_learning()  # let it learn background for 1-2 seconds
        hint = sub.get_hint(frame)
        combined_mask = segmenter_mask * 0.75 + hint * 0.25
    """

    def __init__(self,
                 history: int = 120,
                 var_threshold: float = 40.0,
                 detect_shadows: bool = False):
        """
        Args:
            history:        Number of frames used to build background model.
                            120 frames ≈ 4 seconds at 30fps.
            var_threshold:  Pixel distance threshold. Lower = more sensitive.
            detect_shadows: If True, MOG2 marks shadows separately (slower).
        """
        self._lock = threading.Lock()
        self._history = history
        self._var_threshold = var_threshold
        self._detect_shadows = detect_shadows
        self._mog2 = None
        self._learning = False
        self._learned = False
        self._frame_count = 0
        self._enabled = True
        self._blend_weight = 0.25  # How much MOG2 contributes vs AI mask

        self._init_mog2()

    def _init_mog2(self):
        """Initialize the MOG2 background subtractor."""
        self._mog2 = cv2.createBackgroundSubtractorMOG2(
            history=self._history,
            varThreshold=self._var_threshold,
            detectShadows=self._detect_shadows,
        )

    def start_learning(self, learning_rate: float = 0.01):
        """
        Start learning the background. Call this when the session begins.
        The model learns passively on every frame — no user action needed.
        """
        with self._lock:
            self._learning = True
            self._learned = False
            self._frame_count = 0
            self._learning_rate = learning_rate
            print("[BGSubtractor] Started background learning.")

    def reset(self):
        """Reset the background model (e.g. after user moves camera)."""
        with self._lock:
            self._init_mog2()
            self._learned = False
            self._frame_count = 0
            print("[BGSubtractor] Background model reset.")

    def update(self, frame: np.ndarray) -> np.ndarray:
        """
        Feed a new frame to the MOG2 model and get a foreground mask.
        Should be called every frame, even when the hint is not used.

        Args:
            frame: BGR uint8 camera frame.

        Returns:
            Binary foreground hint mask (float32, 0–1), same H×W as frame.
            Returns zeros if model hasn't learned enough yet.
        """
        with self._lock:
            if self._mog2 is None or not self._enabled:
                return np.zeros(frame.shape[:2], dtype=np.float32)

            try:
                # Use a lower learning rate once the background is known
                lr = 0.005 if self._learned else 0.02
                fg_mask = self._mog2.apply(frame, learningRate=lr)

                self._frame_count += 1
                if not self._learned and self._frame_count >= 60:
                    self._learned = True
                    print("[BGSubtractor] Background model learned.")

                if not self._learned:
                    # Still learning — don't use the hint yet
                    return np.zeros(frame.shape[:2], dtype=np.float32)

                # Clean up the MOG2 mask
                # Remove shadows (value 127 in detect_shadows mode)
                fg_mask = np.where(fg_mask == 255, 255, 0).astype(np.uint8)

                # Morphological cleanup to remove noise spots
                kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
                fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_CLOSE, kernel, iterations=2)
                fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_OPEN, kernel, iterations=1)

                # Smooth edges
                fg_mask = cv2.GaussianBlur(fg_mask, (15, 15), 0)

                return fg_mask.astype(np.float32) / 255.0

            except Exception as e:
                print(f"[BGSubtractor] Error: {e}")
                return np.zeros(frame.shape[:2], dtype=np.float32)

    def combine_with_ai(self, ai_mask: np.ndarray,
                        bg_hint: np.ndarray) -> np.ndarray:
        """
        Intelligently combine the AI mask with the MOG2 foreground hint.

        Strategy:
          - Where AI is confident (>0.85): trust the AI
          - Where AI is uncertain (0.15–0.85): let MOG2 break the tie
          - Where AI says definitely background (<0.15): trust AI (avoids false FG)

        Args:
            ai_mask: Float32 mask from the AI model [0, 1].
            bg_hint: Float32 hint from MOG2 [0, 1].

        Returns:
            Combined float32 mask [0, 1].
        """
        if not self._enabled or not self._learned:
            return ai_mask

        # Identify uncertain region (AI has low confidence)
        uncertain = (ai_mask > 0.15) & (ai_mask < 0.85)
        uncertain_f = uncertain.astype(np.float32)

        # In uncertain regions: boost based on MOG2 hint
        boost = bg_hint * uncertain_f * 0.4

        combined = ai_mask + boost
        return np.clip(combined, 0.0, 1.0).astype(np.float32)

    def set_enabled(self, enabled: bool):
        self._enabled = enabled

    def is_learned(self) -> bool:
        return self._learned

    def get_frame_count(self) -> int:
        return self._frame_count

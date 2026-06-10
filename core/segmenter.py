"""
GrobeCam — Unified AI Segmentation Engine
Manages multiple segmentation backends and post-processing layers.

Model priority (best available wins):
  1. RVM (Robust Video Matting) — best quality, video-native
  2. MediaPipe Tasks (selfie_multiclass) — good, fast
  3. HSV skin detection — offline fallback

Post-processing pipeline (applied to every mask regardless of model):
  1. Background subtractor hint (MOG2 blend)
  2. Background calibration reference (if calibrated)
  3. Guided filter edge refinement (replaces Gaussian blur)
  4. Temporal smoother with optical flow
"""

import cv2
import numpy as np
import threading
import os
import urllib.request


# ── MediaPipe model URLs ───────────────────────────────────────────────────
_MODEL_URL_MULTI = (
    "https://storage.googleapis.com/mediapipe-models/"
    "image_segmenter/selfie_multiclass_256x256/float32/1/"
    "selfie_multiclass_256x256.tflite"
)
_MODEL_FILE_MULTI = "selfie_multiclass_256x256.tflite"


from utils.paths import get_models_dir


def _download(url: str, dest: str) -> bool:
    try:
        print(f"[Segmenter] Downloading {os.path.basename(dest)}...")
        urllib.request.urlretrieve(url, dest)
        return True
    except Exception as e:
        print(f"[Segmenter] Download failed: {e}")
        if os.path.exists(dest):
            os.remove(dest)
        return False


class Segmenter:
    """
    Unified segmentation engine with automatic model selection and full
    post-processing pipeline (BG subtraction, calibration, guided filter,
    temporal smoothing with optical flow).
    """

    QUALITY_PRESETS = {
        "performance": {
            "infer_w": 320, "infer_h": 256,
            "skip_frames": 2, "temporal_alpha": 0.55,
            "blur_kernel": 13, "morph_size": 7,
        },
        "balanced": {
            "infer_w": 512, "infer_h": 384,
            "skip_frames": 1, "temporal_alpha": 0.65,
            "blur_kernel": 19, "morph_size": 9,
        },
        "quality": {
            "infer_w": 640, "infer_h": 480,
            "skip_frames": 0, "temporal_alpha": 0.75,
            "blur_kernel": 23, "morph_size": 11,
        },
        "ultra": {
            "infer_w": 1280, "infer_h": 720,
            "skip_frames": 0, "temporal_alpha": 0.85,
            "blur_kernel": 25, "morph_size": 13,
        },
    }

    def __init__(self, quality: str = "ultra"):
        self._lock = threading.Lock()
        self._quality = quality
        self._preset = dict(self.QUALITY_PRESETS[quality])

        # Thresholds
        self._threshold_low = 0.08
        self._threshold_high = 0.85
        self._sensitivity = 0.65
        self._feather_kernel = self._preset["blur_kernel"]
        self._temporal_alpha = self._preset["temporal_alpha"]

        # Internal state
        self._prev_mask: np.ndarray | None = None
        self._frame_count = 0
        self._last_mask: np.ndarray | None = None
        self._fallback_mode = False
        self._morph_kernel_small = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))

        # Active model backend
        self._model_type = "none"   # "rvm" | "mediapipe" | "hsv"
        self._mp_segmenter = None
        self._mp_use_multiclass = False
        self._rvm = None            # RVMSegmenter instance (lazy loaded)

        # Auto-quality
        self._auto_quality = False

        # Post-processing helpers (set from pipeline)
        self.bg_subtractor = None    # BackgroundSubtractor instance
        self.bg_calibrator = None    # BackgroundCalibrator instance
        self.guided_filter = None    # GuidedFilterRefiner instance
        self.temporal_smoother = None  # TemporalSmoother instance
        self._use_guided_filter = True
        self._use_temporal_smoother = True

        # Initialize best available model
        self._init_best_model()

    # ------------------------------------------------------------------
    # Model initialization
    # ------------------------------------------------------------------

    def _init_best_model(self):
        """Try models in order of quality. Use the best one available."""
        # Try RVM first (best quality)
        if self._try_init_rvm():
            return
        # Fall back to MediaPipe
        if self._try_init_mediapipe():
            return
        # Last resort: HSV
        print("[Segmenter] Using HSV skin-color fallback.")
        self._model_type = "hsv"
        self._fallback_mode = True

    def _try_init_rvm(self) -> bool:
        """Attempt to initialize RVM segmenter."""
        try:
            from core.rvm_segmenter import RVMSegmenter
            rvm = RVMSegmenter(quality=self._quality)
            if rvm.is_available():
                self._rvm = rvm
                self._model_type = "rvm"
                print("[Segmenter] Active model: RVM (Robust Video Matting)")
                return True
        except Exception as e:
            print(f"[Segmenter] RVM unavailable: {e}")
        return False

    def _try_init_mediapipe(self) -> bool:
        """Attempt to initialize MediaPipe ImageSegmenter."""
        model_path = os.path.join(get_models_dir(), _MODEL_FILE_MULTI)
        if not os.path.isfile(model_path):
            if not _download(_MODEL_URL_MULTI, model_path):
                return False
        try:
            from mediapipe.tasks import python as mp_python
            from mediapipe.tasks.python.vision import (
                ImageSegmenter, ImageSegmenterOptions, RunningMode
            )
            opts = ImageSegmenterOptions(
                base_options=mp_python.BaseOptions(model_asset_path=model_path),
                running_mode=RunningMode.IMAGE,
                output_category_mask=True,
                output_confidence_masks=True,
            )
            self._mp_segmenter = ImageSegmenter.create_from_options(opts)
            self._mp_use_multiclass = True
            self._model_type = "mediapipe"

            # Pre-warm
            blank = np.zeros((256, 256, 3), dtype=np.uint8)
            self._run_mediapipe(blank)
            print("[Segmenter] Active model: MediaPipe multiclass")
            return True
        except Exception as e:
            print(f"[Segmenter] MediaPipe unavailable: {e}")
            return False

    # ------------------------------------------------------------------
    # Per-model inference
    # ------------------------------------------------------------------

    def _run_mediapipe(self, small_bgr: np.ndarray) -> np.ndarray | None:
        """Run MediaPipe inference. Returns float32 mask or None."""
        try:
            import mediapipe as mp
            rgb = cv2.cvtColor(small_bgr, cv2.COLOR_BGR2RGB)
            mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            result = self._mp_segmenter.segment(mp_img)
            if result.confidence_masks and len(result.confidence_masks) >= 1:
                # Channel 0 = background → invert for full-person mask
                bg = np.array(result.confidence_masks[0].numpy_view()).squeeze()
                return np.clip(1.0 - bg.astype(np.float32), 0.0, 1.0)
        except Exception as e:
            print(f"[Segmenter] MediaPipe error: {e}")
        return None

    def _run_hsv_fallback(self, small_bgr: np.ndarray) -> np.ndarray:
        """HSV skin-color segmentation. Last resort."""
        hsv = cv2.cvtColor(small_bgr, cv2.COLOR_BGR2HSV)
        m1 = cv2.inRange(hsv, np.array([0, 20, 70]), np.array([20, 255, 255]))
        m2 = cv2.inRange(hsv, np.array([170, 20, 70]), np.array([180, 255, 255]))
        mask = cv2.bitwise_or(m1, m2)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
        mask = cv2.GaussianBlur(mask, (21, 21), 0)
        return mask.astype(np.float32) / 255.0

    # ------------------------------------------------------------------
    # Main public API
    # ------------------------------------------------------------------

    def get_mask(self, frame: np.ndarray) -> np.ndarray:
        """
        Process a frame through the full pipeline and return a refined mask.

        Two separate paths:
          • RVM  → lightweight (threshold + guided filter only).
                   Morphological ops would destroy RVM's soft alpha matte.
          • MediaPipe/HSV → full pipeline (morph, BG hint, calibration, filter).
        """
        with self._lock:
            h, w = frame.shape[:2]
            preset = self._preset
            skip = preset["skip_frames"]

            # Frame skip — reuse last mask on skipped frames
            self._frame_count += 1
            if skip > 0 and (self._frame_count % (skip + 1)) != 0:
                if self._last_mask is not None:
                    return self._last_mask

            # ── STEP 1: Resize to inference resolution ──────────────────
            iw, ih = preset["infer_w"], preset["infer_h"]
            small = cv2.resize(frame, (iw, ih), interpolation=cv2.INTER_AREA)

            # ── STEP 2: AI inference ────────────────────────────────────
            if self._model_type == "rvm" and self._rvm is not None:
                # RVM runs at full inference resolution, returns mask at frame size
                raw_mask = self._rvm.get_mask(frame)
                if raw_mask is None:
                    raw_mask = self._last_mask if self._last_mask is not None else \
                               np.zeros((h, w), dtype=np.float32)
                # RVM already handles temporal smoothing internally (recurrent)
                # Skip our temporal smoother for RVM to avoid double-smoothing
                skip_temporal = True
            elif self._model_type == "mediapipe":
                raw = self._run_mediapipe(small)
                raw_mask = raw if raw is not None else \
                           (self._last_mask if self._last_mask is not None else
                            np.zeros((ih, iw), dtype=np.float32))
                skip_temporal = False
            else:
                raw_mask = self._run_hsv_fallback(small)
                skip_temporal = False

            # Ensure 2D float32 at frame resolution
            if raw_mask.ndim > 2:
                raw_mask = raw_mask[:, :, 0]
            raw_mask = raw_mask.astype(np.float32)
            if raw_mask.shape != (h, w):
                raw_mask = cv2.resize(raw_mask, (w, h), interpolation=cv2.INTER_LINEAR)

            # ════════════════════════════════════════════════════════════
            # RVM PATH — Lightweight pipeline.
            # RVM already outputs a soft, clean alpha matte.
            # Heavy morphological ops would destroy hair/edge detail.
            # ════════════════════════════════════════════════════════════
            if self._model_type == "rvm":
                # Gentle threshold — only cut true sensor noise at extremes
                low  = max(0.0, 0.04 + (0.5 - self._sensitivity) * 0.08)
                high = min(1.0, 0.96 - (0.5 - self._sensitivity) * 0.08)
                raw_mask = np.where(raw_mask < low,  0.0, raw_mask)
                raw_mask = np.where(raw_mask > high, 1.0, raw_mask)
                raw_mask = raw_mask.astype(np.float32)

                # Keep BG subtractor learning passively (don't blend into RVM mask)
                if self.bg_subtractor is not None:
                    self.bg_subtractor.update(frame)

                # Feed calibrator during capture countdown
                if self.bg_calibrator is not None and self.bg_calibrator.is_capturing():
                    self.bg_calibrator.feed_frame(frame)

                # RVM natively outputs a high-fidelity alpha matte. 
                # Applying a guided filter or blur here destroys the fine hair detail.
                # So we bypass post-processing and return the raw mask.

                final_mask = np.clip(raw_mask, 0.0, 1.0).astype(np.float32)
                self._last_mask = final_mask
                return final_mask

            # ════════════════════════════════════════════════════════════
            # MEDIAPIPE / HSV PATH — Full morphological pipeline.
            # These produce noisy binary-ish masks that need heavy cleanup.
            # ════════════════════════════════════════════════════════════

            # ── STEP 3: Threshold cleanup ───────────────────────────────
            low = max(0.0, self._threshold_low + (0.5 - self._sensitivity) * 0.25)
            high = min(1.0, self._threshold_high - (0.5 - self._sensitivity) * 0.25)
            raw_mask = np.where(raw_mask < low, 0.0, raw_mask)
            raw_mask = np.where(raw_mask > high, 1.0, raw_mask)
            raw_mask = raw_mask.astype(np.float32)

            # ── STEP 4: Morphological cleanup ───────────────────────────
            morph_size = preset.get("morph_size", 9)
            mk = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (morph_size, morph_size))
            mask_u8 = (raw_mask * 255).astype(np.uint8)
            mask_u8 = cv2.morphologyEx(mask_u8, cv2.MORPH_DILATE, mk, iterations=1)
            mask_u8 = cv2.morphologyEx(mask_u8, cv2.MORPH_CLOSE,  mk, iterations=3)
            mask_u8 = cv2.morphologyEx(mask_u8, cv2.MORPH_ERODE,
                                        self._morph_kernel_small, iterations=1)
            raw_mask = mask_u8.astype(np.float32) / 255.0

            # ── STEP 5: Background subtractor hint (MOG2) ───────────────
            if self.bg_subtractor is not None:
                hint = self.bg_subtractor.update(frame)
                raw_mask = self.bg_subtractor.combine_with_ai(raw_mask, hint)

            # ── STEP 6: Background calibration prior ────────────────────
            if self.bg_calibrator is not None:
                if self.bg_calibrator.is_capturing():
                    self.bg_calibrator.feed_frame(frame)
                raw_mask = self.bg_calibrator.apply(frame, raw_mask)

            # ── STEP 7: Guided filter edge refinement ───────────────────
            if self._use_guided_filter and self.guided_filter is not None:
                raw_mask = self.guided_filter.refine(frame, raw_mask)
            else:
                # Fallback: Gaussian blur
                ksize = self._feather_kernel
                if ksize > 0:
                    if ksize % 2 == 0:
                        ksize += 1
                    mask_u8 = (raw_mask * 255).astype(np.uint8)
                    mask_u8 = cv2.GaussianBlur(mask_u8, (ksize, ksize), 0)
                    raw_mask = mask_u8.astype(np.float32) / 255.0

            # ── STEP 8: Temporal smoothing with optical flow ─────────────
            if (self._use_temporal_smoother and
                    self.temporal_smoother is not None and
                    not skip_temporal):
                raw_mask = self.temporal_smoother.smooth(frame, raw_mask)

            final_mask = np.clip(raw_mask, 0.0, 1.0).astype(np.float32)
            self._last_mask = final_mask
            return final_mask

    # ------------------------------------------------------------------
    # Configuration
    # ------------------------------------------------------------------

    def set_quality(self, quality: str):
        """Switch quality preset. Resets temporal state."""
        with self._lock:
            if quality not in self.QUALITY_PRESETS:
                return
            self._quality = quality
            self._preset = dict(self.QUALITY_PRESETS[quality])
            self._feather_kernel = self._preset["blur_kernel"]
            self._temporal_alpha = self._preset["temporal_alpha"]
            self._prev_mask = None
            if self._rvm:
                self._rvm.set_quality(quality)
            if self.temporal_smoother:
                self.temporal_smoother.reset()

    def switch_model(self, model: str):
        """
        Manually switch model backend.
        model: 'rvm' | 'mediapipe' | 'hsv'
        """
        with self._lock:
            if model == "rvm":
                if self._rvm is None:
                    try:
                        from core.rvm_segmenter import RVMSegmenter
                        self._rvm = RVMSegmenter(quality=self._quality)
                    except Exception as e:
                        print(f"[Segmenter] Cannot switch to RVM: {e}")
                        return
                if self._rvm.is_available():
                    self._model_type = "rvm"
                    if self.temporal_smoother:
                        self.temporal_smoother.reset()
            elif model == "mediapipe":
                if self._mp_segmenter is not None:
                    self._model_type = "mediapipe"
                else:
                    # Try to init it
                    success = self._try_init_mediapipe()
                    if not success:
                        print("[Segmenter] MediaPipe not available.")
            elif model == "hsv":
                self._model_type = "hsv"
                self._fallback_mode = True
            print(f"[Segmenter] Model switched to: {self._model_type}")

    def get_model_type(self) -> str:
        return self._model_type

    def set_feather_kernel(self, kernel_size: int):
        with self._lock:
            self._feather_kernel = kernel_size

    def set_temporal_alpha(self, alpha: float):
        with self._lock:
            self._temporal_alpha = max(0.1, min(1.0, alpha))
            if self.temporal_smoother:
                self.temporal_smoother.set_alpha(alpha)

    def set_sensitivity(self, value: float):
        with self._lock:
            self._sensitivity = max(0.0, min(1.0, value))

    def set_guided_filter(self, enabled: bool):
        with self._lock:
            self._use_guided_filter = enabled

    def set_temporal_smoother_enabled(self, enabled: bool):
        with self._lock:
            self._use_temporal_smoother = enabled

    def set_auto_quality(self, enabled: bool):
        with self._lock:
            self._auto_quality = enabled

    def auto_adjust_quality(self, cpu_percent: float):
        if not self._auto_quality:
            return
        with self._lock:
            if cpu_percent > 80 and self._quality != "performance":
                self._quality = "performance"
                self._preset = dict(self.QUALITY_PRESETS["performance"])
                if self._rvm:
                    self._rvm.set_quality("performance")
                print("[Segmenter] Auto-switched to Performance mode.")
            elif cpu_percent < 50 and self._quality == "performance":
                self._quality = "balanced"
                self._preset = dict(self.QUALITY_PRESETS["balanced"])
                if self._rvm:
                    self._rvm.set_quality("balanced")
                print("[Segmenter] Auto-switched to Balanced mode.")

    def is_fallback(self) -> bool:
        return self._model_type == "hsv"

    def get_inference_time_ms(self) -> float:
        return getattr(self, "_last_infer_ms", 0.0)

    def release(self):
        with self._lock:
            if self._mp_segmenter:
                try:
                    self._mp_segmenter.close()
                except Exception:
                    pass
                self._mp_segmenter = None
            if self._rvm:
                self._rvm.release()
                self._rvm = None
            print("[Segmenter] Released.")

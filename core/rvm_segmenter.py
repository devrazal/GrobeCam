"""
GrobeCam — RVM (Robust Video Matting) ONNX Segmenter
State-of-the-art video matting with built-in temporal consistency.
Uses the ResNet50 backbone ONNX model — highly accurate, runs on CPU/GPU.

Paper: "Robust Video Matting via Recurrent Refinement"
       Li et al., CVPR 2022  |  MIT License
Model: ~100MB download, cached in ./models/
"""

import cv2
import numpy as np
import os
import urllib.request
import threading

# Official RVM ResNet50 ONNX model (MIT License)
_RVM_URL = (
    "https://github.com/PeterL1n/RobustVideoMatting/releases/download/"
    "v1.0.0/rvm_resnet50_fp32.onnx"
)
_RVM_FILENAME = "rvm_resnet50_fp32.onnx"


from utils.paths import get_models_dir


class RVMSegmenter:
    """
    Robust Video Matting segmenter using ONNX Runtime inference.

    Key advantages over MediaPipe:
      - Recurrent architecture: built-in temporal consistency, no flickering
      - Specifically trained for video (not photos)
      - Handles hair, fingers, semi-transparent objects
      - Produces a true alpha matte (soft edges)

    The recurrent hidden states (r1–r4) are passed between frames,
    giving the model "memory" of what the background looks like.
    """

    # Inference resolutions by quality level
    # downsample_ratio: RVM's internal high-res / low-res ratio.
    # MUST be higher for small inputs so internal processing isn't too tiny.
    # Rule: internal_h = infer_h * ratio. Keep internal_h >= 120px.
    RESOLUTIONS = {
        "performance": (480, 270, 0.5),    # internal=240x135  ~20fps on i3
        "balanced":    (640, 360, 0.4),    # internal=256x144  ~15fps on i3
        "quality":     (960, 540, 0.33),   # internal=316x178
        "ultra":       (1280, 720, 0.5),   # internal=640x360, best for high-end PCs
    }

    def __init__(self, quality: str = "balanced"):
        self._lock = threading.Lock()
        self._quality = quality
        self._session = None
        self._available = False

        # Recurrent hidden states (the "memory" of RVM)
        self._r1 = None
        self._r2 = None
        self._r3 = None
        self._r4 = None

        res = self.RESOLUTIONS[quality]
        self._infer_w, self._infer_h, self._downsample_ratio = res[0], res[1], res[2]

        self._init_session()

    def _init_session(self) -> bool:
        """Download and initialize the ONNX session."""
        model_path = os.path.join(get_models_dir(), _RVM_FILENAME)

        if not os.path.isfile(model_path):
            print(f"[RVM] Downloading model (~100MB)...")
            try:
                urllib.request.urlretrieve(_RVM_URL, model_path)
                print(f"[RVM] Model downloaded: {_RVM_FILENAME}")
            except Exception as e:
                print(f"[RVM] Download failed: {e}")
                return False

        try:
            import onnxruntime as ort

            # Use CPU provider — ONNX Runtime is highly optimised for CPU
            providers = ["CPUExecutionProvider"]

            # Try CUDA for NVIDIA GPUs, then DirectML for other GPUs
            available = ort.get_available_providers()
            if "CUDAExecutionProvider" in available:
                providers = ["CUDAExecutionProvider", "CPUExecutionProvider"]
                print("[RVM] Using CUDA (NVIDIA GPU acceleration).")
            elif "DmlExecutionProvider" in available:
                providers = ["DmlExecutionProvider", "CPUExecutionProvider"]
                print("[RVM] Using DirectML (GPU acceleration).")

            sess_opts = ort.SessionOptions()
            sess_opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
            sess_opts.intra_op_num_threads = 4
            sess_opts.inter_op_num_threads = 2

            self._session = ort.InferenceSession(
                model_path,
                sess_options=sess_opts,
                providers=providers,
            )

            # Inspect input/output names
            self._input_names  = [i.name for i in self._session.get_inputs()]
            self._output_names = [o.name for o in self._session.get_outputs()]
            print(f"[RVM] Inputs:  {self._input_names}")
            print(f"[RVM] Outputs: {self._output_names}")

            # DO NOT pre-warm with blank frames — it corrupts recurrent state.
            # The model will self-initialise on the first real camera frame.
            self.reset_states()

            self._available = True
            print(f"[RVM] Ready — {self._quality} mode "
                  f"{self._infer_w}x{self._infer_h} "
                  f"(ds_ratio={self._downsample_ratio})")
            return True

        except Exception as e:
            print(f"[RVM] ONNX init failed: {e}")
            self._session = None
            return False

    def reset_states(self):
        """Reset recurrent hidden states (call when camera switches or resets)."""
        self._r1 = np.zeros((1, 1,  1,  1), dtype=np.float32)
        self._r2 = np.zeros((1, 1,  1,  1), dtype=np.float32)
        self._r3 = np.zeros((1, 1,  1,  1), dtype=np.float32)
        self._r4 = np.zeros((1, 1,  1,  1), dtype=np.float32)

    def _run_onnx(self, src: np.ndarray):
        """Run one ONNX inference step, updating hidden states in-place."""
        feeds = {
            "src":          src,
            "r1i":          self._r1,
            "r2i":          self._r2,
            "r3i":          self._r3,
            "r4i":          self._r4,
            "downsample_ratio": np.array([self._downsample_ratio], dtype=np.float32),
        }
        # Only pass inputs the model actually has
        feeds = {k: v for k, v in feeds.items() if k in self._input_names}

        outputs = self._session.run(self._output_names, feeds)
        out_dict = dict(zip(self._output_names, outputs))

        # Update recurrent states for next frame
        self._r1 = out_dict.get("r1o", self._r1)
        self._r2 = out_dict.get("r2o", self._r2)
        self._r3 = out_dict.get("r3o", self._r3)
        self._r4 = out_dict.get("r4o", self._r4)

        return out_dict

    def get_mask(self, frame_bgr: np.ndarray) -> np.ndarray | None:
        """
        Run RVM inference on a BGR frame.

        Args:
            frame_bgr: Camera frame (BGR uint8).

        Returns:
            Float32 alpha mask [0, 1] at original frame resolution, or None on error.
        """
        if not self._available or self._session is None:
            return None

        with self._lock:
            try:
                h, w = frame_bgr.shape[:2]

                # Resize to inference resolution
                small = cv2.resize(frame_bgr, (self._infer_w, self._infer_h),
                                   interpolation=cv2.INTER_AREA)

                # Convert BGR → RGB, normalize to [0, 1], add batch dim → [1, 3, H, W]
                rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
                src = rgb.transpose(2, 0, 1)[np.newaxis]  # [1, 3, H, W]

                # Run ONNX
                out = self._run_onnx(src)

                # Extract alpha (pha) mask — shape [1, 1, H, W]
                pha = out.get("pha")
                if pha is None:
                    return None

                # Squeeze to [H, W]
                mask = pha[0, 0].astype(np.float32)

                # Upscale back to original frame size
                mask = cv2.resize(mask, (w, h), interpolation=cv2.INTER_LINEAR)
                return np.clip(mask, 0.0, 1.0)

            except Exception as e:
                print(f"[RVM] Inference error: {e}")
                return None

    def set_quality(self, quality: str):
        """Change inference resolution."""
        with self._lock:
            if quality in self.RESOLUTIONS:
                self._quality = quality
                res = self.RESOLUTIONS[quality]
                self._infer_w, self._infer_h, self._downsample_ratio = res[0], res[1], res[2]
                self.reset_states()
                print(f"[RVM] Quality changed to {quality}: "
                      f"{self._infer_w}x{self._infer_h} ds={self._downsample_ratio}")

    def is_available(self) -> bool:
        return self._available

    def release(self):
        with self._lock:
            self._session = None
            self._available = False
            print("[RVM] Released.")

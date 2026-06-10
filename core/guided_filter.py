"""
GrobeCam — Guided Filter
Edge-preserving filter that replaces Gaussian blur for mask edge refinement.
Preserves sharp edges (hair strands, finger tips) while smoothing flat regions.

Based on: "Guided Image Filtering" by He et al. (2013)
Pure NumPy implementation — no extra dependencies.
"""

import numpy as np
import cv2


def _box_filter(src: np.ndarray, r: int) -> np.ndarray:
    """Fast box filter using integral images (O(1) per pixel regardless of radius)."""
    return cv2.boxFilter(src, -1, (2 * r + 1, 2 * r + 1), normalize=True)


def guided_filter_gray(guide: np.ndarray, src: np.ndarray,
                        r: int = 8, eps: float = 0.01) -> np.ndarray:
    """
    Guided filter with a single-channel guide image.

    Args:
        guide: Grayscale guide image, float32 in [0, 1].
        src:   Input to filter (rough mask), float32 in [0, 1], same H×W as guide.
        r:     Filter radius (larger = more smoothing in flat regions).
        eps:   Regularization (larger = more smoothing, preserves fewer edges).

    Returns:
        Filtered mask, float32 in [0, 1].
    """
    guide = guide.astype(np.float32)
    src = src.astype(np.float32)

    mean_I  = _box_filter(guide, r)
    mean_p  = _box_filter(src, r)
    mean_Ip = _box_filter(guide * src, r)
    mean_II = _box_filter(guide * guide, r)

    cov_Ip = mean_Ip - mean_I * mean_p
    var_I  = mean_II - mean_I * mean_I

    a = cov_Ip / (var_I + eps)
    b = mean_p - a * mean_I

    mean_a = _box_filter(a, r)
    mean_b = _box_filter(b, r)

    return np.clip(mean_a * guide + mean_b, 0.0, 1.0)


def guided_filter_color(guide_bgr: np.ndarray, src: np.ndarray,
                         r: int = 8, eps: float = 0.01) -> np.ndarray:
    """
    Guided filter with a full-color guide image (3-channel).
    Produces sharper, more accurate edges than the grayscale version.

    Args:
        guide_bgr: BGR frame from the camera, uint8 or float32.
        src:       Rough float32 mask [0, 1], H×W.
        r:         Filter radius.
        eps:       Regularization.

    Returns:
        Refined float32 mask [0, 1].
    """
    if guide_bgr.dtype == np.uint8:
        guide = guide_bgr.astype(np.float32) / 255.0
    else:
        guide = guide_bgr.astype(np.float32)

    src = src.astype(np.float32)
    h, w = guide.shape[:2]

    # Split into channels
    Ir = guide[:, :, 2]  # BGR → R
    Ig = guide[:, :, 1]
    Ib = guide[:, :, 0]

    mean_I_r = _box_filter(Ir, r)
    mean_I_g = _box_filter(Ig, r)
    mean_I_b = _box_filter(Ib, r)
    mean_p   = _box_filter(src, r)

    mean_Ip_r = _box_filter(Ir * src, r)
    mean_Ip_g = _box_filter(Ig * src, r)
    mean_Ip_b = _box_filter(Ib * src, r)

    # Covariance of (I, p)
    cov_Ip_r = mean_Ip_r - mean_I_r * mean_p
    cov_Ip_g = mean_Ip_g - mean_I_g * mean_p
    cov_Ip_b = mean_Ip_b - mean_I_b * mean_p

    # Variance/covariance matrix of I (3×3 symmetric)
    var_I_rr = _box_filter(Ir * Ir, r) - mean_I_r * mean_I_r
    var_I_rg = _box_filter(Ir * Ig, r) - mean_I_r * mean_I_g
    var_I_rb = _box_filter(Ir * Ib, r) - mean_I_r * mean_I_b
    var_I_gg = _box_filter(Ig * Ig, r) - mean_I_g * mean_I_g
    var_I_gb = _box_filter(Ig * Ib, r) - mean_I_g * mean_I_b
    var_I_bb = _box_filter(Ib * Ib, r) - mean_I_b * mean_I_b

    eps_id = eps * np.ones_like(var_I_rr)

    # Solve 3×3 linear system per pixel using Cramer's rule
    # Sigma = [[vrr+e, vrg, vrb], [vrg, vgg+e, vgb], [vrb, vgb, vbb+e]]
    a00 = var_I_rr + eps_id
    a01 = var_I_rg
    a02 = var_I_rb
    a11 = var_I_gg + eps_id
    a12 = var_I_gb
    a22 = var_I_bb + eps_id

    det = (a00 * (a11 * a22 - a12 * a12)
           - a01 * (a01 * a22 - a12 * a02)
           + a02 * (a01 * a12 - a11 * a02))
    det = np.where(np.abs(det) < 1e-10, 1e-10, det)

    inv00 = (a11 * a22 - a12 * a12) / det
    inv01 = -(a01 * a22 - a02 * a12) / det
    inv02 = (a01 * a12 - a02 * a11) / det
    inv11 = (a00 * a22 - a02 * a02) / det
    inv12 = -(a00 * a12 - a01 * a02) / det
    inv22 = (a00 * a11 - a01 * a01) / det

    ar = inv00 * cov_Ip_r + inv01 * cov_Ip_g + inv02 * cov_Ip_b
    ag = inv01 * cov_Ip_r + inv11 * cov_Ip_g + inv12 * cov_Ip_b
    ab = inv02 * cov_Ip_r + inv12 * cov_Ip_g + inv22 * cov_Ip_b

    b = mean_p - ar * mean_I_r - ag * mean_I_g - ab * mean_I_b

    mean_ar = _box_filter(ar, r)
    mean_ag = _box_filter(ag, r)
    mean_ab = _box_filter(ab, r)
    mean_b  = _box_filter(b, r)

    q = mean_ar * Ir + mean_ag * Ig + mean_ab * Ib + mean_b
    return np.clip(q, 0.0, 1.0).astype(np.float32)


class GuidedFilterRefiner:
    """
    Wraps guided filter for use in the pipeline.
    Refines a rough segmentation mask using the original camera frame as guide.
    """

    def __init__(self, radius: int = 8, eps: float = 0.008, use_color: bool = True):
        """
        Args:
            radius:    Filter radius. 6–12 is ideal for 720p. Larger = smoother edges.
            eps:       Regularization. 0.005–0.02. Lower = sharper (may be noisy).
            use_color: If True, use 3-channel color guide (better for hair).
                       If False, use grayscale guide (faster, ~3ms vs 8ms).
        """
        self._radius = radius
        self._eps = eps
        self._use_color = use_color
        self._enabled = True

    def refine(self, frame_bgr: np.ndarray, rough_mask: np.ndarray) -> np.ndarray:
        """
        Refine a rough mask using the original frame as a guide.

        Args:
            frame_bgr:  Original BGR camera frame (uint8).
            rough_mask: Float32 mask [0, 1] from the segmentation model.

        Returns:
            Refined float32 mask [0, 1].
        """
        if not self._enabled:
            return rough_mask

        try:
            if self._use_color:
                return guided_filter_color(frame_bgr, rough_mask,
                                           r=self._radius, eps=self._eps)
            else:
                gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
                return guided_filter_gray(gray, rough_mask,
                                          r=self._radius, eps=self._eps)
        except Exception as e:
            print(f"[GuidedFilter] Error: {e} — returning unrefined mask")
            return rough_mask

    def set_enabled(self, enabled: bool):
        self._enabled = enabled

    def set_radius(self, radius: int):
        self._radius = max(2, min(20, radius))

    def set_eps(self, eps: float):
        self._eps = max(0.001, min(0.1, eps))

"""
Noise-robust sharpness and noise estimation (spec-098).

Sensor noise is high-frequency energy, so raw Laplacian variance INFLATES on grainy
images (39x on SIDD) and inverts quality ranking. These helpers fix that:

- noise_robust_laplacian_var: 3x3 median blur (kills isolated speckles), Laplacian
  variance, then subtraction of the noise's own residual contribution
  (K_SIGMA * sigma^2). Median blur alone is NOT enough: strong sensor noise still
  inflated the variance 11x on SIDD; with the sigma correction the inflation is
  gone while RealBlur blur-ranking stays at 99.3% (sweep: scripts/
  experiment_spec098_sweep2.py).
- estimate_noise_sigma: wavelet-based noise standard deviation (skimage); on SIDD
  clean-vs-noisy pairs it scored 100% pair accuracy / AUC 0.993 at ~20 ms/image
  (see reports/2026-07-10_defect_noise/).
- noise_sigma_to_score: maps sigma to a [0, 1] higher-is-better quality component.
- estimate_sensor_noise_sigma (SIGHTING-170): the same estimate made robust to fine texture, for photos scored at
  the pipeline's 768 px analysis size. There, 5-6x downsampling packs real detail (grass, leaves, water) into the
  finest wavelet band that ``estimate_noise_sigma`` reads as noise: sigma 12-24 instead of ~2 at full size, so
  ``K_SIGMA * sigma^2`` exceeded the Laplacian variance and sharp photos scored exactly 0.0 (29 of 788 Germany
  photos, 14 of 715 Slovakia). It takes the 10th percentile of per-block estimates (the flattest blocks: sky,
  walls, where only noise is left), bias-corrected so pure noise reads the same, and never above the global one.

Framework-agnostic (numpy in / float out) so notebooks can use them directly,
per the spec-053 helper convention.
"""

import cv2
import numpy as np

# Calibrated on SIDD-Small sigma distributions (spec-098 T0.3):
# clean median score 0.76 (target >= 0.7), ISO>=1600 noisy median 0.14 (target <= 0.2).
SIGMA_HALF = 2.0

# Sharpness correction coefficient (spec-098 sweep v2): additive noise with std
# sigma contributes ~sigma^2 * (kernel sum-of-squares) to Laplacian variance;
# after the 3x3 median a residual remains. K=5 empirically zeroes the SIDD
# inflation without moving RealBlur pair accuracy (0.9929 at k=0 and k=5).
K_SIGMA = 5.0

# Sigma estimation runs on a central crop for large images: noise statistics are
# spatially stationary, and resizing (unlike cropping) would smooth the noise away.
_SIGMA_CROP = 1024


def noise_robust_laplacian_var(gray: np.ndarray, sigma: float = None) -> float:
    """
    Sharpness as Laplacian variance, noise-corrected (spec-098).

    Pipeline: 3x3 median blur (removes isolated speckles) -> Laplacian variance
    -> subtract the residual noise contribution K_SIGMA * sigma^2, floored at 0.
    A grain-drowned image whose detail is below its own noise floor correctly
    reads as "not sharp".

    Args:
        gray: 2-D grayscale image (uint8 or float32).
        sigma: pre-computed noise sigma for this image; estimated from ``gray``
               when None (pass it in to avoid double estimation).

    Returns:
        Corrected Laplacian variance (raw, unnormalized, >= 0).
    """
    if gray.dtype not in (np.uint8, np.uint16, np.float32):
        gray = gray.astype(np.float32)
    if sigma is None:
        sigma = estimate_noise_sigma(gray)
    smoothed = cv2.medianBlur(gray, 3)
    lap_var = float(cv2.Laplacian(smoothed, cv2.CV_64F).var())
    return max(lap_var - K_SIGMA * sigma * sigma, 0.0)


REGION_GRID = 4      # spec-127: the frame is cut into 4 x 4 tiles for the sharpest-region measure


def region_laplacian_var(gray: np.ndarray, sigma: float, grid: int = REGION_GRID) -> float:
    """Sharpness of the sharpest region (spec-127 R5): the frame cut into ``grid`` x ``grid`` tiles, each tile's
    Laplacian variance after the same 3x3 median and ``K_SIGMA * sigma^2`` correction as
    :func:`noise_robust_laplacian_var` (one image-wide sigma), and the largest kept. A portrait with a blurred
    background, or a subject on smooth water or sky, reads sharp when its subject is; a shaken photo stays soft
    everywhere.

    Returns: the corrected variance of the sharpest tile (raw, unnormalized, >= 0).
    """
    if gray.dtype not in (np.uint8, np.uint16, np.float32):
        gray = gray.astype(np.float32)
    lap = cv2.Laplacian(cv2.medianBlur(gray, 3), cv2.CV_64F)
    h, w = lap.shape[:2]
    tiles = [lap[i * h // grid:(i + 1) * h // grid, j * w // grid:(j + 1) * w // grid]
             for i in range(grid) for j in range(grid)]
    best = max((float(tile.var()) for tile in tiles if tile.size), default=0.0)
    return max(best - K_SIGMA * sigma * sigma, 0.0)


def estimate_noise_sigma(img: np.ndarray) -> float:
    """
    Wavelet-based noise standard deviation estimate.

    Args:
        img: BGR (H, W, 3) or grayscale (H, W) image.

    Returns:
        Estimated noise sigma in pixel-value units (higher = noisier).
    """
    from skimage.restoration import estimate_sigma

    h, w = img.shape[:2]
    if max(h, w) > _SIGMA_CROP:  # central crop: keeps noise stats, caps cost
        top = max(0, (h - _SIGMA_CROP) // 2)
        left = max(0, (w - _SIGMA_CROP) // 2)
        img = img[top:top + _SIGMA_CROP, left:left + _SIGMA_CROP]

    if img.ndim == 3:
        # Green channel only: standard luminance proxy, 6x faster than averaging
        # all 3 channels with identical pair discrimination on SIDD (spec-098 T0.4).
        sigma = estimate_sigma(img[:, :, 1])
    else:
        sigma = estimate_sigma(img)
    return float(sigma)


# SIGHTING-170: block size in wavelet coefficients (~32 px) and the percentile of the per-block estimates taken.
# For pure Gaussian noise the 10th percentile of 256-coefficient block medians reads 0.91 x sigma (simulated at
# sigma 2-10, 256 and 768 px), so it is divided by that to stay unbiased on noise-only images.
_BLOCK = 16
_BLOCK_PCT = 10
_BLOCK_BIAS = 0.91
_MAD_TO_SIGMA = 0.6745


def estimate_sensor_noise_sigma(img: np.ndarray) -> float:
    """Noise sigma that fine texture does not inflate (SIGHTING-170): ``min(global, flat-block estimate)``.

    Args:
        img: BGR (H, W, 3) or grayscale (H, W) image.

    Returns:
        Estimated sensor-noise sigma in pixel-value units (higher = noisier).
    """
    import pywt

    sigma = estimate_noise_sigma(img)
    h, w = img.shape[:2]
    if max(h, w) > _SIGMA_CROP:  # the same central crop as the global estimate
        top, left = max(0, (h - _SIGMA_CROP) // 2), max(0, (w - _SIGMA_CROP) // 2)
        img = img[top:top + _SIGMA_CROP, left:left + _SIGMA_CROP]
    channel = img[:, :, 1] if img.ndim == 3 else img
    hh = np.abs(pywt.dwt2(channel.astype(np.float64), "db2")[1][2])   # finest diagonal band, as skimage uses
    nh, nw = hh.shape[0] // _BLOCK, hh.shape[1] // _BLOCK
    if nh * nw < 4:              # too small to have flat blocks: the global estimate is all there is
        return sigma
    blocks = hh[:nh * _BLOCK, :nw * _BLOCK].reshape(nh, _BLOCK, nw, _BLOCK).swapaxes(1, 2).reshape(nh * nw, -1)
    flat = float(np.percentile(np.median(blocks, axis=1), _BLOCK_PCT)) / _MAD_TO_SIGMA / _BLOCK_BIAS
    return min(sigma, flat)


def noise_sigma_to_score(sigma: float, sigma_half: float = SIGMA_HALF) -> float:
    """
    Map noise sigma to a [0, 1] quality score (higher = cleaner).

    score = 1 / (1 + sigma / sigma_half); sigma_half is the sigma at which the
    score reaches 0.5.
    """
    return float(1.0 / (1.0 + max(sigma, 0.0) / sigma_half))

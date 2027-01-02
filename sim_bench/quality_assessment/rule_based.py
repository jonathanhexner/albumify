"""
Rule-based image quality assessment using hand-crafted features.
Implements sharpness, exposure, colorfulness, contrast, and noise metrics.
"""

import logging

import cv2
import numpy as np
from pathlib import Path
from typing import Dict, Any

from sim_bench.quality_assessment.base import QualityAssessor
from sim_bench.quality_assessment.noise_robust import (
    estimate_sensor_noise_sigma,
    noise_robust_laplacian_var,
    region_laplacian_var,
    noise_sigma_to_score,
)

logger = logging.getLogger(__name__)


def _register_heif() -> None:
    """Let PIL open HEIC (phones' default format) once, if pillow-heif is installed."""
    global _HEIF_DONE
    if not _HEIF_DONE:
        _HEIF_DONE = True
        try:
            from pillow_heif import register_heif_opener
            register_heif_opener()
        except ImportError:
            logger.info("pillow-heif not installed: HEIC photos cannot be scored")


_HEIF_DONE = False


class RuleBasedQuality(QualityAssessor):
    """Rule-based quality assessment using multiple hand-crafted metrics."""

    def __init__(
        self,
        weights: Dict[str, float] = None,
        device: str = 'cpu'
    ):
        """
        Initialize rule-based quality assessor.

        Args:
            weights: Dictionary of feature weights
                    {'sharpness': 0.30, 'exposure': 0.25, 'colorfulness': 0.05,
                     'contrast': 0.10, 'noise': 0.30}
            device: Device (not used for rule-based, kept for API consistency)
        """
        super().__init__(device)

        # Default weights; noise component added in spec-098 (sensor noise used to
        # INVERT scoring — see reports/2026-07-10_defect_noise/). Colorfulness is
        # down-weighted .20 -> .05 because chroma noise inflates it; the .30 noise
        # weight is what reaches 99.4% clean-vs-noisy pair accuracy on SIDD
        # (weight sweep: scripts/experiment_spec098_sweep3.py).
        self.weights = weights or {
            'sharpness': 0.30,
            'exposure': 0.25,
            'colorfulness': 0.05,
            'contrast': 0.10,
            'noise': 0.30
        }
        
        # Normalize weights
        total = sum(self.weights.values())
        self.weights = {k: v/total for k, v in self.weights.items()}
        
    def _load_image_with_exif(self, image_path: str) -> np.ndarray:
        """Load image with EXIF orientation correction. HEIC included; an unreadable file raises (PIL's
        ``UnidentifiedImageError`` / ``OSError``), never a blank image that would score 0 (SIGHTING-170)."""
        from PIL import Image, ImageOps

        _register_heif()
        with Image.open(image_path) as pil_img:
            # Apply EXIF orientation (fixes rotation issues)
            pil_img = ImageOps.exif_transpose(pil_img)
            # Convert to RGB if needed
            if pil_img.mode != 'RGB':
                pil_img = pil_img.convert('RGB')
            # Convert to BGR for OpenCV compatibility
            img = np.array(pil_img)
            img = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
        return img

    def assess_image(self, image_path: str) -> float:
        """
        Assess image quality using combined metrics.

        Args:
            image_path: Path to image file

        Returns:
            Quality score [0-1], higher is better
        """
        img = self._load_image_with_exif(image_path)
        if img is None:
            raise ValueError(f"Could not load image: {image_path}")
            
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        # Compute individual metrics (sigma first: sharpness correction needs it)
        noise_sigma = self._compute_noise_sigma(img)
        sharpness = self._compute_sharpness(gray, noise_sigma)
        exposure = self._compute_exposure_quality(gray)
        colorfulness = self._compute_colorfulness(img)
        contrast = self._compute_contrast(gray)

        # Normalize metrics to [0, 1] range
        sharpness_norm = self._normalize_sharpness(sharpness)
        exposure_norm = exposure  # Already in [0, 1]
        color_norm = self._normalize_colorfulness(colorfulness)
        contrast_norm = contrast  # Already normalized
        noise_norm = noise_sigma_to_score(noise_sigma)

        # Weighted combination
        quality = (
            self.weights.get('sharpness', 0) * sharpness_norm +
            self.weights.get('exposure', 0) * exposure_norm +
            self.weights.get('colorfulness', 0) * color_norm +
            self.weights.get('contrast', 0) * contrast_norm +
            self.weights.get('noise', 0) * noise_norm
        )

        return float(quality)
    
    def _compute_sharpness(self, gray: np.ndarray, noise_sigma: float = None) -> float:
        """
        Compute sharpness using noise-robust Laplacian variance (spec-098).

        3x3 median blur + K_SIGMA*sigma^2 subtraction, so grain no longer
        masquerades as sharpness (raw Laplacian inflated 39x on SIDD).

        Args:
            gray: Grayscale image
            noise_sigma: pre-computed sigma (estimated from gray when None)

        Returns:
            Corrected Laplacian variance (raw score, >= 0)
        """
        return noise_robust_laplacian_var(gray, noise_sigma)

    def _compute_noise_sigma(self, img: np.ndarray) -> float:
        """
        Estimate sensor-noise sigma via wavelets (spec-098), robust to fine texture (SIGHTING-170: at the
        768 px analysis size the plain estimate read grass and leaves as noise and zeroed sharp photos).

        Args:
            img: BGR image

        Returns:
            Noise sigma (raw; higher = noisier). Map with noise_sigma_to_score().
        """
        return estimate_sensor_noise_sigma(img)
    
    def _compute_sharpness_tenengrad(self, gray: np.ndarray) -> float:
        """
        Alternative: Tenengrad sharpness measure using Sobel operators.
        
        Args:
            gray: Grayscale image
            
        Returns:
            Tenengrad score
        """
        sobel_x = cv2.Sobel(gray, cv2.CV_64F, 1, 0, ksize=3)
        sobel_y = cv2.Sobel(gray, cv2.CV_64F, 0, 1, ksize=3)
        gradient = np.sqrt(sobel_x**2 + sobel_y**2)
        
        # Only consider gradients above threshold
        threshold = gradient.mean()
        gradient_filtered = gradient[gradient > threshold]
        
        if len(gradient_filtered) == 0:
            return 0.0
            
        return float(np.sum(gradient_filtered**2))
    
    def _compute_exposure_quality(self, gray: np.ndarray) -> float:
        """
        Compute exposure quality based on histogram clipping and dynamic range.
        
        Args:
            gray: Grayscale image
            
        Returns:
            Exposure score [0, 1], higher is better
        """
        hist = cv2.calcHist([gray], [0], None, [256], [0, 256]).flatten()
        hist = hist / hist.sum()  # Normalize
        
        # Penalize clipping (pure black/white)
        clip_black = hist[0]
        clip_white = hist[255]
        clip_penalty = clip_black + clip_white
        
        # Compute histogram entropy (dynamic range usage)
        hist_nonzero = hist[hist > 0]
        entropy = -np.sum(hist_nonzero * np.log(hist_nonzero))
        entropy_normalized = entropy / np.log(256)  # [0, 1]
        
        # Combine: good exposure = low clipping + high dynamic range
        exposure_score = (1.0 - clip_penalty) * 0.5 + entropy_normalized * 0.5
        
        return float(np.clip(exposure_score, 0, 1))
    
    def _compute_colorfulness(self, img: np.ndarray) -> float:
        """
        Compute colorfulness using Hasler & Süsstrunk metric.
        
        Args:
            img: BGR image
            
        Returns:
            Colorfulness score (raw)
        """
        # Split into channels
        (B, G, R) = cv2.split(img.astype(float))
        
        # Compute opponent color space
        rg = R - G
        yb = 0.5 * (R + G) - B
        
        # Compute statistics
        rg_mean = np.mean(rg)
        rg_std = np.std(rg)
        yb_mean = np.mean(yb)
        yb_std = np.std(yb)
        
        # Colorfulness metric
        std_root = np.sqrt(rg_std**2 + yb_std**2)
        mean_root = np.sqrt(rg_mean**2 + yb_mean**2)
        
        colorfulness = std_root + 0.3 * mean_root
        
        return float(colorfulness)
    
    def _compute_contrast(self, gray: np.ndarray) -> float:
        """
        Compute RMS contrast.
        
        Args:
            gray: Grayscale image
            
        Returns:
            Normalized contrast [0, 1]
        """
        mean_val = gray.mean()
        if mean_val == 0:
            return 0.0
            
        std_val = gray.std()
        rms_contrast = std_val / mean_val
        
        # Normalize: typical good images have RMS contrast 0.2-0.8
        contrast_normalized = np.clip(rms_contrast / 0.8, 0, 1)
        
        return float(contrast_normalized)
    
    def _normalize_sharpness(self, sharpness: float) -> float:
        """
        Normalize sharpness score to [0, 1].
        
        Args:
            sharpness: Raw Laplacian variance
            
        Returns:
            Normalized score
        """
        # Typical range: 0-1000 for natural images
        # Good sharp images: >100, excellent: >500
        normalized = sharpness / 1000.0
        return float(np.clip(normalized, 0, 1))
    
    def _normalize_colorfulness(self, colorfulness: float) -> float:
        """
        Normalize colorfulness score to [0, 1].
        
        Args:
            colorfulness: Raw colorfulness score
            
        Returns:
            Normalized score
        """
        # Typical range: 0-150
        # Good colorful images: 40-80, very vibrant: >100
        normalized = colorfulness / 100.0
        return float(np.clip(normalized, 0, 1))
    
    def get_config(self) -> Dict[str, Any]:
        """Get method configuration."""
        config = super().get_config()
        config.update({
            'weights': self.weights
        })
        return config
    
    def get_detailed_scores(self, image_path: str) -> Dict[str, float]:
        """
        Get detailed breakdown of all quality metrics.

        Args:
            image_path: Path to image

        Returns:
            Dictionary with individual metric scores
        """
        img = self._load_image_with_exif(image_path)
        if img is None:
            raise ValueError(f"Could not load image: {image_path}")
            
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        noise_sigma = self._compute_noise_sigma(img)
        sharpness = self._compute_sharpness(gray, noise_sigma)
        exposure = self._compute_exposure_quality(gray)
        colorfulness = self._compute_colorfulness(img)
        contrast = self._compute_contrast(gray)

        region = region_laplacian_var(gray, noise_sigma)        # spec-127: the sharpest 4x4 tile
        scores = {
            'sharpness_raw': sharpness,
            'sharpness_normalized': self._normalize_sharpness(sharpness),
            'sharpness_region_raw': region,
            'sharpness_region': self._normalize_sharpness(region),
            'exposure': exposure,
            'colorfulness_raw': colorfulness,
            'colorfulness_normalized': self._normalize_colorfulness(colorfulness),
            'contrast': contrast,
            'noise_sigma': noise_sigma,
            'noise_score': noise_sigma_to_score(noise_sigma),
        }
        # Weighted overall computed inline (avoids re-loading/re-scoring the image)
        scores['overall'] = float(
            self.weights.get('sharpness', 0) * scores['sharpness_normalized'] +
            self.weights.get('exposure', 0) * scores['exposure'] +
            self.weights.get('colorfulness', 0) * scores['colorfulness_normalized'] +
            self.weights.get('contrast', 0) * scores['contrast'] +
            self.weights.get('noise', 0) * scores['noise_score']
        )
        return scores








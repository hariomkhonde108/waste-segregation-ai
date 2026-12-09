"""Pluggable ML inference package for Waste Segregation AI."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ml.base import (
    CANONICAL_CATEGORIES,
    HAZARDOUS_CATEGORIES,
    CategoryScore,
    ClassificationResult,
    Classifier,
    build_classification_result,
)
from ml.preprocess import (
    ALLOWED_IMAGE_FORMATS,
    ALLOWED_MIME_TYPES,
    ImageValidationError,
    strip_exif_and_validate,
)
from ml.registry import create_classifier, load_ml_config

if TYPE_CHECKING:
    from ml.clip_zeroshot import CLIPZeroShotClassifier
    from ml.hf_waste import HFWasteClassifier
    from ml.hybrid import HybridWasteClassifier

__all__ = [
    "ALLOWED_IMAGE_FORMATS",
    "ALLOWED_MIME_TYPES",
    "CANONICAL_CATEGORIES",
    "CLIPZeroShotClassifier",
    "CategoryScore",
    "ClassificationResult",
    "Classifier",
    "HAZARDOUS_CATEGORIES",
    "HFWasteClassifier",
    "HybridWasteClassifier",
    "ImageValidationError",
    "build_classification_result",
    "create_classifier",
    "load_ml_config",
    "strip_exif_and_validate",
]


def __getattr__(name: str) -> Any:
    if name == "HFWasteClassifier":
        from ml.hf_waste import HFWasteClassifier

        return HFWasteClassifier
    if name == "CLIPZeroShotClassifier":
        from ml.clip_zeroshot import CLIPZeroShotClassifier

        return CLIPZeroShotClassifier
    if name == "HybridWasteClassifier":
        from ml.hybrid import HybridWasteClassifier

        return HybridWasteClassifier
    raise AttributeError(f"module 'ml' has no attribute {name!r}")

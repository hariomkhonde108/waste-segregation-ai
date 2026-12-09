"""Shared test fixtures, synthetic image builders, and mock classifiers."""

from __future__ import annotations

import io
from collections.abc import Sequence

import pytest
from PIL import ExifTags, Image

from ml.base import (
    CategoryScore,
    ClassificationResult,
    Classifier,
    build_classification_result,
)


def make_image_bytes(
    fmt: str = "JPEG",
    size: tuple[int, int] = (64, 64),
    color: tuple[int, ...] = (120, 180, 90),
    mode: str = "RGB",
) -> bytes:
    """Create an in-memory encoded image of the requested format."""
    img = Image.new(mode, size, color)
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


def make_jpeg_with_exif(
    size: tuple[int, int] = (40, 20),
    orientation: int = 1,
    include_gps: bool = True,
) -> bytes:
    """Create an in-memory JPEG containing real EXIF and optional GPS metadata."""
    img = Image.new("RGB", size, (45, 130, 200))
    exif = Image.Exif()
    exif[ExifTags.Base.Orientation] = orientation
    exif[ExifTags.Base.Make] = "TestCamera"
    exif[ExifTags.Base.Model] = "Model-X"
    exif[ExifTags.Base.DateTime] = "2026:01:15 10:30:00"
    if include_gps:
        exif[ExifTags.IFD.GPSInfo] = {
            ExifTags.GPS.GPSLatitudeRef: "N",
            ExifTags.GPS.GPSLatitude: (37.0, 46.0, 30.0),
            ExifTags.GPS.GPSLongitudeRef: "W",
            ExifTags.GPS.GPSLongitude: (122.0, 25.0, 10.0),
        }

    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif.tobytes())
    return buf.getvalue()


class FakeClassifier(Classifier):
    """Deterministic in-memory classifier stub for fast API unit tests."""

    backend_name: str = "fake"
    model_id: str = "fake-waste-v1"

    def __init__(
        self,
        *,
        raw_scores: Sequence[CategoryScore] | dict[str, float] | None = None,
        confidence_threshold: float = 0.55,
        loaded: bool = True,
        inference_ms: float = 12.5,
    ) -> None:
        self._raw_scores: Sequence[CategoryScore] | dict[str, float] = (
            raw_scores
            if raw_scores is not None
            else {"plastic": 0.91, "metal": 0.06, "other": 0.03}
        )
        self._confidence_threshold = confidence_threshold
        self._loaded = loaded
        self._inference_ms = inference_ms

        self.classify_calls: int = 0
        self.received_exif: dict[int, object] | None = None
        self.received_info: dict[str, object] | None = None
        self.received_mode: str | None = None
        self.received_size: tuple[int, int] | None = None

    def load(self) -> None:
        self._loaded = True

    def is_loaded(self) -> bool:
        return self._loaded

    def classify(self, image: Image.Image) -> ClassificationResult:
        self.classify_calls += 1
        self.received_exif = dict(image.getexif())
        self.received_info = dict(image.info)
        self.received_mode = image.mode
        self.received_size = image.size

        return build_classification_result(
            self._raw_scores,
            model_id=self.model_id,
            backend=self.backend_name,
            inference_ms=self._inference_ms,
            confidence_threshold=self._confidence_threshold,
            top_k=3,
            hazardous_min_confidence=0.01,
        )


@pytest.fixture
def plastic_classifier() -> FakeClassifier:
    """FakeClassifier returning confident 'plastic' prediction."""
    return FakeClassifier(
        raw_scores={"plastic": 0.91, "metal": 0.06, "other": 0.03},
    )


@pytest.fixture
def unsure_classifier() -> FakeClassifier:
    """FakeClassifier returning low-confidence prediction triggering unsure fallback."""
    return FakeClassifier(
        raw_scores={"plastic": 0.34, "paper": 0.33, "other": 0.33},
        confidence_threshold=0.55,
    )


@pytest.fixture
def hazardous_top3_classifier() -> FakeClassifier:
    """FakeClassifier returning plastic top-1 with battery in top-3."""
    return FakeClassifier(
        raw_scores={"plastic": 0.72, "battery": 0.15, "metal": 0.08},
    )

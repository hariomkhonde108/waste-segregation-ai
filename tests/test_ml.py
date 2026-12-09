"""Unit and smoke tests for ml.base, ml.preprocess, ml.registry, and real models."""

from __future__ import annotations

import io

import pytest
from PIL import Image

from ml.base import (
    CANONICAL_CATEGORY_SET,
    CategoryScore,
    ClassificationResult,
    Classifier,
    build_classification_result,
)
from ml.clip_zeroshot import CLIPZeroShotClassifier
from ml.hf_waste import HFWasteClassifier
from ml.hybrid import HybridWasteClassifier
from ml.preprocess import ImageValidationError, strip_exif_and_validate
from ml.registry import create_classifier
from tests.conftest import make_image_bytes, make_jpeg_with_exif

# ---------------------------------------------------------------------------
# ml.base.build_classification_result
# ---------------------------------------------------------------------------


def test_build_classification_result_aggregates_and_sorts_top3() -> None:
    """Raw scores for the same canonical category are summed and sorted top-3."""
    raw_scores = [
        CategoryScore(category="textile", confidence=0.40, raw_label="Clothes"),
        CategoryScore(category="textile", confidence=0.32, raw_label="Shoes"),
        CategoryScore(category="plastic", confidence=0.18, raw_label="Plastic"),
        CategoryScore(category="paper", confidence=0.06, raw_label="Paper"),
        CategoryScore(category="metal", confidence=0.04, raw_label="Metal"),
    ]
    result = build_classification_result(
        raw_scores,
        model_id="test-model",
        backend="test-backend",
        inference_ms=5.0,
        confidence_threshold=0.55,
        top_k=3,
    )

    assert result.category == "textile"
    assert result.confidence == pytest.approx(0.72)
    assert result.is_unsure is False
    assert [p.category for p in result.top_predictions] == ["textile", "plastic", "paper"]
    assert result.top_predictions[0].raw_label == "Clothes"
    assert result.hazardous_in_top3 is False
    assert result.hazardous_categories_detected == []


def test_build_classification_result_low_confidence_unsure_fallback() -> None:
    """Scores below confidence_threshold fall back to category='unsure', is_unsure=True."""
    result = build_classification_result(
        {"plastic": 0.42, "paper": 0.35, "other": 0.23},
        model_id="test-model",
        backend="test-backend",
        inference_ms=4.2,
        confidence_threshold=0.55,
    )
    assert result.category == "unsure"
    assert result.is_unsure is True
    assert result.confidence == pytest.approx(0.42)


def test_build_classification_result_explicit_unsure() -> None:
    """Explicit top-1 'unsure' prediction sets is_unsure=True even above threshold."""
    result = build_classification_result(
        {"unsure": 0.88, "other": 0.12},
        model_id="test-model",
        backend="test-backend",
        inference_ms=3.1,
        confidence_threshold=0.55,
    )
    assert result.category == "unsure"
    assert result.is_unsure is True


def test_build_classification_result_hazardous_in_top3() -> None:
    """Hazardous category in top-3 sets hazardous_in_top3=True and lists it."""
    result = build_classification_result(
        {"plastic": 0.72, "battery": 0.15, "metal": 0.08, "paper": 0.05},
        model_id="test-model",
        backend="test-backend",
        inference_ms=6.0,
        confidence_threshold=0.55,
        hazardous_min_confidence=0.01,
    )
    assert result.category == "plastic"
    assert result.is_unsure is False
    assert result.hazardous_in_top3 is True
    assert result.hazardous_categories_detected == ["battery"]


def test_build_classification_result_rejects_unknown_category() -> None:
    """Unknown canonical category raises ValueError."""
    with pytest.raises(ValueError, match="Unknown canonical category"):
        build_classification_result(
            {"plutonium": 0.99},
            model_id="test-model",
            backend="test-backend",
            inference_ms=1.0,
        )


# ---------------------------------------------------------------------------
# ml.preprocess.strip_exif_and_validate
# ---------------------------------------------------------------------------


def test_strip_exif_and_gps_metadata() -> None:
    """EXIF and GPS metadata are completely stripped from the returned Image."""
    raw = make_jpeg_with_exif(size=(40, 20), orientation=1, include_gps=True)
    # Confirm source bytes actually contain EXIF/GPS before stripping.
    with Image.open(io.BytesIO(raw)) as src:
        assert len(src.getexif()) > 0

    clean = strip_exif_and_validate(raw, content_type="image/jpeg")
    assert clean.mode == "RGB"
    assert clean.size == (40, 20)
    assert dict(clean.getexif()) == {}
    assert clean.info == {}


def test_exif_orientation_applied_before_stripping() -> None:
    """EXIF Orientation=6 rotates a 40x20 image to 20x40 before stripping EXIF."""
    raw = make_jpeg_with_exif(size=(40, 20), orientation=6, include_gps=True)
    clean = strip_exif_and_validate(raw, content_type="image/jpeg")

    assert clean.size == (20, 40)
    assert dict(clean.getexif()) == {}
    assert clean.info == {}


def test_transparent_png_composited_on_white() -> None:
    """Transparent PNG pixels are composited onto a white RGB background."""
    img = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    img.putpixel((5, 5), (200, 10, 10, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")

    clean = strip_exif_and_validate(buf.getvalue(), content_type="image/png")
    assert clean.mode == "RGB"
    assert clean.getpixel((0, 0)) == (255, 255, 255)
    assert clean.getpixel((5, 5)) == (200, 10, 10)


@pytest.mark.parametrize("fmt,mime", [("WEBP", "image/webp"), ("GIF", "image/gif")])
def test_supported_image_formats(fmt: str, mime: str) -> None:
    """WEBP and GIF formats validate and decode cleanly to RGB."""
    raw = make_image_bytes(fmt=fmt, size=(32, 32))
    clean = strip_exif_and_validate(raw, content_type=mime)
    assert clean.mode == "RGB"
    assert clean.size == (32, 32)
    assert dict(clean.getexif()) == {}


def test_strip_exif_rejects_empty_oversized_non_image_and_corrupt() -> None:
    """Reject empty (400), oversized (413), non-image (415), and corrupt JPEG (400)."""
    with pytest.raises(ImageValidationError) as empty_exc:
        strip_exif_and_validate(b"", content_type="image/jpeg")
    assert empty_exc.value.status_code == 400

    valid_jpg = make_image_bytes("JPEG", size=(32, 32))
    with pytest.raises(ImageValidationError) as big_exc:
        strip_exif_and_validate(valid_jpg, content_type="image/jpeg", max_bytes=10)
    assert big_exc.value.status_code == 413

    with pytest.raises(ImageValidationError) as mime_exc:
        strip_exif_and_validate(b"not an image", content_type="text/plain")
    assert mime_exc.value.status_code == 415

    with pytest.raises(ImageValidationError) as pdf_exc:
        strip_exif_and_validate(b"%PDF-1.4\n%fake pdf\n", content_type="application/octet-stream")
    assert pdf_exc.value.status_code == 400

    with pytest.raises(ImageValidationError) as corrupt_exc:
        strip_exif_and_validate(b"\xff\xd8\xff\xe0corrupted", content_type="image/jpeg")
    assert corrupt_exc.value.status_code == 400


# ---------------------------------------------------------------------------
# ml.registry.create_classifier
# ---------------------------------------------------------------------------


def test_registry_swaps_backends_lazy() -> None:
    """create_classifier instantiates hf_waste, clip_zeroshot, and hybrid lazily."""
    hf = create_classifier(backend_override="hf_waste", lazy=True)
    assert isinstance(hf, Classifier)
    assert isinstance(hf, HFWasteClassifier)
    assert hf.backend_name == "hf_waste"
    assert hf.is_loaded() is False

    clip = create_classifier(backend_override="clip_zeroshot", lazy=True)
    assert isinstance(clip, CLIPZeroShotClassifier)
    assert clip.backend_name == "clip_zeroshot"
    assert clip.is_loaded() is False

    hybrid = create_classifier(backend_override="hybrid", lazy=True)
    assert isinstance(hybrid, HybridWasteClassifier)
    assert hybrid.backend_name == "hybrid"
    assert hybrid.is_loaded() is False


def test_registry_env_override_and_invalid_backend(monkeypatch: pytest.MonkeyPatch) -> None:
    """ML_BACKEND env var selects backend and unknown backend raises ValueError."""
    monkeypatch.setenv("ML_BACKEND", "clip_zeroshot")
    clf = create_classifier(lazy=True)
    assert isinstance(clf, CLIPZeroShotClassifier)

    with pytest.raises(ValueError, match="Unsupported ML backend"):
        create_classifier(backend_override="unknown_backend", lazy=True)


# ---------------------------------------------------------------------------
# Real cached model smoke test
# ---------------------------------------------------------------------------


@pytest.mark.slow_model
def test_real_hybrid_model_inference_smoke(monkeypatch: pytest.MonkeyPatch) -> None:
    """Load real HybridWasteClassifier from local HF cache and classify a synthetic image."""
    monkeypatch.setenv("ML_LOCAL_FILES_ONLY", "true")
    classifier = create_classifier(backend_override="hybrid", lazy=False)
    assert classifier.is_loaded() is True

    synthetic = Image.new("RGB", (224, 224), (30, 144, 255))
    result = classifier.classify(synthetic)

    assert isinstance(result, ClassificationResult)
    assert result.backend == "hybrid"
    assert result.category in CANONICAL_CATEGORY_SET
    assert 0.0 <= result.confidence <= 1.0
    assert 1 <= len(result.top_predictions) <= 3
    assert result.inference_ms >= 0.0
    for pred in result.top_predictions:
        assert pred.category in CANONICAL_CATEGORY_SET
        assert 0.0 <= pred.confidence <= 1.0

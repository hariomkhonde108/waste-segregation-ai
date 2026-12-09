"""FastAPI endpoint tests using TestClient and deterministic FakeClassifier."""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.config import REPO_ROOT, Settings
from backend.guidance import DisposalGuidanceStore
from backend.main import create_app
from backend.schemas import (
    CategoriesResponse,
    HealthResponse,
    PredictResponse,
    RegionsResponse,
)
from tests.conftest import FakeClassifier, make_image_bytes, make_jpeg_with_exif

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"}


def _snapshot_image_files(directories: list[Path]) -> set[Path]:
    found: set[Path] = set()
    for base in directories:
        if not base.exists():
            continue
        for item in base.iterdir():
            if item.is_file() and item.suffix.lower() in IMAGE_EXTENSIONS:
                found.add(item.resolve())
    return found


def _make_client(
    classifier: FakeClassifier,
    *,
    max_image_bytes: int = 10 * 1024 * 1024,
) -> TestClient:
    settings = Settings(eager_load_model=False, max_image_bytes=max_image_bytes)
    app = create_app(classifier=classifier, settings=settings)
    return TestClient(app)


def test_health_endpoint(plastic_classifier: FakeClassifier) -> None:
    """GET /health returns 200 and matches HealthResponse schema."""
    with _make_client(plastic_classifier) as client:
        resp = client.get("/health")
    assert resp.status_code == 200
    payload = HealthResponse(**resp.json())
    assert payload.status == "ok"
    assert payload.model_loaded is True
    assert payload.active_backend == "fake"
    assert payload.model_id == "fake-waste-v1"
    assert payload.default_region == "india"
    assert set(["india", "eu", "us"]).issubset(payload.supported_regions)


def test_regions_endpoint(plastic_classifier: FakeClassifier) -> None:
    """GET /regions returns default_region='india' and includes india, eu, us."""
    with _make_client(plastic_classifier) as client:
        resp = client.get("/regions")
    assert resp.status_code == 200
    payload = RegionsResponse(**resp.json())
    assert payload.default_region == "india"
    region_ids = {region.id for region in payload.regions}
    assert {"india", "eu", "us"}.issubset(region_ids)


def test_categories_endpoint_and_invalid_region(plastic_classifier: FakeClassifier) -> None:
    """GET /categories returns all 13 categories; invalid region returns 400."""
    with _make_client(plastic_classifier) as client:
        default_resp = client.get("/categories")
        eu_resp = client.get("/categories?region=eu")
        bad_resp = client.get("/categories?region=mars")

    assert default_resp.status_code == 200
    default_payload = CategoriesResponse(**default_resp.json())
    assert default_payload.region == "india"
    assert len(default_payload.categories) == 13

    assert eu_resp.status_code == 200
    eu_payload = CategoriesResponse(**eu_resp.json())
    assert eu_payload.region == "eu"
    assert len(eu_payload.categories) == 13

    assert bad_resp.status_code == 400


def test_predict_strips_exif_and_stores_zero_files_on_disk(
    plastic_classifier: FakeClassifier,
) -> None:
    """POST /predict strips EXIF/GPS before inference and writes no image files to disk."""
    raw_jpeg = make_jpeg_with_exif(size=(40, 20), orientation=6, include_gps=True)
    watched_dirs = [REPO_ROOT, REPO_ROOT / "backend", Path(tempfile.gettempdir())]
    before_files = _snapshot_image_files(watched_dirs)

    with _make_client(plastic_classifier) as client:
        resp = client.post(
            "/predict",
            files={"file": ("photo.jpg", raw_jpeg, "image/jpeg")},
        )

    after_files = _snapshot_image_files(watched_dirs)
    assert after_files == before_files

    assert resp.status_code == 200
    payload = PredictResponse(**resp.json())
    assert payload.category == "plastic"
    assert payload.is_unsure is False
    assert payload.privacy.exif_stripped is True
    assert payload.privacy.image_stored is False

    # Verify the classifier itself received an EXIF/GPS-free, orientation-corrected RGB image.
    assert plastic_classifier.classify_calls == 1
    assert plastic_classifier.received_exif == {}
    assert plastic_classifier.received_info == {}
    assert plastic_classifier.received_mode == "RGB"
    assert plastic_classifier.received_size == (20, 40)


@pytest.mark.parametrize("region", ["eu", "us"])
def test_predict_region_swap_query_and_form(
    plastic_classifier: FakeClassifier,
    region: str,
) -> None:
    """POST /predict supports region via both query parameter and form field."""
    store = DisposalGuidanceStore()
    expected = store.get_guidance("plastic", region)
    img_bytes = make_image_bytes("PNG", size=(32, 32))

    with _make_client(plastic_classifier) as client:
        query_resp = client.post(
            f"/predict?region={region}",
            files={"file": ("item.png", img_bytes, "image/png")},
        )
        form_resp = client.post(
            "/predict",
            data={"region": region},
            files={"file": ("item.png", img_bytes, "image/png")},
        )

    for resp in (query_resp, form_resp):
        assert resp.status_code == 200
        payload = PredictResponse(**resp.json())
        assert payload.region == region
        assert payload.bin.name == expected["bin"]["name"]
        assert payload.bin.color == expected["bin"]["color"]
        assert payload.bin.hex == expected["bin"]["hex"]
        assert payload.steps == expected["steps"]


def test_predict_unsure_fallback(unsure_classifier: FakeClassifier) -> None:
    """Low-confidence predictions return is_unsure=True and standard retake message."""
    img_bytes = make_image_bytes("JPEG", size=(32, 32))
    with _make_client(unsure_classifier) as client:
        resp = client.post(
            "/predict",
            files={"file": ("blur.jpg", img_bytes, "image/jpeg")},
        )

    assert resp.status_code == 200
    payload = PredictResponse(**resp.json())
    assert payload.category == "unsure"
    assert payload.is_unsure is True
    assert payload.message == "Unsure, please retake the photo"


def test_predict_hazardous_in_top3_caution(
    hazardous_top3_classifier: FakeClassifier,
) -> None:
    """Hazardous candidate in top-3 triggers hazardous_warning and caution message."""
    img_bytes = make_image_bytes("JPEG", size=(32, 32))
    with _make_client(hazardous_top3_classifier) as client:
        resp = client.post(
            "/predict",
            files={"file": ("device.jpg", img_bytes, "image/jpeg")},
        )

    assert resp.status_code == 200
    payload = PredictResponse(**resp.json())
    assert payload.category == "plastic"
    assert payload.hazardous_warning is True
    assert payload.hazardous_categories_in_top3 == ["battery"]
    assert payload.hazardous_caution_message is not None
    assert payload.hazardous_caution_message.strip() != ""


def test_predict_validation_errors(plastic_classifier: FakeClassifier) -> None:
    """Verify 415 for invalid MIME, 400 for empty file, 413 for oversized, 400 for bad region."""
    valid_jpeg = make_image_bytes("JPEG", size=(32, 32))

    with _make_client(plastic_classifier, max_image_bytes=64) as client:
        bad_mime = client.post(
            "/predict",
            files={"file": ("notes.txt", b"hello world", "text/plain")},
        )
        empty_file = client.post(
            "/predict",
            files={"file": ("empty.jpg", b"", "image/jpeg")},
        )
        oversized = client.post(
            "/predict",
            files={"file": ("big.jpg", valid_jpeg, "image/jpeg")},
        )
        bad_region = client.post(
            "/predict?region=mars",
            files={"file": ("ok.jpg", valid_jpeg[:32], "image/jpeg")},
        )

    assert bad_mime.status_code == 415
    assert empty_file.status_code == 400
    assert oversized.status_code == 413
    assert bad_region.status_code == 400

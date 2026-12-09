"""Production FastAPI application for Waste Segregation AI."""

from __future__ import annotations

import json
import logging
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from PIL import Image
from starlette.concurrency import run_in_threadpool

from ml.base import ClassificationResult, Classifier
from ml.preprocess import ImageValidationError, strip_exif_and_validate

from .config import Settings
from .guidance import DisposalGuidanceStore
from .schemas import (
    BinInfo,
    CategoriesResponse,
    CategoryItem,
    HealthResponse,
    ModelMetadata,
    PredictResponse,
    PrivacyInfo,
    RegionInfo,
    RegionsResponse,
    TopPrediction,
)

_LOG_EXTRA_FIELDS = (
    "event",
    "category",
    "region",
    "is_unsure",
    "hazardous_warning",
    "inference_ms",
    "backend",
    "model_id",
    "status_code",
)


class _StructuredJsonFormatter(logging.Formatter):
    """Emit structured JSON logs containing non-PII operational fields only."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for field in _LOG_EXTRA_FIELDS:
            value = getattr(record, field, None)
            if value is not None:
                payload[field] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload)


def _configure_logger() -> logging.Logger:
    logger = logging.getLogger("waste_segregation.api")
    if not logging.getLogger().handlers and not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(_StructuredJsonFormatter())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger


logger = _configure_logger()


def get_settings(app: FastAPI) -> Settings:
    """Return the active Settings instance attached to the app state."""
    app_settings: Settings | None = getattr(app.state, "settings", None)
    if app_settings is None:
        app_settings = Settings()
        app.state.settings = app_settings
    return app_settings


def get_guidance_store(app: FastAPI) -> DisposalGuidanceStore:
    """Return the cached DisposalGuidanceStore, initializing lazily if lifespan was bypassed."""
    store: DisposalGuidanceStore | None = getattr(app.state, "guidance_store", None)
    if store is None:
        app_settings = get_settings(app)
        store = DisposalGuidanceStore(
            yaml_path=app_settings.guidance_yaml_path,
            default_region_override=app_settings.default_region,
        )
        app.state.guidance_store = store
    return store


def _create_default_classifier(app_settings: Settings) -> Classifier:
    from ml.registry import create_classifier

    return create_classifier(
        backend_override=app_settings.ml_backend,
        config_path=app_settings.ml_config_path,
        lazy=not app_settings.eager_load_model,
    )


def get_classifier(app: FastAPI) -> Classifier:
    """Return the active Classifier, initializing lazily if lifespan was bypassed."""
    clf: Classifier | None = getattr(app.state, "classifier", None)
    if clf is None:
        app_settings = get_settings(app)
        clf = _create_default_classifier(app_settings)
        app.state.classifier = clf
    return clf


def _get_load_lock(app: FastAPI) -> threading.Lock:
    lock: threading.Lock | None = getattr(app.state, "classifier_load_lock", None)
    if lock is None:
        lock = threading.Lock()
        app.state.classifier_load_lock = lock
    return lock


def _run_inference(
    clf: Classifier,
    image: Image.Image,
    load_lock: threading.Lock,
) -> ClassificationResult:
    if not clf.is_loaded():
        with load_lock:
            if not clf.is_loaded():
                clf.load()
    return clf.classify(image)


async def _read_upload_bytes(file: UploadFile, max_bytes: int) -> bytes:
    try:
        if file.size is not None and file.size > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail=f"Image exceeds maximum allowed size of {max_bytes} bytes.",
            )
        raw_bytes = await file.read()
    finally:
        await file.close()

    if not raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded image file is empty.",
        )

    if len(raw_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Image exceeds maximum allowed size of {max_bytes} bytes.",
        )

    return raw_bytes


def _collect_hazardous_categories(
    result: ClassificationResult,
    guidance_store: DisposalGuidanceStore,
) -> list[str]:
    hazardous_cats: list[str] = []
    seen: set[str] = set()

    for pred in result.top_predictions[:3]:
        if (
            guidance_store.is_hazardous(pred.category)
            and pred.confidence >= 0.01
            and pred.category not in seen
        ):
            seen.add(pred.category)
            hazardous_cats.append(pred.category)

    for category in result.hazardous_categories_detected:
        if guidance_store.is_hazardous(category) and category not in seen:
            seen.add(category)
            hazardous_cats.append(category)

    return hazardous_cats


def _build_hazardous_caution_message(
    effective_category: str,
    hazardous_cats: list[str],
    guidance_store: DisposalGuidanceStore,
) -> str:
    if guidance_store.is_hazardous(effective_category):
        labels = [
            guidance_store.get_category_label(cat)
            for cat in (hazardous_cats or [effective_category])
        ]
        return (
            f"Hazardous item detected ({', '.join(labels)}). "
            "Do not mix with household wet or dry waste bins; "
            "use an authorized hazardous or e-waste drop-off."
        )

    if hazardous_cats:
        labels = [guidance_store.get_category_label(cat) for cat in hazardous_cats]
        return (
            "Caution: Possible hazardous material detected in top candidates "
            f"({', '.join(labels)}). "
            "Do not mix with household wet or dry waste bins if the item "
            "contains batteries, electronics, chemicals, or sharps."
        )

    return (
        "Caution: Potential hazardous material detected in top candidates. "
        "Do not mix with household wet or dry waste bins."
    )


def _clamp_confidence(value: float) -> float:
    return min(1.0, max(0.0, float(value)))


def create_app(
    classifier: Classifier | None = None,
    settings: Settings | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    resolved_settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        application.state.settings = resolved_settings
        store = get_guidance_store(application)

        if getattr(application.state, "classifier", None) is None:
            application.state.classifier = _create_default_classifier(resolved_settings)

        active_clf: Classifier = application.state.classifier
        logger.info(
            "Backend startup complete",
            extra={
                "event": "startup",
                "backend": active_clf.backend_name,
                "model_id": active_clf.model_id,
                "region": store.default_region,
            },
        )
        yield
        logger.info("Backend shutdown complete", extra={"event": "shutdown"})

    application = FastAPI(
        title=resolved_settings.app_name,
        version="1.0.0",
        lifespan=lifespan,
    )
    application.state.settings = resolved_settings
    application.state.guidance_store = None
    application.state.classifier = classifier
    application.state.classifier_load_lock = threading.Lock()

    application.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )

    @application.get("/health", response_model=HealthResponse)
    async def health() -> HealthResponse:
        store = get_guidance_store(application)
        clf = get_classifier(application)
        return HealthResponse(
            status="ok",
            model_loaded=clf.is_loaded(),
            active_backend=clf.backend_name,
            model_id=clf.model_id,
            default_region=store.default_region,
            supported_regions=store.supported_regions,
        )

    @application.get("/regions", response_model=RegionsResponse)
    async def regions() -> RegionsResponse:
        store = get_guidance_store(application)
        region_items = [RegionInfo(**item) for item in store.list_regions()]
        return RegionsResponse(
            default_region=store.default_region,
            regions=region_items,
        )

    @application.get("/categories", response_model=CategoriesResponse)
    async def categories(
        region: Annotated[str | None, Query()] = None,
    ) -> CategoriesResponse:
        store = get_guidance_store(application)
        requested_region = region.strip() if region and region.strip() else store.default_region
        try:
            canonical_region = store.resolve_region(requested_region)
            region_name = store.get_region_label(canonical_region)
            category_dicts = store.list_categories(canonical_region)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc

        items = [
            CategoryItem(
                category=item["category"],
                label=item["label"],
                is_hazardous=item["is_hazardous"],
                description=item["description"],
                examples=item["examples"],
                bin=BinInfo(**item["bin"]),
                steps=item["steps"],
                warning=item["warning"],
            )
            for item in category_dicts
        ]
        return CategoriesResponse(
            region=canonical_region,
            region_name=region_name,
            categories=items,
        )

    @application.post("/predict", response_model=PredictResponse)
    async def predict(
        file: Annotated[UploadFile, File(...)],
        region_form: Annotated[str | None, Form(alias="region")] = None,
        region_query: Annotated[str | None, Query(alias="region")] = None,
    ) -> PredictResponse:
        app_settings = get_settings(application)
        store = get_guidance_store(application)
        clf = get_classifier(application)

        candidate_region = (
            (region_form.strip() if region_form and region_form.strip() else None)
            or (region_query.strip() if region_query and region_query.strip() else None)
            or store.default_region
        )

        try:
            resolved_region = store.resolve_region(candidate_region)
            region_name = store.get_region_label(resolved_region)
        except ValueError as exc:
            await file.close()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc

        raw_bytes = await _read_upload_bytes(file, app_settings.max_image_bytes)

        try:
            clean_image = strip_exif_and_validate(
                raw_bytes,
                content_type=file.content_type,
                max_bytes=app_settings.max_image_bytes,
            )
        except ImageValidationError as exc:
            raise HTTPException(
                status_code=exc.status_code,
                detail=exc.message,
            ) from exc

        load_lock = _get_load_lock(application)
        result = await run_in_threadpool(_run_inference, clf, clean_image, load_lock)

        is_unsure = bool(result.is_unsure or result.category == "unsure")
        effective_category = "unsure" if is_unsure else result.category

        try:
            guidance = store.get_guidance(effective_category, resolved_region)
        except ValueError as exc:
            logger.error(
                "Classifier returned unrecognized canonical category",
                extra={"event": "predict_invalid_category", "category": effective_category},
            )
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Classifier returned an unsupported waste category.",
            ) from exc

        confidence = _clamp_confidence(result.confidence)
        category_label: str = guidance["label"]
        if is_unsure:
            message = "Unsure, please retake the photo"
        else:
            message = f"Detected {category_label} ({round(confidence * 100)}% confidence)."

        hazardous_cats = _collect_hazardous_categories(result, store)
        hazardous_warning = bool(
            result.hazardous_in_top3
            or hazardous_cats
            or store.is_hazardous(effective_category)
        )
        hazardous_caution_message = (
            _build_hazardous_caution_message(effective_category, hazardous_cats, store)
            if hazardous_warning
            else None
        )

        top_predictions = [
            TopPrediction(
                category=pred.category,
                category_label=store.get_category_label(pred.category),
                confidence=_clamp_confidence(pred.confidence),
                is_hazardous=store.is_hazardous(pred.category),
            )
            for pred in result.top_predictions[:3]
        ]

        inference_ms = max(0.0, round(float(result.inference_ms), 2))
        active_backend = result.backend or clf.backend_name
        active_model_id = result.model_id or clf.model_id

        logger.info(
            "Waste classification completed",
            extra={
                "event": "predict_completed",
                "category": effective_category,
                "region": resolved_region,
                "is_unsure": is_unsure,
                "hazardous_warning": hazardous_warning,
                "inference_ms": inference_ms,
                "backend": active_backend,
            },
        )

        return PredictResponse(
            category=effective_category,
            category_label=category_label,
            confidence=confidence,
            is_unsure=is_unsure,
            message=message,
            bin=BinInfo(**guidance["bin"]),
            steps=guidance["steps"],
            warning=guidance["warning"],
            hazardous_warning=hazardous_warning,
            hazardous_caution_message=hazardous_caution_message,
            hazardous_categories_in_top3=hazardous_cats,
            top_predictions=top_predictions,
            region=resolved_region,
            region_name=region_name,
            model=ModelMetadata(
                backend=active_backend,
                model_id=active_model_id,
                inference_ms=inference_ms,
            ),
            privacy=PrivacyInfo(
                exif_stripped=True,
                image_stored=False,
            ),
        )

    return application


app = create_app()

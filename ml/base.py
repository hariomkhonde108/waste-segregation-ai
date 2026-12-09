"""Core abstractions, taxonomy, and result builder for Waste Segregation AI classifiers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from PIL import Image

CANONICAL_CATEGORIES: tuple[str, ...] = (
    "plastic",
    "paper",
    "cardboard",
    "glass",
    "metal",
    "organic",
    "textile",
    "e-waste",
    "battery",
    "hazardous",
    "medical",
    "other",
    "unsure",
)

CANONICAL_CATEGORY_SET: frozenset[str] = frozenset(CANONICAL_CATEGORIES)
_CANONICAL_ORDER: dict[str, int] = {
    category: idx for idx, category in enumerate(CANONICAL_CATEGORIES)
}

HAZARDOUS_CATEGORIES: frozenset[str] = frozenset(
    {"battery", "e-waste", "hazardous", "medical"}
)


@dataclass(frozen=True)
class CategoryScore:
    """Confidence score for a canonical category alongside the model's raw label."""

    category: str
    confidence: float
    raw_label: str


@dataclass(frozen=True)
class ClassificationResult:
    """Normalized classification payload emitted by all classifier backends."""

    category: str
    confidence: float
    is_unsure: bool
    top_predictions: list[CategoryScore]
    raw_predictions: list[CategoryScore]
    hazardous_in_top3: bool
    hazardous_categories_detected: list[str]
    model_id: str
    backend: str
    inference_ms: float


def _coerce_raw_scores(
    raw_scores: Sequence[CategoryScore] | Mapping[str, float],
) -> list[CategoryScore]:
    if isinstance(raw_scores, Mapping):
        coerced = [
            CategoryScore(
                category=str(category),
                confidence=float(confidence),
                raw_label=str(category),
            )
            for category, confidence in raw_scores.items()
        ]
    else:
        coerced = [
            CategoryScore(
                category=str(score.category),
                confidence=float(score.confidence),
                raw_label=str(score.raw_label),
            )
            for score in raw_scores
        ]

    for score in coerced:
        if score.category not in CANONICAL_CATEGORY_SET:
            raise ValueError(
                f"Unknown canonical category {score.category!r}. "
                f"Expected one of {CANONICAL_CATEGORIES}."
            )

    coerced.sort(
        key=lambda item: (
            -item.confidence,
            _CANONICAL_ORDER.get(item.category, len(CANONICAL_CATEGORIES)),
            item.raw_label,
        )
    )
    return coerced


def build_classification_result(
    raw_scores: Sequence[CategoryScore] | Mapping[str, float],
    *,
    model_id: str,
    backend: str,
    inference_ms: float,
    confidence_threshold: float = 0.55,
    top_k: int = 3,
    hazardous_categories: Iterable[str] = HAZARDOUS_CATEGORIES,
    hazardous_min_confidence: float = 0.0,
) -> ClassificationResult:
    """Aggregate raw model scores into canonical predictions and apply safety gates."""
    raw_predictions = _coerce_raw_scores(raw_scores)

    aggregated_totals: dict[str, float] = {}
    best_raw_for_category: dict[str, tuple[float, str]] = {}
    for score in raw_predictions:
        clamped_raw = max(0.0, score.confidence)
        aggregated_totals[score.category] = (
            aggregated_totals.get(score.category, 0.0) + clamped_raw
        )
        previous = best_raw_for_category.get(score.category)
        if previous is None or clamped_raw > previous[0]:
            best_raw_for_category[score.category] = (clamped_raw, score.raw_label)

    canonical_scores = [
        CategoryScore(
            category=category,
            confidence=min(1.0, max(0.0, total_confidence)),
            raw_label=best_raw_for_category[category][1],
        )
        for category, total_confidence in aggregated_totals.items()
    ]
    canonical_scores.sort(
        key=lambda item: (
            -item.confidence,
            _CANONICAL_ORDER.get(item.category, len(CANONICAL_CATEGORIES)),
        )
    )

    k = max(1, int(top_k))
    top_predictions = canonical_scores[:k]

    hazardous_set = frozenset(hazardous_categories)
    hazardous_categories_detected = [
        pred.category
        for pred in top_predictions[:3]
        if pred.category in hazardous_set and pred.confidence >= hazardous_min_confidence
    ]
    hazardous_in_top3 = len(hazardous_categories_detected) > 0

    if not top_predictions:
        final_category = "unsure"
        final_confidence = 0.0
        is_unsure = True
    else:
        top1 = top_predictions[0]
        final_confidence = top1.confidence
        if final_confidence < confidence_threshold or top1.category == "unsure":
            final_category = "unsure"
            is_unsure = True
        else:
            final_category = top1.category
            is_unsure = False

    return ClassificationResult(
        category=final_category,
        confidence=final_confidence,
        is_unsure=is_unsure,
        top_predictions=top_predictions,
        raw_predictions=raw_predictions,
        hazardous_in_top3=hazardous_in_top3,
        hazardous_categories_detected=hazardous_categories_detected,
        model_id=model_id,
        backend=backend,
        inference_ms=float(inference_ms),
    )


class Classifier(ABC):
    """Pluggable interface for all waste classification backends."""

    backend_name: str
    model_id: str

    @abstractmethod
    def load(self) -> None:
        """Load model weights and preprocessors into memory."""

    @abstractmethod
    def is_loaded(self) -> bool:
        """Return True if the classifier is loaded and ready for inference."""

    @abstractmethod
    def classify(self, image: Image.Image) -> ClassificationResult:
        """Classify a sanitized RGB PIL image into the canonical waste taxonomy."""

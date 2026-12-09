"""Hybrid classifier combining fine-tuned SigLIP2 with zero-shot CLIP arbitration."""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from PIL import Image

from ml.base import (
    CANONICAL_CATEGORIES,
    HAZARDOUS_CATEGORIES,
    CategoryScore,
    ClassificationResult,
    Classifier,
    build_classification_result,
)
from ml.clip_zeroshot import CLIPZeroShotClassifier
from ml.hf_waste import HFWasteClassifier

DEFAULT_SPECIALIZED_CATEGORIES: tuple[str, ...] = ("e-waste", "hazardous", "medical")


def _aggregate_canonical_probs(raw_predictions: Sequence[CategoryScore]) -> dict[str, float]:
    totals: dict[str, float] = {category: 0.0 for category in CANONICAL_CATEGORIES}
    for score in raw_predictions:
        totals[score.category] = totals.get(score.category, 0.0) + max(0.0, score.confidence)
    mass = sum(totals.values())
    if mass > 0.0:
        return {category: value / mass for category, value in totals.items()}
    return totals


def _best_raw_labels(raw_predictions: Sequence[CategoryScore]) -> dict[str, str]:
    best: dict[str, tuple[float, str]] = {}
    for score in raw_predictions:
        prev = best.get(score.category)
        if prev is None or score.confidence > prev[0]:
            best[score.category] = (score.confidence, score.raw_label)
    return {category: label for category, (_, label) in best.items()}


class HybridWasteClassifier(Classifier):
    """Combines HFWasteClassifier (10 household classes) with CLIPZeroShotClassifier."""

    backend_name: str = "hybrid"

    def __init__(
        self,
        hf_classifier: HFWasteClassifier | None = None,
        clip_classifier: CLIPZeroShotClassifier | None = None,
        *,
        hf_weight: float = 0.35,
        clip_weight: float = 0.65,
        unsure_override_threshold: float = 0.55,
        specialized_override_threshold: float = 0.45,
        specialized_categories: Iterable[str] = DEFAULT_SPECIALIZED_CATEGORIES,
        confidence_threshold: float = 0.55,
        top_k: int = 3,
        hazardous_categories: Iterable[str] = HAZARDOUS_CATEGORIES,
        hazardous_min_confidence: float = 0.0,
    ) -> None:
        self.hf_classifier = hf_classifier or HFWasteClassifier(
            confidence_threshold=confidence_threshold,
            top_k=top_k,
            hazardous_categories=hazardous_categories,
            hazardous_min_confidence=hazardous_min_confidence,
        )
        self.clip_classifier = clip_classifier or CLIPZeroShotClassifier(
            confidence_threshold=confidence_threshold,
            top_k=top_k,
            hazardous_categories=hazardous_categories,
            hazardous_min_confidence=hazardous_min_confidence,
        )
        self.model_id = f"{self.hf_classifier.model_id}+{self.clip_classifier.model_id}"

        if hf_weight < 0.0 or clip_weight < 0.0 or (hf_weight + clip_weight) <= 0.0:
            raise ValueError("hf_weight and clip_weight must be non-negative with positive sum.")

        self.hf_weight = float(hf_weight)
        self.clip_weight = float(clip_weight)
        self.unsure_override_threshold = float(unsure_override_threshold)
        self.specialized_override_threshold = float(specialized_override_threshold)
        self.specialized_categories = tuple(specialized_categories)
        self.confidence_threshold = float(confidence_threshold)
        self.top_k = int(top_k)
        self.hazardous_categories = frozenset(hazardous_categories)
        self.hazardous_min_confidence = float(hazardous_min_confidence)

    def load(self) -> None:
        """Load both underlying HF SigLIP2 and CLIP models."""
        self.hf_classifier.load()
        self.clip_classifier.load()

    def is_loaded(self) -> bool:
        """Return True when both underlying models are loaded."""
        return self.hf_classifier.is_loaded() and self.clip_classifier.is_loaded()

    def classify(self, image: Image.Image) -> ClassificationResult:
        """Run CLIP + HF SigLIP2 and arbitrate specialized/non-waste classes cleanly."""
        if not self.is_loaded():
            self.load()

        rgb_image = image if image.mode == "RGB" else image.convert("RGB")
        clip_result = self.clip_classifier.classify(rgb_image)
        hf_result = self.hf_classifier.classify(rgb_image)

        clip_probs = _aggregate_canonical_probs(clip_result.raw_predictions)
        hf_probs = _aggregate_canonical_probs(hf_result.raw_predictions)

        clip_labels = _best_raw_labels(clip_result.raw_predictions)
        hf_labels = _best_raw_labels(hf_result.raw_predictions)

        clip_unsure = clip_probs.get("unsure", 0.0)
        best_specialized = max(
            (clip_probs.get(cat, 0.0) for cat in self.specialized_categories),
            default=0.0,
        )

        # Preserve CLIP directly when it detects non-waste or HF-absent specialized items,
        # preventing HF's 10-class head from diluting safety/OOD predictions.
        if (
            clip_unsure >= self.unsure_override_threshold
            or best_specialized >= self.specialized_override_threshold
        ):
            combined_probs = clip_probs
            source_tag = "clip_override"
        else:
            weight_sum = self.hf_weight + self.clip_weight
            w_hf = self.hf_weight / weight_sum
            w_clip = self.clip_weight / weight_sum
            raw_blend = {
                cat: w_hf * hf_probs.get(cat, 0.0) + w_clip * clip_probs.get(cat, 0.0)
                for cat in CANONICAL_CATEGORIES
            }
            blend_mass = sum(raw_blend.values())
            combined_probs = (
                {cat: val / blend_mass for cat, val in raw_blend.items()}
                if blend_mass > 0.0
                else raw_blend
            )
            source_tag = "blended"

        raw_scores: list[CategoryScore] = []
        for cat in CANONICAL_CATEGORIES:
            if source_tag == "clip_override":
                raw_lbl = f"clip:{clip_labels.get(cat, cat)}"
            else:
                hf_lbl = hf_labels.get(cat)
                clip_lbl = clip_labels.get(cat)
                if hf_lbl and clip_lbl:
                    raw_lbl = f"hf:{hf_lbl} | clip:{clip_lbl}"
                else:
                    raw_lbl = f"clip:{clip_lbl or cat}"
            raw_scores.append(
                CategoryScore(
                    category=cat,
                    confidence=combined_probs.get(cat, 0.0),
                    raw_label=raw_lbl,
                )
            )

        return build_classification_result(
            raw_scores,
            model_id=self.model_id,
            backend=self.backend_name,
            inference_ms=clip_result.inference_ms + hf_result.inference_ms,
            confidence_threshold=self.confidence_threshold,
            top_k=self.top_k,
            hazardous_categories=self.hazardous_categories,
            hazardous_min_confidence=self.hazardous_min_confidence,
        )

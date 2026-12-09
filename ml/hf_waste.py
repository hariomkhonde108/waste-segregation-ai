"""Hugging Face fine-tuned SigLIP2 waste classifier backend."""

from __future__ import annotations

import threading
import time
from collections.abc import Iterable, Mapping
from typing import Any

import torch
from PIL import Image
from transformers import AutoImageProcessor, AutoModelForImageClassification

from ml.base import (
    CANONICAL_CATEGORY_SET,
    HAZARDOUS_CATEGORIES,
    CategoryScore,
    ClassificationResult,
    Classifier,
    build_classification_result,
)

DEFAULT_HF_MODEL_ID = "prithivMLmods/Augmented-Waste-Classifier-SigLIP2"

DEFAULT_HF_LABEL_MAP: dict[str, str] = {
    "Battery": "battery",
    "Biological": "organic",
    "Cardboard": "cardboard",
    "Clothes": "textile",
    "Glass": "glass",
    "Metal": "metal",
    "Paper": "paper",
    "Plastic": "plastic",
    "Shoes": "textile",
    "Trash": "other",
}


def _load_pretrained(loader_cls: Any, model_id: str, local_files_only: bool | None) -> Any:
    """Prefer cached weights first to avoid network timeouts when offline."""
    if local_files_only is not None:
        try:
            return loader_cls.from_pretrained(model_id, local_files_only=local_files_only)
        except TypeError:
            return loader_cls.from_pretrained(model_id)

    try:
        return loader_cls.from_pretrained(model_id, local_files_only=True)
    except TypeError:
        return loader_cls.from_pretrained(model_id)
    except (OSError, ValueError):
        return loader_cls.from_pretrained(model_id, local_files_only=False)


class HFWasteClassifier(Classifier):
    """Classifier backed by prithivMLmods/Augmented-Waste-Classifier-SigLIP2."""

    backend_name: str = "hf_waste"

    def __init__(
        self,
        model_id: str = DEFAULT_HF_MODEL_ID,
        *,
        label_map: Mapping[str, str] | None = None,
        confidence_threshold: float = 0.55,
        top_k: int = 3,
        hazardous_categories: Iterable[str] = HAZARDOUS_CATEGORIES,
        hazardous_min_confidence: float = 0.0,
        local_files_only: bool | None = None,
        device: str | None = None,
    ) -> None:
        self.model_id = model_id
        merged_map = dict(DEFAULT_HF_LABEL_MAP)
        if label_map:
            merged_map.update({str(k): str(v) for k, v in label_map.items()})

        for raw_lbl, canonical in merged_map.items():
            if canonical not in CANONICAL_CATEGORY_SET:
                raise ValueError(
                    f"Invalid canonical mapping {raw_lbl!r} -> {canonical!r} in hf_waste label_map."
                )

        self._label_map = merged_map
        self._lower_label_map = {k.strip().lower(): v for k, v in merged_map.items()}
        self.confidence_threshold = float(confidence_threshold)
        self.top_k = int(top_k)
        self.hazardous_categories = frozenset(hazardous_categories)
        self.hazardous_min_confidence = float(hazardous_min_confidence)
        self.local_files_only = local_files_only
        self.device = device or "cpu"

        self._lock = threading.Lock()
        self._processor: Any = None
        self._model: Any = None

    def load(self) -> None:
        """Load image processor and SigLIP2 classification weights."""
        if self.is_loaded():
            return
        with self._lock:
            if self.is_loaded():
                return
            processor = _load_pretrained(
                AutoImageProcessor, self.model_id, self.local_files_only
            )
            model = _load_pretrained(
                AutoModelForImageClassification, self.model_id, self.local_files_only
            )
            if hasattr(model, "to"):
                model.to(self.device)
            if hasattr(model, "eval"):
                model.eval()
            self._processor = processor
            self._model = model

    def is_loaded(self) -> bool:
        """Return True when processor and model are initialized."""
        return self._processor is not None and self._model is not None

    def _map_raw_label(self, raw_label: str) -> str:
        if raw_label in self._label_map:
            return self._label_map[raw_label]
        normalized = raw_label.strip().lower()
        if normalized in self._lower_label_map:
            return self._lower_label_map[normalized]
        if normalized in CANONICAL_CATEGORY_SET:
            return normalized
        return "other"

    def classify(self, image: Image.Image) -> ClassificationResult:
        """Classify a PIL image using the fine-tuned 10-class SigLIP2 model."""
        if not self.is_loaded():
            self.load()

        rgb_image = image if image.mode == "RGB" else image.convert("RGB")
        start = time.perf_counter()

        inputs = self._processor(images=rgb_image, return_tensors="pt")
        if self.device != "cpu" and hasattr(inputs, "to"):
            inputs = inputs.to(self.device)

        with torch.no_grad():
            outputs = self._model(**inputs)
            logits = outputs.logits
            probs = torch.softmax(logits, dim=-1)[0].detach().cpu().tolist()

        elapsed_ms = (time.perf_counter() - start) * 1000.0
        id2label: Mapping[int | str, str] = getattr(
            getattr(self._model, "config", None), "id2label", {}
        )

        raw_scores: list[CategoryScore] = []
        for idx, prob in enumerate(probs):
            raw_label = str(id2label.get(idx, id2label.get(str(idx), f"class_{idx}")))
            canonical = self._map_raw_label(raw_label)
            raw_scores.append(
                CategoryScore(
                    category=canonical,
                    confidence=float(prob),
                    raw_label=raw_label,
                )
            )

        return build_classification_result(
            raw_scores,
            model_id=self.model_id,
            backend=self.backend_name,
            inference_ms=elapsed_ms,
            confidence_threshold=self.confidence_threshold,
            top_k=self.top_k,
            hazardous_categories=self.hazardous_categories,
            hazardous_min_confidence=self.hazardous_min_confidence,
        )

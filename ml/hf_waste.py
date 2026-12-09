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


def _load_pretrained(
    loader_cls: Any,
    model_id: str,
    local_files_only: bool | None,
    **extra_kwargs: Any,
) -> Any:
    """Prefer cached weights first to avoid network timeouts when offline."""
    def _call(local: bool | None) -> Any:
        kwargs = dict(extra_kwargs)
        if local is not None:
            kwargs["local_files_only"] = local
        try:
            return loader_cls.from_pretrained(model_id, **kwargs)
        except TypeError:
            # Fallback for unit-test stubs or older loader signatures without extra kwargs.
            if local is not None:
                try:
                    return loader_cls.from_pretrained(model_id, local_files_only=local)
                except TypeError:
                    return loader_cls.from_pretrained(model_id)
            return loader_cls.from_pretrained(model_id)

    if local_files_only is not None:
        return _call(local_files_only)

    try:
        return _call(True)
    except (OSError, ValueError):
        return _call(False)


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
        low_memory: bool = False,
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
        self.low_memory = bool(low_memory)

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
            if self.low_memory:
                torch.set_num_threads(1)
            processor = _load_pretrained(
                AutoImageProcessor, self.model_id, self.local_files_only
            )
            load_kwargs: dict[str, Any] = {}
            if self.low_memory:
                load_kwargs = {"dtype": torch.bfloat16, "low_cpu_mem_usage": True}
            model = _load_pretrained(
                AutoModelForImageClassification,
                self.model_id,
                self.local_files_only,
                **load_kwargs,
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
        model_dtype = getattr(self._model, "dtype", None)
        if (
            isinstance(model_dtype, torch.dtype)
            and "pixel_values" in inputs
            and isinstance(inputs["pixel_values"], torch.Tensor)
            and inputs["pixel_values"].is_floating_point()
        ):
            inputs["pixel_values"] = inputs["pixel_values"].to(dtype=model_dtype)

        with torch.no_grad():
            outputs = self._model(**inputs)
            logits = outputs.logits.float()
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

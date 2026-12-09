"""Zero-shot CLIP classifier with precomputed normalized text embeddings."""

from __future__ import annotations

import gc
import threading
import time
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

import torch
from PIL import Image
from transformers import CLIPModel, CLIPProcessor

from ml.base import (
    CANONICAL_CATEGORY_SET,
    HAZARDOUS_CATEGORIES,
    CategoryScore,
    ClassificationResult,
    Classifier,
    build_classification_result,
)
from ml.hf_waste import _load_pretrained

DEFAULT_CLIP_MODEL_ID = "openai/clip-vit-base-patch32"

DEFAULT_CLIP_PROMPTS: dict[str, list[str]] = {
    "plastic": [
        "a photo of a plastic bottle or plastic jug",
        "a photo of plastic packaging, plastic wrapper, or disposable plastic container",
    ],
    "paper": [
        "a photo of clean office paper, printed sheets, or envelopes",
        "a photo of a newspaper, magazine, notebook, or paper bag",
    ],
    "cardboard": [
        "a photo of a brown corrugated cardboard shipping box",
        "a photo of a flattened cardboard carton or cereal box",
    ],
    "glass": [
        "a photo of a glass beverage bottle or wine bottle",
        "a photo of an empty glass food jar or mason jar",
    ],
    "metal": [
        "a photo of an aluminum soda drink can or tin food can",
        "a photo of crumpled aluminum foil or metal bottle caps",
    ],
    "organic": [
        "a photo of banana peels, apple cores, fruit scraps, or vegetable peels",
        "a photo of leftover food scraps, coffee grounds, or garden leaves",
    ],
    "textile": [
        "a photo of discarded clothes, t-shirt, jeans, or cloth fabric",
        "a photo of old shoes, sneakers, bedsheets, or towels",
    ],
    "e-waste": [
        "a photo of a cracked smartphone, old laptop, or electronic gadget",
        "a photo of tangled USB cables, power charger, circuit board, or headphones",
    ],
    "battery": [
        "a photo of AA or AAA alkaline batteries or button cell batteries",
        "a photo of a lithium-ion battery pack, laptop battery, or power bank",
    ],
    "hazardous": [
        "a photo of a spiral CFL compact fluorescent light bulb or fluorescent tube",
        "a photo of a metal paint can, leftover house paint, or paint thinner",
        "a photo of a household chemical bottle, bleach, pesticide, or aerosol spray can",
    ],
    "medical": [
        "a photo of a disposable medical syringe, needle, or lancet",
        "a photo of medicine blister pill packs, bandages, or medical gauze",
    ],
    "other": [
        "a photo of a broken ceramic mug, porcelain plate, or pottery shard",
        "a photo of styrofoam foam packaging or a foil chip snack bag",
    ],
    "unsure": [
        "a photo of a person, human face, or selfie portrait",
        "a photo of a scenic outdoor landscape, mountains, sky, trees, or building",
        "a blurry, pitch dark, or blank out-of-focus photo with no clear object",
    ],
}


def _extract_feature_tensor(features: Any) -> torch.Tensor:
    """Handle both transformers 4.x Tensor outputs and 5.x BaseModelOutputWithPooling."""
    if isinstance(features, torch.Tensor):
        return features
    pooler_output = getattr(features, "pooler_output", None)
    if isinstance(pooler_output, torch.Tensor):
        return pooler_output
    image_embeds = getattr(features, "image_embeds", None)
    if isinstance(image_embeds, torch.Tensor):
        return image_embeds
    text_embeds = getattr(features, "text_embeds", None)
    if isinstance(text_embeds, torch.Tensor):
        return text_embeds
    raise TypeError(f"Unsupported CLIP feature output type: {type(features)!r}")


class CLIPZeroShotClassifier(Classifier):
    """Zero-shot CLIP classifier covering all 13 canonical categories including non-waste."""

    backend_name: str = "clip_zeroshot"

    def __init__(
        self,
        model_id: str = DEFAULT_CLIP_MODEL_ID,
        *,
        prompts: Mapping[str, Sequence[str]] | None = None,
        temperature_scale: float = 1.0,
        confidence_threshold: float = 0.55,
        top_k: int = 3,
        hazardous_categories: Iterable[str] = HAZARDOUS_CATEGORIES,
        hazardous_min_confidence: float = 0.0,
        local_files_only: bool | None = None,
        device: str | None = None,
        low_memory: bool = False,
    ) -> None:
        self.model_id = model_id
        source_prompts = prompts if prompts is not None else DEFAULT_CLIP_PROMPTS
        validated_prompts: dict[str, list[str]] = {}
        for category, prompt_list in source_prompts.items():
            if category not in CANONICAL_CATEGORY_SET:
                raise ValueError(f"Unknown canonical category {category!r} in CLIP prompts.")
            cleaned = [str(p).strip() for p in prompt_list if str(p).strip()]
            if not cleaned:
                raise ValueError(f"Category {category!r} must have at least one non-empty prompt.")
            validated_prompts[category] = cleaned

        if not validated_prompts:
            raise ValueError("CLIP prompts mapping must not be empty.")
        if temperature_scale <= 0.0:
            raise ValueError("temperature_scale must be positive.")

        self._prompts = validated_prompts
        self.temperature_scale = float(temperature_scale)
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
        self._prompt_texts: list[str] = []
        self._prompt_categories: list[str] = []
        self._text_features: torch.Tensor | None = None
        self._logit_scale: float = 100.0

    def load(self) -> None:
        """Load CLIP weights and precompute L2-normalized text embeddings once."""
        if self.is_loaded():
            return
        with self._lock:
            if self.is_loaded():
                return

            if self.low_memory:
                torch.set_num_threads(1)

            processor = _load_pretrained(CLIPProcessor, self.model_id, self.local_files_only)
            load_kwargs: dict[str, Any] = {}
            if self.low_memory:
                load_kwargs = {"dtype": torch.bfloat16, "low_cpu_mem_usage": True}
            model = _load_pretrained(
                CLIPModel, self.model_id, self.local_files_only, **load_kwargs
            )
            if hasattr(model, "to"):
                model.to(self.device)
            if hasattr(model, "eval"):
                model.eval()

            prompt_texts: list[str] = []
            prompt_categories: list[str] = []
            for category, prompt_list in self._prompts.items():
                for prompt in prompt_list:
                    prompt_texts.append(prompt)
                    prompt_categories.append(category)

            text_inputs = processor(text=prompt_texts, return_tensors="pt", padding=True)
            if self.device != "cpu" and hasattr(text_inputs, "to"):
                text_inputs = text_inputs.to(self.device)

            with torch.no_grad():
                raw_text_features = _extract_feature_tensor(
                    model.get_text_features(**text_inputs)
                ).float()
                text_features = raw_text_features / raw_text_features.norm(
                    p=2, dim=-1, keepdim=True
                ).clamp(min=1e-12)

            logit_scale = 100.0
            if hasattr(model, "logit_scale") and isinstance(model.logit_scale, torch.Tensor):
                logit_scale = float(model.logit_scale.exp().detach().cpu().item())

            if self.low_memory:
                # Text encoder is no longer needed once prompt embeddings are cached.
                for attr in ("text_model", "text_projection"):
                    if hasattr(model, attr):
                        delattr(model, attr)
                gc.collect()

            self._processor = processor
            self._model = model
            self._prompt_texts = prompt_texts
            self._prompt_categories = prompt_categories
            self._text_features = text_features
            self._logit_scale = logit_scale

    def is_loaded(self) -> bool:
        """Return True when CLIP model and cached text embeddings are ready."""
        return (
            self._processor is not None
            and self._model is not None
            and self._text_features is not None
        )

    def classify(self, image: Image.Image) -> ClassificationResult:
        """Encode image once and score against precomputed normalized text embeddings."""
        if not self.is_loaded():
            self.load()

        rgb_image = image if image.mode == "RGB" else image.convert("RGB")
        start = time.perf_counter()

        image_inputs = self._processor(images=rgb_image, return_tensors="pt")
        if self.device != "cpu" and hasattr(image_inputs, "to"):
            image_inputs = image_inputs.to(self.device)
        model_dtype = getattr(self._model, "dtype", None)
        if (
            isinstance(model_dtype, torch.dtype)
            and "pixel_values" in image_inputs
            and isinstance(image_inputs["pixel_values"], torch.Tensor)
            and image_inputs["pixel_values"].is_floating_point()
        ):
            image_inputs["pixel_values"] = image_inputs["pixel_values"].to(dtype=model_dtype)

        with torch.no_grad():
            raw_image_features = _extract_feature_tensor(
                self._model.get_image_features(**image_inputs)
            ).float()
            image_features = raw_image_features / raw_image_features.norm(
                p=2, dim=-1, keepdim=True
            ).clamp(min=1e-12)
            assert self._text_features is not None
            similarity_logits = (image_features @ self._text_features.T)[0] * (
                self._logit_scale * self.temperature_scale
            )
            probs = torch.softmax(similarity_logits, dim=-1).detach().cpu().tolist()

        elapsed_ms = (time.perf_counter() - start) * 1000.0

        raw_scores = [
            CategoryScore(
                category=category,
                confidence=float(prob),
                raw_label=prompt,
            )
            for category, prompt, prob in zip(
                self._prompt_categories, self._prompt_texts, probs, strict=True
            )
        ]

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

"""Config loader and pluggable classifier factory for Waste Segregation AI."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

from ml.base import HAZARDOUS_CATEGORIES, Classifier

DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent / "config.yaml"
SUPPORTED_BACKENDS = ("hf_waste", "clip_zeroshot", "hybrid")


def _parse_optional_bool(value: str | None) -> bool | None:
    if value is None or not value.strip():
        return None
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"Invalid boolean environment value: {value!r}")


def load_ml_config(config_path: str | Path | None = None) -> dict[str, Any]:
    """Load ML pipeline configuration from YAML file (or ML_CONFIG_PATH env var)."""
    resolved_path = Path(
        config_path or os.environ.get("ML_CONFIG_PATH") or DEFAULT_CONFIG_PATH
    )
    if not resolved_path.is_file():
        raise FileNotFoundError(f"ML config file not found: {resolved_path}")

    with resolved_path.open("r", encoding="utf-8") as handle:
        loaded = yaml.safe_load(handle)

    if not isinstance(loaded, dict):
        raise ValueError(f"ML config at {resolved_path} must deserialize to a mapping.")
    return loaded


def _build_hf_classifier(
    config: dict[str, Any],
    *,
    confidence_threshold: float,
    top_k: int,
    hazardous_categories: list[str],
    hazardous_min_confidence: float,
    local_files_only: bool | None,
    device: str | None,
    low_memory: bool,
) -> Classifier:
    from ml.hf_waste import DEFAULT_HF_MODEL_ID, HFWasteClassifier

    hf_cfg = config.get("hf_waste") or {}
    return HFWasteClassifier(
        model_id=str(hf_cfg.get("model_id", DEFAULT_HF_MODEL_ID)),
        label_map=hf_cfg.get("label_map"),
        confidence_threshold=confidence_threshold,
        top_k=top_k,
        hazardous_categories=hazardous_categories,
        hazardous_min_confidence=hazardous_min_confidence,
        local_files_only=local_files_only,
        device=device,
        low_memory=low_memory,
    )


def _build_clip_classifier(
    config: dict[str, Any],
    *,
    confidence_threshold: float,
    top_k: int,
    hazardous_categories: list[str],
    hazardous_min_confidence: float,
    local_files_only: bool | None,
    device: str | None,
    low_memory: bool,
) -> Classifier:
    from ml.clip_zeroshot import DEFAULT_CLIP_MODEL_ID, CLIPZeroShotClassifier

    clip_cfg = config.get("clip_zeroshot") or {}
    return CLIPZeroShotClassifier(
        model_id=str(clip_cfg.get("model_id", DEFAULT_CLIP_MODEL_ID)),
        prompts=clip_cfg.get("prompts"),
        temperature_scale=float(clip_cfg.get("temperature_scale", 1.0)),
        confidence_threshold=confidence_threshold,
        top_k=top_k,
        hazardous_categories=hazardous_categories,
        hazardous_min_confidence=hazardous_min_confidence,
        local_files_only=local_files_only,
        device=device,
        low_memory=low_memory,
    )


def create_classifier(
    backend_override: str | None = None,
    config_path: str | Path | None = None,
    lazy: bool = False,
) -> Classifier:
    """Instantiate (and optionally load) the configured waste classification backend."""
    config = load_ml_config(config_path)

    raw_backend = (
        backend_override
        or os.environ.get("ML_BACKEND")
        or config.get("active_backend")
        or "hybrid"
    )
    backend = str(raw_backend).strip().lower()
    if backend not in SUPPORTED_BACKENDS:
        raise ValueError(
            f"Unsupported ML backend {backend!r}. Expected one of {SUPPORTED_BACKENDS}."
        )

    env_threshold = os.environ.get("ML_CONFIDENCE_THRESHOLD")
    confidence_threshold = (
        float(env_threshold)
        if env_threshold is not None and env_threshold.strip()
        else float(config.get("confidence_threshold", 0.55))
    )
    top_k = int(config.get("top_k", 3))
    hazardous_categories = [
        str(cat) for cat in config.get("hazardous_categories", sorted(HAZARDOUS_CATEGORIES))
    ]
    hazardous_min_confidence = float(config.get("hazardous_min_confidence", 0.01))
    local_files_only = _parse_optional_bool(os.environ.get("ML_LOCAL_FILES_ONLY"))
    device = os.environ.get("ML_DEVICE") or config.get("device")
    env_low_mem = _parse_optional_bool(os.environ.get("ML_LOW_MEMORY"))
    low_memory = bool(env_low_mem if env_low_mem is not None else config.get("low_memory", False))

    if backend == "hf_waste":
        classifier = _build_hf_classifier(
            config,
            confidence_threshold=confidence_threshold,
            top_k=top_k,
            hazardous_categories=hazardous_categories,
            hazardous_min_confidence=hazardous_min_confidence,
            local_files_only=local_files_only,
            device=device,
            low_memory=low_memory,
        )
    elif backend == "clip_zeroshot":
        classifier = _build_clip_classifier(
            config,
            confidence_threshold=confidence_threshold,
            top_k=top_k,
            hazardous_categories=hazardous_categories,
            hazardous_min_confidence=hazardous_min_confidence,
            local_files_only=local_files_only,
            device=device,
            low_memory=low_memory,
        )
    else:
        from ml.clip_zeroshot import CLIPZeroShotClassifier
        from ml.hf_waste import HFWasteClassifier
        from ml.hybrid import DEFAULT_SPECIALIZED_CATEGORIES, HybridWasteClassifier

        hf_classifier = _build_hf_classifier(
            config,
            confidence_threshold=confidence_threshold,
            top_k=top_k,
            hazardous_categories=hazardous_categories,
            hazardous_min_confidence=hazardous_min_confidence,
            local_files_only=local_files_only,
            device=device,
            low_memory=low_memory,
        )
        clip_classifier = _build_clip_classifier(
            config,
            confidence_threshold=confidence_threshold,
            top_k=top_k,
            hazardous_categories=hazardous_categories,
            hazardous_min_confidence=hazardous_min_confidence,
            local_files_only=local_files_only,
            device=device,
            low_memory=low_memory,
        )
        assert isinstance(hf_classifier, HFWasteClassifier)
        assert isinstance(clip_classifier, CLIPZeroShotClassifier)
        hybrid_cfg = config.get("hybrid") or {}
        classifier = HybridWasteClassifier(
            hf_classifier=hf_classifier,
            clip_classifier=clip_classifier,
            hf_weight=float(hybrid_cfg.get("hf_weight", 0.35)),
            clip_weight=float(hybrid_cfg.get("clip_weight", 0.65)),
            unsure_override_threshold=float(
                hybrid_cfg.get("unsure_override_threshold", 0.55)
            ),
            specialized_override_threshold=float(
                hybrid_cfg.get("specialized_override_threshold", 0.45)
            ),
            specialized_categories=hybrid_cfg.get(
                "specialized_categories", DEFAULT_SPECIALIZED_CATEGORIES
            ),
            confidence_threshold=confidence_threshold,
            top_k=top_k,
            hazardous_categories=hazardous_categories,
            hazardous_min_confidence=hazardous_min_confidence,
        )

    if not lazy:
        classifier.load()

    return classifier

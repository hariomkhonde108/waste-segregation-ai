"""Deterministic YAML-backed disposal guidance store (zero runtime LLM calls)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from ml.base import CANONICAL_CATEGORIES, CANONICAL_CATEGORY_SET

DEFAULT_GUIDANCE_YAML_PATH: Path = (
    Path(__file__).resolve().parent.parent / "knowledge" / "disposal_guidance.yaml"
)
_HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _require_mapping(value: Any, field_name: str) -> dict[str, Any]:
    if value is None:
        raise ValueError(f"Missing required mapping for '{field_name}'.")
    if not isinstance(value, dict):
        raise TypeError(f"Expected mapping for '{field_name}'.")
    return value


def _require_non_empty_str(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Expected non-empty string for '{field_name}'.")
    return value.strip()


def _require_str_list(value: Any, field_name: str, *, allow_empty: bool = False) -> list[str]:
    if value is None:
        raise ValueError(f"Missing required list for '{field_name}'.")
    if not isinstance(value, list):
        raise TypeError(f"Expected list of strings for '{field_name}'.")
    items: list[str] = []
    for idx, item in enumerate(value):
        items.append(_require_non_empty_str(item, f"{field_name}[{idx}]"))
    if not allow_empty and not items:
        raise ValueError(f"Expected at least one item in '{field_name}'.")
    return items


class DisposalGuidanceStore:
    """In-memory deterministic lookup store validated from knowledge/disposal_guidance.yaml."""

    def __init__(
        self,
        yaml_path: str | Path | None = None,
        default_region_override: str | None = None,
    ) -> None:
        resolved_path = Path(yaml_path) if yaml_path is not None else DEFAULT_GUIDANCE_YAML_PATH
        if not resolved_path.is_file():
            raise FileNotFoundError(f"Disposal guidance YAML not found: {resolved_path}")

        raw_text = resolved_path.read_text(encoding="utf-8")
        payload = _require_mapping(yaml.safe_load(raw_text), "root")

        self._categories = self._validate_categories(payload.get("categories"))
        self._regions = self._validate_regions(payload.get("regions"), self._categories)

        raw_default = (
            default_region_override.strip()
            if isinstance(default_region_override, str) and default_region_override.strip()
            else payload.get("default_region")
        )
        default_key = _require_non_empty_str(raw_default, "default_region").lower()
        if default_key not in self._regions:
            raise ValueError(
                f"Default region {default_key!r} is not defined in regions: "
                f"{list(self._regions.keys())}."
            )
        self._default_region = default_key

    @staticmethod
    def _validate_categories(raw_categories: Any) -> dict[str, dict[str, Any]]:
        categories_map = _require_mapping(raw_categories, "categories")

        normalized_keys = {str(key).strip().lower(): value for key, value in categories_map.items()}
        missing = sorted(CANONICAL_CATEGORY_SET - normalized_keys.keys())
        extra = sorted(normalized_keys.keys() - CANONICAL_CATEGORY_SET)
        if missing or extra:
            raise ValueError(
                "Guidance YAML 'categories' must match canonical taxonomy exactly. "
                f"Missing: {missing}, unexpected: {extra}."
            )

        validated: dict[str, dict[str, Any]] = {}
        for category in CANONICAL_CATEGORIES:
            entry = _require_mapping(normalized_keys[category], f"categories.{category}")
            is_hazardous = entry.get("is_hazardous")
            if is_hazardous is None:
                raise ValueError(
                    f"Missing required boolean for 'categories.{category}.is_hazardous'."
                )
            if not isinstance(is_hazardous, bool):
                raise TypeError(f"Category '{category}.is_hazardous' must be a boolean.")
            validated[category] = {
                "label": _require_non_empty_str(entry.get("label"), f"categories.{category}.label"),
                "is_hazardous": is_hazardous,
                "description": _require_non_empty_str(
                    entry.get("description"),
                    f"categories.{category}.description",
                ),
                "examples": _require_str_list(
                    entry.get("examples"),
                    f"categories.{category}.examples",
                ),
            }
        return validated

    @staticmethod
    def _validate_regions(
        raw_regions: Any,
        categories_meta: dict[str, dict[str, Any]],
    ) -> dict[str, dict[str, Any]]:
        regions_map = _require_mapping(raw_regions, "regions")
        if not regions_map:
            raise ValueError("Guidance YAML 'regions' must be non-empty.")

        validated_regions: dict[str, dict[str, Any]] = {}
        for raw_region_id, raw_region_entry in regions_map.items():
            region_id = _require_non_empty_str(str(raw_region_id), "region_id").lower()
            if region_id in validated_regions:
                raise ValueError(f"Duplicate region identifier after normalization: {region_id!r}.")
            region_entry = _require_mapping(raw_region_entry, f"regions.{region_id}")
            region_cats = _require_mapping(
                region_entry.get("categories"),
                f"regions.{region_id}.categories",
            )

            normalized_cats = {
                str(key).strip().lower(): value for key, value in region_cats.items()
            }
            missing = sorted(CANONICAL_CATEGORY_SET - normalized_cats.keys())
            extra = sorted(normalized_cats.keys() - CANONICAL_CATEGORY_SET)
            if missing or extra:
                raise ValueError(
                    f"Region '{region_id}' categories must match canonical taxonomy. "
                    f"Missing: {missing}, unexpected: {extra}."
                )

            validated_cats: dict[str, dict[str, Any]] = {}
            for category in CANONICAL_CATEGORIES:
                cat_entry = _require_mapping(
                    normalized_cats[category],
                    f"regions.{region_id}.categories.{category}",
                )

                bin_hex = _require_non_empty_str(
                    cat_entry.get("bin_hex"),
                    f"regions.{region_id}.categories.{category}.bin_hex",
                )
                if not _HEX_COLOR_RE.match(bin_hex):
                    raise ValueError(
                        f"Invalid hex color {bin_hex!r} at "
                        f"regions.{region_id}.categories.{category}.bin_hex."
                    )

                raw_warning = cat_entry.get("warning")
                if raw_warning is None:
                    warning: str | None = None
                elif isinstance(raw_warning, str):
                    stripped_warning = raw_warning.strip()
                    warning = stripped_warning or None
                else:
                    raise ValueError(
                        f"regions.{region_id}.categories.{category}.warning must be string or null."
                    )

                if categories_meta[category]["is_hazardous"] and not warning:
                    raise ValueError(
                        f"Hazardous category '{category}' in region '{region_id}' "
                        "must define a non-empty safety warning."
                    )

                validated_cats[category] = {
                    "bin_name": _require_non_empty_str(
                        cat_entry.get("bin_name"),
                        f"regions.{region_id}.categories.{category}.bin_name",
                    ),
                    "bin_color": _require_non_empty_str(
                        cat_entry.get("bin_color"),
                        f"regions.{region_id}.categories.{category}.bin_color",
                    ),
                    "bin_hex": bin_hex,
                    "steps": _require_str_list(
                        cat_entry.get("steps"),
                        f"regions.{region_id}.categories.{category}.steps",
                    ),
                    "warning": warning,
                }

            validated_regions[region_id] = {
                "label": _require_non_empty_str(
                    region_entry.get("label"),
                    f"regions.{region_id}.label",
                ),
                "description": _require_non_empty_str(
                    region_entry.get("description"),
                    f"regions.{region_id}.description",
                ),
                "categories": validated_cats,
            }

        return validated_regions

    @property
    def default_region(self) -> str:
        """Return the configured default region identifier."""
        return self._default_region

    @property
    def supported_regions(self) -> list[str]:
        """Return all supported region identifiers in YAML declaration order."""
        return list(self._regions.keys())

    def _validate_region_arg(self, region: str) -> str:
        if not isinstance(region, str) or not region.strip():
            raise ValueError(
                f"Unsupported region {region!r}. "
                f"Supported regions: {', '.join(self.supported_regions)}."
            )
        normalized = region.strip().lower()
        if normalized not in self._regions:
            raise ValueError(
                f"Unsupported region {region!r}. "
                f"Supported regions: {', '.join(self.supported_regions)}."
            )
        return normalized

    def resolve_region(self, region: str | None = None) -> str:
        """Resolve an optional region identifier to a canonical supported region key."""
        if region is None:
            return self._default_region
        return self._validate_region_arg(region)

    def _resolve_category(self, category: str) -> str:
        if not isinstance(category, str) or not category.strip():
            raise ValueError(f"Unknown waste category: {category!r}.")
        normalized = category.strip().lower()
        if normalized not in self._categories:
            raise ValueError(
                f"Unknown waste category {category!r}. Expected one of {CANONICAL_CATEGORIES}."
            )
        return normalized

    def list_regions(self) -> list[dict[str, str]]:
        """Return region metadata entries suitable for UI region selectors."""
        return [
            {
                "id": region_id,
                "name": region_data["label"],
                "description": region_data["description"],
            }
            for region_id, region_data in self._regions.items()
        ]

    def get_region_label(self, region: str) -> str:
        """Return the human-readable display label for a supported region."""
        region_key = self._validate_region_arg(region)
        return str(self._regions[region_key]["label"])

    def get_category_label(self, category: str) -> str:
        """Return the human-readable display label for a canonical category."""
        cat_key = self._resolve_category(category)
        return str(self._categories[cat_key]["label"])

    def is_hazardous(self, category: str) -> bool:
        """Return True if the canonical category requires hazardous waste handling."""
        cat_key = self._resolve_category(category)
        return bool(self._categories[cat_key]["is_hazardous"])

    def _build_category_entry(self, cat_key: str, region_key: str) -> dict[str, Any]:
        cat_meta = self._categories[cat_key]
        reg_guidance = self._regions[region_key]["categories"][cat_key]
        return {
            "category": cat_key,
            "label": cat_meta["label"],
            "is_hazardous": cat_meta["is_hazardous"],
            "description": cat_meta["description"],
            "examples": list(cat_meta["examples"]),
            "bin": {
                "name": reg_guidance["bin_name"],
                "color": reg_guidance["bin_color"],
                "hex": reg_guidance["bin_hex"],
            },
            "steps": list(reg_guidance["steps"]),
            "warning": reg_guidance["warning"],
        }

    def list_categories(self, region: str | None = None) -> list[dict[str, Any]]:
        """Return all 13 canonical categories with regional disposal guidance."""
        region_key = self.resolve_region(region)
        return [
            self._build_category_entry(category, region_key)
            for category in CANONICAL_CATEGORIES
        ]

    def get_guidance(self, category: str, region: str | None = None) -> dict[str, Any]:
        """Return regional disposal guidance for a canonical category."""
        cat_key = self._resolve_category(category)
        region_key = self.resolve_region(region)
        entry = self._build_category_entry(cat_key, region_key)
        entry["region"] = region_key
        entry["region_name"] = self._regions[region_key]["label"]
        return entry

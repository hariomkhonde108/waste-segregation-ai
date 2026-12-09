"""Validation tests for knowledge/disposal_guidance.yaml via DisposalGuidanceStore."""

from __future__ import annotations

import re

import pytest

from backend.guidance import DEFAULT_GUIDANCE_YAML_PATH, DisposalGuidanceStore
from ml.base import CANONICAL_CATEGORIES

HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
EXPECTED_REGIONS = ("india", "eu", "us")
MANDATORY_WARNING_CATEGORIES = ("battery", "e-waste", "hazardous", "medical", "glass")


@pytest.fixture(scope="module")
def guidance_store() -> DisposalGuidanceStore:
    """Load the production disposal guidance YAML once per module."""
    return DisposalGuidanceStore(yaml_path=DEFAULT_GUIDANCE_YAML_PATH)


def test_default_region_and_supported_regions(guidance_store: DisposalGuidanceStore) -> None:
    """Verify default region is india and all expected regions are present."""
    assert guidance_store.default_region == "india"
    for region in EXPECTED_REGIONS:
        assert region in guidance_store.supported_regions

    listed_ids = {item["id"] for item in guidance_store.list_regions()}
    assert set(EXPECTED_REGIONS).issubset(listed_ids)


def test_all_canonical_categories_present_across_regions(
    guidance_store: DisposalGuidanceStore,
) -> None:
    """Verify all 13 canonical categories exist in every region."""
    assert len(CANONICAL_CATEGORIES) == 13
    for region in EXPECTED_REGIONS:
        entries = guidance_store.list_categories(region)
        found = [entry["category"] for entry in entries]
        assert len(found) == 13
        assert set(found) == set(CANONICAL_CATEGORIES)


@pytest.mark.parametrize("region", EXPECTED_REGIONS)
def test_region_category_guidance_fields(
    guidance_store: DisposalGuidanceStore,
    region: str,
) -> None:
    """Verify every region/category has valid bin metadata, 2-4 steps, and warnings."""
    for category in CANONICAL_CATEGORIES:
        guidance = guidance_store.get_guidance(category, region)

        assert guidance["region"] == region
        assert isinstance(guidance["label"], str) and guidance["label"].strip()
        assert isinstance(guidance["description"], str) and guidance["description"].strip()
        assert isinstance(guidance["examples"], list) and len(guidance["examples"]) >= 1

        bin_info = guidance["bin"]
        assert isinstance(bin_info["name"], str) and bin_info["name"].strip()
        assert isinstance(bin_info["color"], str) and bin_info["color"].strip()
        assert HEX_COLOR_RE.match(bin_info["hex"]), (
            f"Invalid hex color {bin_info['hex']!r} for {region}/{category}"
        )

        steps = guidance["steps"]
        assert isinstance(steps, list)
        assert 2 <= len(steps) <= 4, (
            f"Expected 2-4 steps for {region}/{category}, got {len(steps)}"
        )
        for step in steps:
            assert isinstance(step, str) and step.strip()

        if category in MANDATORY_WARNING_CATEGORIES:
            warning = guidance["warning"]
            assert isinstance(warning, str) and warning.strip(), (
                f"Missing mandatory warning for {region}/{category}"
            )


def test_hazardous_flags_and_invalid_lookups(guidance_store: DisposalGuidanceStore) -> None:
    """Verify hazardous flags and error handling on invalid region/category."""
    for cat in ("battery", "e-waste", "hazardous", "medical"):
        assert guidance_store.is_hazardous(cat) is True
    for cat in ("plastic", "paper", "cardboard", "organic", "unsure"):
        assert guidance_store.is_hazardous(cat) is False

    with pytest.raises(ValueError, match="Unsupported region"):
        guidance_store.resolve_region("mars")

    with pytest.raises(ValueError, match="Unknown waste category"):
        guidance_store.get_guidance("uranium", "india")

"""Pydantic v2 request/response schemas aligned with the frontend API contract."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class BinInfo(BaseModel):
    """Regional bin assignment metadata."""

    name: str
    color: str
    hex: str


class TopPrediction(BaseModel):
    """Ranked candidate classification prediction."""

    category: str
    category_label: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    is_hazardous: bool


class ModelMetadata(BaseModel):
    """Execution metadata for the active vision classifier."""

    model_config = ConfigDict(protected_namespaces=())

    backend: str
    model_id: str
    inference_ms: float = Field(..., ge=0.0)


class PrivacyInfo(BaseModel):
    """Per-request privacy compliance guarantees."""

    exif_stripped: bool = True
    image_stored: bool = False


class PredictResponse(BaseModel):
    """Primary waste classification and deterministic regional guidance response."""

    model_config = ConfigDict(protected_namespaces=())

    category: str
    category_label: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    is_unsure: bool
    message: str
    bin: BinInfo
    steps: list[str]
    warning: str | None = None
    hazardous_warning: bool
    hazardous_caution_message: str | None = None
    hazardous_categories_in_top3: list[str] = Field(default_factory=list)
    top_predictions: list[TopPrediction] = Field(default_factory=list)
    region: str
    region_name: str
    model: ModelMetadata
    privacy: PrivacyInfo


class HealthResponse(BaseModel):
    """Service readiness and loaded model metadata."""

    model_config = ConfigDict(protected_namespaces=())

    status: str
    model_loaded: bool
    active_backend: str
    model_id: str
    default_region: str
    supported_regions: list[str]


class RegionInfo(BaseModel):
    """Region option returned by GET /regions."""

    id: str
    name: str
    description: str


class RegionsResponse(BaseModel):
    """Supported regions response payload."""

    default_region: str
    regions: list[RegionInfo]


class CategoryItem(BaseModel):
    """Category definition and regional guidance item."""

    category: str
    label: str
    is_hazardous: bool
    description: str
    examples: list[str]
    bin: BinInfo
    steps: list[str]
    warning: str | None = None


class CategoriesResponse(BaseModel):
    """Full 13-category guidance response for a specific region."""

    region: str
    region_name: str
    categories: list[CategoryItem]

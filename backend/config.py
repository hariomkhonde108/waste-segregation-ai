"""Application configuration via environment variables and .env settings."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Any

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

REPO_ROOT: Path = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Runtime configuration for the Waste Segregation AI FastAPI service."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Waste Segregation AI"
    default_region: str = "india"
    max_image_bytes: int = Field(default=10 * 1024 * 1024, gt=0)
    ml_backend: str | None = None
    ml_config_path: Path = REPO_ROOT / "ml" / "config.yaml"
    guidance_yaml_path: Path = REPO_ROOT / "knowledge" / "disposal_guidance.yaml"
    eager_load_model: bool = True
    cors_origins: Annotated[list[str], NoDecode] = Field(default_factory=lambda: ["*"])

    @field_validator("default_region")
    @classmethod
    def _normalize_default_region(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not normalized:
            raise ValueError("default_region must be a non-empty string.")
        return normalized

    @field_validator("ml_backend", mode="before")
    @classmethod
    def _normalize_ml_backend(cls, value: Any) -> str | None:
        if value is None:
            return None
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        raise ValueError("ml_backend must be a string or null.")

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _parse_cors_origins(cls, value: Any) -> list[str]:
        if isinstance(value, str):
            raw = value.strip()
            if not raw:
                return ["*"]
            if raw.startswith("["):
                try:
                    parsed = json.loads(raw)
                except json.JSONDecodeError as exc:
                    raise ValueError(
                        "cors_origins JSON value must be a valid JSON list of strings."
                    ) from exc
                if not isinstance(parsed, list):
                    raise ValueError("cors_origins JSON value must be a list.")
                return [str(item).strip() for item in parsed if str(item).strip()]
            return [origin.strip() for origin in raw.split(",") if origin.strip()]

        if isinstance(value, (list, tuple, set)):
            return [str(item).strip() for item in value if str(item).strip()]

        raise ValueError(
            "cors_origins must be a list of strings, JSON list string, or comma-separated string."
        )

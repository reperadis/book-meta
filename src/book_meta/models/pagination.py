"""Профиль пагинации для synthetic/fixed-layout проекций EPUB (domain-model §3.6, ADR 0002)."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class PaginationProfile(BaseModel):
    """Воспроизводимый профиль рендеринга/пагинации, на который ссылаются synthetic PageAnchor."""

    model_config = ConfigDict(extra="forbid")

    profile_id: str
    engine: str
    engine_version: str | None = None
    adapter_version: str | None = None
    viewport_width: int = Field(gt=0)
    viewport_height: int = Field(gt=0)
    device_scale_factor: float = Field(default=1.0, gt=0)
    font_scale: float = Field(default=1.0, gt=0)
    layout_mode: str | None = None
    fingerprint: str | None = None

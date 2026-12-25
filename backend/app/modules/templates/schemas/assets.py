"""Schemas das imagens do modelo (só metadados; o conteúdo vai por download)."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class TemplateAssetSummary(BaseModel):
    """Metadados de uma imagem do modelo, sem o conteúdo."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: Literal["logo", "image"]
    mime: str
    width_px: int
    height_px: int
    source: Literal["uploaded", "extracted"]
    created_at: datetime

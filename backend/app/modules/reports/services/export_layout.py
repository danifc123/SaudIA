"""Medidas e regras de layout comuns ao PDF e ao Word, para os dois formatos não divergirem."""

from collections.abc import Sequence

DEFAULT_FONT_SIZE_PT = 11.0
DEFAULT_SPACE_AFTER_MM = 2.0
DEFAULT_DIVIDER_PT = 0.5
CELL_PADDING_X_PT = 4.0
CELL_PADDING_Y_PT = 3.0
ROW_GUTTER_PT = 6.0
HEADING_SIZES_PT = {1: 16.0, 2: 13.0, 3: 11.0}

IMAGE_UNREADABLE_LOG = "event=report_image_unreadable asset=%s code=image_unreadable"


def split_width(width: float, weights: Sequence[int]) -> list[float]:
    """Divide a largura entre as colunas, proporcionalmente aos pesos."""
    total = sum(weights)
    return [width * weight / total for weight in weights]

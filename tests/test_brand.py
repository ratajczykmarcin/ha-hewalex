"""Brand images required by Home Assistant 2026.3+ / obrazy marki wymagane przez HA 2026.3+."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

BRAND_DIR = Path(__file__).parents[1] / "custom_components" / "hewalex" / "brand"


@pytest.mark.parametrize(("name", "size"), [("icon.png", 256), ("icon@2x.png", 512)])
def test_icon(name: str, size: int) -> None:
    with Image.open(BRAND_DIR / name) as image:
        assert image.format == "PNG"
        assert image.size == (size, size)
        assert image.mode == "RGBA"  # transparent background / przezroczyste tło

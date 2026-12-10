#!/usr/bin/env python3
"""Draw the integration icon (a generic heat pump, not the Hewalex logo).

Rysuje ikonę integracji (ogólna pompa ciepła, nie logo Hewalex).

Home Assistant 2026.3+ serves custom integration images from custom_components/<domain>/brand/.
Logo and dark variants fall back to icon.png, so the icon must work on light and dark backgrounds.
Home Assistant 2026.3+ pobiera obrazy integracji z custom_components/<domain>/brand/. Logo i wersje
ciemne w razie braku biorą icon.png, więc ikona musi wyglądać dobrze na jasnym i ciemnym tle.

Usage / Użycie:
    .venv/Scripts/python tools/make_icon.py      # writes icon.png (256) and icon@2x.png (512)
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw

BRAND_DIR = Path(__file__).resolve().parents[1] / "custom_components" / "hewalex" / "brand"

SIZE = 2048  # drawn large, then scaled down for smooth edges / rysunek duży, potem zmniejszany
BODY = (18, 128, 140, 255)  # teal / morski
WHITE = (255, 255, 255, 255)
HEAT = (255, 140, 66, 255)  # orange / pomarańczowy


def draw_icon() -> Image.Image:
    s = SIZE
    image = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    # Outdoor unit body / obudowa jednostki zewnętrznej
    margin = 0.03 * s
    draw.rounded_rectangle((margin, 0.15 * s, s - margin, 0.85 * s), radius=0.12 * s, fill=BODY)

    # Fan: ring and three blades / wentylator: obręcz i trzy łopaty
    cx, cy, radius = 0.37 * s, 0.5 * s, 0.26 * s
    ring = int(0.035 * s)
    draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), outline=WHITE, width=ring)
    for angle in (0, 120, 240):
        blade = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        ImageDraw.Draw(blade).ellipse(
            (cx - 0.075 * s, cy - 0.205 * s, cx + 0.075 * s, cy - 0.015 * s), fill=WHITE
        )
        image.alpha_composite(blade.rotate(angle + 15, center=(cx, cy), resample=Image.BICUBIC))
    hub = 0.045 * s
    draw.ellipse((cx - hub, cy - hub, cx + hub, cy + hub), fill=BODY)

    # Heat waves / fale ciepła
    x0, x1 = 0.70 * s, 0.91 * s
    amplitude = 0.022 * s
    for y in (0.36 * s, 0.5 * s, 0.64 * s):
        points = [
            (x0 + (x1 - x0) * t / 40, y + amplitude * math.sin(2 * math.pi * 1.5 * t / 40))
            for t in range(41)
        ]
        draw.line(points, fill=HEAT, width=int(0.045 * s), joint="curve")
        for px, py in (points[0], points[-1]):
            r = 0.0225 * s
            draw.ellipse((px - r, py - r, px + r, py + r), fill=HEAT)
    return image


def main() -> None:
    BRAND_DIR.mkdir(parents=True, exist_ok=True)
    icon = draw_icon()
    for name, size in (("icon.png", 256), ("icon@2x.png", 512)):
        path = BRAND_DIR / name
        icon.resize((size, size), Image.LANCZOS).save(path, optimize=True)
        print(f"{path} ({size}x{size})")


if __name__ == "__main__":
    main()

"""Draw extracted points and handings on the plan for quick human review."""
from __future__ import annotations

from PIL import Image, ImageDraw

from .pipeline import DoorReport

COLORS = {"hinge": (220, 30, 30), "latch": (30, 90, 220), "open_tip": (20, 160, 60), "reference": (240, 140, 0)}


def draw_overlay(image_path: str, reports: list[DoorReport], out_path: str, page: int = 0, dpi: int = 200) -> None:
    from pathlib import Path

    from .vision import _load_image

    img = _load_image(Path(image_path), page, dpi).convert("RGB")
    d = ImageDraw.Draw(img)
    r = max(4, round(max(img.size) / 400))
    for rep in reports:
        if not rep.points:
            continue
        h = rep.points["hinge"]
        d.line([h, rep.points["latch"]], fill=COLORS["latch"], width=max(1, r // 2))
        d.line([h, rep.points["open_tip"]], fill=COLORS["open_tip"], width=max(1, r // 2))
        for name, (x, y) in rep.points.items():
            d.ellipse([x - r, y - r, x + r, y + r], fill=COLORS[name])
        label = f"{rep.door_id}: {rep.result.handing.value if rep.result and rep.result.handing else '??'}"
        if rep.needs_review:
            label += " (REVIEW)"
        d.text((h[0] + 2 * r, h[1] - 3 * r), label, fill=(200, 0, 200) if rep.needs_review else (0, 0, 0))
    img.save(out_path)

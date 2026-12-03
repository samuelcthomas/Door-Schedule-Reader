"""Extract door symbols from a raster plan (PNG/JPG, or a PDF page) with Claude."""
from __future__ import annotations

import base64
import io
from pathlib import Path

import anthropic
from PIL import Image

from .models import PlanExtraction

MODEL = "claude-opus-5-5"
MAX_EDGE = 2000  # downscale large sheets; coordinates are mapped back afterwards

DEFAULT_REFERENCE_RULE = (
    "The reference side is the approach/key side: the side you stand on when you normally "
    "unlock and open the door. For exterior doors it is the outside of the building. For "
    "interior doors it is the hall/public side, or the side from which the door is normally "
    "entered. Between two corridors, use the more public one. If neither side is clearly "
    "more public, use confidence 'low'."
)

SYSTEM = """You read architectural floor plans and locate door symbols precisely.

A swing door in plan is drawn as a leaf line plus a quarter-circle (or partial) arc:
- The HINGE is the centre of the arc: the leaf pivot, at one jamb.
- One arc end lies on the wall/frame line: that is where the leaf's free (latch) edge sits when CLOSED.
- The other arc end is where the drawn leaf line ends: the leaf's free edge when OPEN.
A double door is two leaves meeting in the middle; report each leaf separately with the same pair_group.
Sliding, pocket, bifold and revolving doors and cased openings get their door_type and null points.

Coordinates: pixels of the image you are given, origin top-left, x to the right, y DOWN.
Be precise; place points on the actual linework, not on labels.

For each leaf, also give your own visual read of hinge side and swing as seen by someone
standing in the reference space facing the door. This is cross-checked against the geometry,
so answer independently and say 'unknown' rather than guess.

Report every door you can see, including ones you are unsure about (use confidence 'low')."""


def _load_image(path: Path, page: int = 0) -> Image.Image:
    if path.suffix.lower() == ".pdf":
        try:
            import pypdfium2 as pdfium
        except ImportError as e:  # pragma: no cover
            raise SystemExit("PDF input needs `pip install pypdfium2`") from e
        pdf = pdfium.PdfDocument(str(path))
        return pdf[page].render(scale=200 / 72).to_pil()
    return Image.open(path)


def extract_doors(
    path: str | Path,
    reference_rule: str = DEFAULT_REFERENCE_RULE,
    page: int = 0,
    client: anthropic.Anthropic | None = None,
    effort: str = "high",
) -> tuple[PlanExtraction, tuple[int, int]]:
    """Return (extraction in ORIGINAL image pixel coords, original (w, h))."""
    img = _load_image(Path(path), page).convert("RGB")
    orig_w, orig_h = img.size
    scale = min(1.0, MAX_EDGE / max(orig_w, orig_h))
    if scale < 1.0:
        img = img.resize((round(orig_w * scale), round(orig_h * scale)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    data = base64.standard_b64encode(buf.getvalue()).decode()

    client = client or anthropic.Anthropic()
    with client.beta.messages.stream(
        model=MODEL,
        max_tokens=64000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        thinking={"type": "adaptive"},
        output_config={"effort": effort},
        output_format=PlanExtraction,
        system=SYSTEM,
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": data}},
                    {
                        "type": "text",
                        "text": (
                            f"Image size: {img.size[0]} x {img.size[1]} px.\n"
                            f"Reference-side convention for this project: {reference_rule}\n"
                            "Locate every door leaf and report it."
                        ),
                    },
                ],
            }
        ],
    ) as stream:
        resp = stream.get_final_message()

    if resp.stop_reason == "refusal":
        raise RuntimeError(f"Model declined the request: {resp.stop_details}")
    if resp.stop_reason == "max_tokens":
        raise RuntimeError("Output was truncated (max_tokens); try splitting the sheet into tiles")
    extraction: PlanExtraction = resp.parsed_output

    # Map points back to original pixel coordinates.
    if scale < 1.0:
        inv = 1.0 / scale
        for d in extraction.doors:
            for name in ("hinge", "latch", "open_tip", "reference"):
                p = getattr(d, name)
                if p is not None:
                    p.x *= inv
                    p.y *= inv
    extraction.image_width, extraction.image_height = orig_w, orig_h
    return extraction, (orig_w, orig_h)

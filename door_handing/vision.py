"""Extract door symbols from a raster plan (PNG/JPG, or a PDF page) with Claude."""
from __future__ import annotations

import base64
import io
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable

import anthropic
from PIL import Image

from .models import PlanExtraction
from .tiling import Box, merge_tiles, plan_tiles, shift_to_sheet

MODEL = "claude-opus-5-5"
MAX_EDGE = 2000  # longest edge sent in one call; larger images are tiled (or, if tiling is off, downscaled)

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

Report every door you can see, including ones you are unsure about (use confidence 'low').
Always give `anchor`, the centre of the door opening, for every door of every type."""


def _load_image(path: Path, page: int = 0, dpi: int = 200) -> Image.Image:
    if path.suffix.lower() == ".pdf":
        try:
            import pypdfium2 as pdfium
        except ImportError as e:  # pragma: no cover
            raise SystemExit("PDF input needs `pip install pypdfium2`") from e
        pdf = pdfium.PdfDocument(str(path))
        return pdf[page].render(scale=dpi / 72).to_pil()
    Image.MAX_IMAGE_PIXELS = None  # full sheets at plotting resolution are legitimately huge
    return Image.open(path)


# A function that reads one image (tile or small sheet) and returns doors in that image's pixels.
Extractor = Callable[[Image.Image, str], PlanExtraction]


def claude_extractor(
    reference_rule: str = DEFAULT_REFERENCE_RULE,
    client: anthropic.Anthropic | None = None,
    effort: str = "high",
) -> Extractor:
    """Build an extractor that sends one image to Claude and returns its doors."""
    client = client or anthropic.Anthropic()

    def run(img: Image.Image, context: str) -> PlanExtraction:
        w, h = img.size
        scale = min(1.0, MAX_EDGE / max(w, h))
        send = img.resize((round(w * scale), round(h * scale)), Image.LANCZOS) if scale < 1.0 else img
        buf = io.BytesIO()
        send.save(buf, format="PNG")
        data = base64.standard_b64encode(buf.getvalue()).decode()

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
                                f"Image size: {send.size[0]} x {send.size[1]} px.\n"
                                f"{context}"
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
            raise RuntimeError("Output was truncated (max_tokens); use a smaller --tile-size")
        extraction: PlanExtraction = resp.parsed_output
        if scale < 1.0:
            _scale_points(extraction, 1.0 / scale)
        extraction.image_width, extraction.image_height = w, h
        return extraction

    return run


def _scale_points(extraction: PlanExtraction, k: float) -> None:
    for d in extraction.doors:
        for name in ("hinge", "latch", "open_tip", "reference", "anchor"):
            p = getattr(d, name, None)
            if p is not None:
                p.x *= k
                p.y *= k


TILE_CONTEXT = (
    "This image is one tile of a larger sheet (tile covers x {x0}-{x1}, y {y0}-{y1} of a "
    "{w} x {h} px sheet). Neighbouring tiles overlap this one. Report doors whose symbol is "
    "cut off by the image edge too, but give them confidence 'low' and write 'cut at tile "
    "edge' in notes; a neighbouring tile will usually show them whole.\n"
)


def extract_doors(
    path: str | Path,
    reference_rule: str = DEFAULT_REFERENCE_RULE,
    page: int = 0,
    client: anthropic.Anthropic | None = None,
    effort: str = "high",
    *,
    tile: bool | None = None,
    tile_size: int = 1800,
    overlap: int = 350,
    dpi: int = 200,
    workers: int = 4,
    extractor: Extractor | None = None,
    on_progress: Callable[[int, int], None] | None = None,
) -> tuple[PlanExtraction, tuple[int, int]]:
    """Read every door on a sheet. Returns (doors in sheet pixel coords, sheet (w, h)).

    tile=None tiles automatically when the sheet is larger than `tile_size` on either side.
    `extractor` replaces the Claude call (used by the tests).
    """
    img = _load_image(Path(path), page, dpi).convert("RGB")
    return extract_from_image(
        img, reference_rule, client, effort, tile=tile, tile_size=tile_size, overlap=overlap,
        workers=workers, extractor=extractor, on_progress=on_progress,
    )


def extract_from_image(
    img: Image.Image,
    reference_rule: str = DEFAULT_REFERENCE_RULE,
    client: anthropic.Anthropic | None = None,
    effort: str = "high",
    *,
    tile: bool | None = None,
    tile_size: int = 1800,
    overlap: int = 350,
    workers: int = 4,
    extractor: Extractor | None = None,
    on_progress: Callable[[int, int], None] | None = None,
) -> tuple[PlanExtraction, tuple[int, int]]:
    w, h = img.size
    read = extractor or claude_extractor(reference_rule, client, effort)
    if tile is None:
        tile = max(w, h) > tile_size
    if not tile:
        ext = read(img, "")
        ext.image_width, ext.image_height = w, h
        return ext, (w, h)

    boxes = plan_tiles(w, h, tile_size, overlap)
    lock = threading.Lock()
    done = 0

    def one(box: Box) -> tuple[Box, PlanExtraction]:
        nonlocal done
        x0, y0, x1, y1 = box
        ext = read(img.crop(box), TILE_CONTEXT.format(x0=x0, x1=x1, y0=y0, y1=y1, w=w, h=h))
        shift_to_sheet(ext, box)
        with lock:
            done += 1
            if on_progress:
                on_progress(done, len(boxes))
        return box, ext

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        results = list(pool.map(one, boxes))
    return merge_tiles(results, (w, h)), (w, h)

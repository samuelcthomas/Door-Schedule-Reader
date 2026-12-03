"""Split a large sheet into overlapping tiles and merge per-tile door observations.

A full sheet exported at 150-200 DPI is several thousand pixels wide. Shrinking it to
fit one model call makes door tags unreadable, so instead:

1. `plan_tiles` cuts the sheet into overlapping tiles small enough to send at full
   resolution. The overlap must be wider than a door symbol plus its tag, so every
   door appears whole in at least one tile.
2. Each tile is read on its own; its points are shifted back into sheet coordinates.
3. `merge_tiles` removes the duplicates that the overlaps produce. When a door appears
   in several tiles it keeps the copy whose points sit farthest from a tile edge,
   because a copy near an edge may have been cut off or misread.
"""
from __future__ import annotations

import math
import re
import statistics
from dataclasses import dataclass

from .models import DoorObservation, PlanExtraction

Box = tuple[int, int, int, int]  # x0, y0, x1, y1 (x1/y1 exclusive)

_POINTS = ("hinge", "latch", "open_tip", "anchor")
_PLACEHOLDER_TAG = re.compile(r"^(d\?|\?|unknown|untagged|none|)$|\?", re.IGNORECASE)


def _starts(length: int, size: int, overlap: int) -> list[int]:
    if length <= size:
        return [0]
    stride = size - overlap
    starts = list(range(0, length - size, stride))
    starts.append(length - size)  # last tile flush with the sheet edge
    return starts


def plan_tiles(width: int, height: int, tile_size: int = 1800, overlap: int = 350) -> list[Box]:
    """Overlapping tiles that cover the whole sheet, row by row."""
    if overlap >= tile_size:
        raise ValueError("overlap must be smaller than tile_size")
    return [
        (x, y, min(x + tile_size, width), min(y + tile_size, height))
        for y in _starts(height, tile_size, overlap)
        for x in _starts(width, tile_size, overlap)
    ]


def shift_to_sheet(extraction: PlanExtraction, box: Box) -> PlanExtraction:
    """Move a tile's points from tile pixels to sheet pixels (in place)."""
    x0, y0 = box[0], box[1]
    for d in extraction.doors:
        for name in ("hinge", "latch", "open_tip", "reference", "anchor"):
            p = getattr(d, name, None)
            if p is not None:
                p.x += x0
                p.y += y0
    return extraction


@dataclass
class _Seen:
    door: DoorObservation
    tile: int
    edge_clearance: float  # distance from the door's points to the nearest inner tile edge


def _position(d: DoorObservation) -> tuple[float, float] | None:
    for name in ("hinge", "anchor", "latch", "open_tip"):
        p = getattr(d, name, None)
        if p is not None:
            return (p.x, p.y)
    return None


def _clearance(d: DoorObservation, box: Box, sheet: tuple[int, int]) -> float:
    """Smallest distance from any of the door's points to a tile edge that is not a sheet edge."""
    x0, y0, x1, y1 = box
    w, h = sheet
    inner = []
    if x0 > 0:
        inner.append(lambda p: p.x - x0)
    if y0 > 0:
        inner.append(lambda p: p.y - y0)
    if x1 < w:
        inner.append(lambda p: x1 - p.x)
    if y1 < h:
        inner.append(lambda p: y1 - p.y)
    pts = [getattr(d, n, None) for n in _POINTS]
    pts = [p for p in pts if p is not None]
    if not inner or not pts:
        return math.inf
    return min(f(p) for f in inner for p in pts)


def _has_tag(d: DoorObservation) -> bool:
    return not _PLACEHOLDER_TAG.search(d.door_id.strip())


def merge_tiles(
    tiles: list[tuple[Box, PlanExtraction]],
    sheet_size: tuple[int, int],
    dedupe_radius: float | None = None,
) -> PlanExtraction:
    """Merge per-tile extractions (already in sheet coordinates) into one list of doors.

    Two observations are the same door when their positions are within `dedupe_radius`,
    or, for doors without points (sliding, bifold, ...), when they carry the same tag.
    The radius defaults to 0.6 x the median leaf width seen on the sheet, so it adapts
    to the drawing scale and export resolution.
    """
    seen: list[_Seen] = []
    for i, (box, ext) in enumerate(tiles):
        for d in ext.doors:
            seen.append(_Seen(d, i, _clearance(d, box, sheet_size)))

    if dedupe_radius is None:
        widths = [
            math.dist(s.door.hinge.t(), s.door.latch.t())
            for s in seen
            if s.door.hinge is not None and s.door.latch is not None
        ]
        dedupe_radius = 0.6 * statistics.median(widths) if widths else 40.0

    clusters: list[list[_Seen]] = []
    for s in seen:
        pos = _position(s.door)
        home = None
        for c in clusters:
            rep = c[0].door
            rep_pos = _position(rep)
            if any(o.tile == s.tile for o in c):
                continue  # one tile never reports the same door twice
            if pos is not None and rep_pos is not None:
                # Leaves of a pair sit close together; never merge two different pair leaves.
                same_place = math.dist(pos, rep_pos) <= dedupe_radius
                if same_place and not (rep.door_id != s.door.door_id and _has_tag(rep) and _has_tag(s.door)):
                    home = c
                    break
            elif pos is None and rep_pos is None and _has_tag(s.door) and rep.door_id == s.door.door_id:
                home = c
                break
        if home is None:
            clusters.append([s])
        else:
            home.append(s)

    doors: list[DoorObservation] = []
    for c in clusters:
        best = max(c, key=lambda s: s.edge_clearance)
        door = best.door.model_copy(deep=True)
        # Keep a real tag if the chosen copy only has a placeholder.
        if not _has_tag(door):
            tagged = [s.door.door_id for s in c if _has_tag(s.door)]
            if tagged:
                door.door_id = tagged[0]
        if best.edge_clearance < 0.25 * dedupe_radius:
            door.notes = (door.notes + "; " if door.notes else "") + "symbol is close to a tile edge in every tile that shows it"
        doors.append(door)

    # Flag tags that appear at two different places: usually a misread tag.
    by_tag: dict[str, list[DoorObservation]] = {}
    for d in doors:
        if _has_tag(d):
            by_tag.setdefault(d.door_id, []).append(d)
    for tag, ds in by_tag.items():
        if len(ds) > 1 and not all(d.pair_group for d in ds):
            for d in ds:
                d.notes = (d.notes + "; " if d.notes else "") + f"tag {tag} read at {len(ds)} places; check the tag"
                d.confidence = type(d.confidence)("low")

    return PlanExtraction(image_width=sheet_size[0], image_height=sheet_size[1], doors=doors)

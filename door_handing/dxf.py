"""Find swing doors in a DXF and compute handing without any model call.

Heuristic, matching how most CAD door blocks are drawn:
  - an ARC whose sweep is 60..180 deg and radius within the door-width range
  - its centre is the hinge
  - a LINE (or polyline segment) from the centre to one arc end is the open leaf;
    that end is `open_tip`, the other arc end is `latch`
  - the reference point is the nearest TEXT/MTEXT matching `reference_pattern`
    (e.g. CORRIDOR, HALL, EXTERIOR) within `max_label_distance`

Convert DWG to DXF first (e.g. ODA File Converter).
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass

from .geometry import DoorGeometry, HandingResult, compute_handing


@dataclass
class DxfDoor:
    door_id: str
    geometry: DoorGeometry | None
    result: HandingResult | None
    reference_label: str | None
    issue: str | None = None


def _iter_entities(layout, door_id=None, depth=0):
    for e in layout:
        if e.dxftype() == "INSERT" and depth < 4:
            tag = door_id
            for a in getattr(e, "attribs", []):
                if a.dxf.tag.upper() in {"TAG", "DOOR", "DOOR_NO", "NUMBER", "MARK", "NO"} and a.dxf.text.strip():
                    tag = a.dxf.text.strip()
            yield from _iter_entities(e.virtual_entities(), tag, depth + 1)
        else:
            yield e, door_id


def _close(a, b, tol):
    return math.dist(a, b) <= tol


def find_doors(
    path: str,
    reference_pattern: str = r"CORR|HALL|LOBBY|EXTERIOR|OUTSIDE",
    min_width: float = 18.0,
    max_width: float = 60.0,
    max_label_distance: float | None = None,
) -> list[DxfDoor]:
    """Widths are in drawing units (defaults assume inches)."""
    import ezdxf

    doc = ezdxf.readfile(path)
    msp = doc.modelspace()
    ref_re = re.compile(reference_pattern, re.IGNORECASE)

    arcs, segments, labels = [], [], []
    for e, door_id in _iter_entities(msp):
        t = e.dxftype()
        if t == "ARC":
            arcs.append((e, door_id))
        elif t == "LINE":
            segments.append(((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)))
        elif t == "LWPOLYLINE":
            pts = [(p[0], p[1]) for p in e.get_points("xy")]
            segments.extend(zip(pts, pts[1:]))
        elif t in ("TEXT", "MTEXT"):
            text = e.dxf.text if t == "TEXT" else e.plain_text()
            if ref_re.search(text):
                ins = e.dxf.insert
                labels.append((text.strip(), (ins.x, ins.y)))

    doors: list[DxfDoor] = []
    for i, (arc, door_id) in enumerate(arcs, 1):
        r = arc.dxf.radius
        sweep = (arc.dxf.end_angle - arc.dxf.start_angle) % 360
        if not (min_width <= r <= max_width and 60 <= sweep <= 180):
            continue
        c = (arc.dxf.center.x, arc.dxf.center.y)
        p_start = (arc.start_point.x, arc.start_point.y)
        p_end = (arc.end_point.x, arc.end_point.y)
        did = door_id or f"ARC-{i}"
        tol = 0.05 * r

        open_end = None
        for a, b in segments:
            for p in (p_start, p_end):
                if (_close(a, c, tol) and _close(b, p, tol)) or (_close(b, c, tol) and _close(a, p, tol)):
                    open_end = p if open_end is None or open_end == p else "both"
        if open_end is None or open_end == "both":
            doors.append(DxfDoor(did, None, None, None, "could not identify which arc end has the open leaf line"))
            continue
        latch = p_end if open_end == p_start else p_start

        limit = max_label_distance or 10 * r
        near = sorted(((math.dist(c, pos), txt, pos) for txt, pos in labels), key=lambda x: x[0])
        near = [n for n in near if n[0] <= limit]
        if not near:
            doors.append(DxfDoor(did, None, None, None, "no reference-space label nearby"))
            continue
        _, txt, pos = near[0]
        g = DoorGeometry(did, c, latch, open_end, pos, y_axis_up=True)
        doors.append(DxfDoor(did, g, compute_handing(g), txt))
    return doors

"""Deterministic handing logic.

Convention (ANSI/BHMA A156.115, the usual North American hardware convention):
stand on the *reference side* (exterior / corridor / keyed / secure side) and
face the door.

    hinges LEFT,  door swings AWAY from you   -> LH
    hinges RIGHT, door swings AWAY from you   -> RH
    hinges LEFT,  door swings TOWARD you      -> LHR  (left hand reverse)
    hinges RIGHT, door swings TOWARD you      -> RHR  (right hand reverse)

Handing is always the combination of hinge side AND swing direction. Swing
direction alone does not decide LH vs RH.

Inputs are four plan points per leaf:

    hinge          pivot of the leaf = centre of the swing arc
    latch          free edge of the leaf in the CLOSED position (arc end on the wall line)
    open_tip       free edge of the leaf in the OPEN position (other arc end), or any
                   point on the swing arc / inside the swept area
    reference      any point inside the space on the reference side

The closed leaf (hinge -> latch) defines the wall line. Which side of that line
`open_tip` lies on gives the swing; which side `reference` lies on gives the
viewer. The viewer's left/right then locates the hinge.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum

Point = tuple[float, float]


class Handing(str, Enum):
    LH = "LH"
    RH = "RH"
    LHR = "LHR"
    RHR = "RHR"


@dataclass(frozen=True)
class DoorGeometry:
    door_id: str
    hinge: Point
    latch: Point
    open_tip: Point
    reference: Point
    # Image/pixel coordinates have y pointing down; CAD/world coordinates have y up.
    # Left/right is mirrored between the two, so this flag matters.
    y_axis_up: bool = True


@dataclass
class HandingResult:
    door_id: str
    handing: Handing | None
    hinge_side: str | None  # "left" | "right" as seen from the reference side
    swing: str | None  # "away" | "toward" relative to the reference side
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.handing is not None

    def to_dict(self) -> dict:
        return {
            "door_id": self.door_id,
            "handing": self.handing.value if self.handing else None,
            "hinge_side": self.hinge_side,
            "swing": self.swing,
            "warnings": list(self.warnings),
        }


class AmbiguousGeometry(ValueError):
    pass


# Thresholds, as fractions of leaf width.
_MIN_OFFSET_FRAC = 0.10  # a point closer than this to the wall line is "on the wall"
_RADIUS_TOL_FRAC = 0.25  # |hinge->open_tip| may differ from leaf width by this much


def _sub(a: Point, b: Point) -> Point:
    return (a[0] - b[0], a[1] - b[1])


def _cross(a: Point, b: Point) -> float:
    return a[0] * b[1] - a[1] * b[0]


def _dot(a: Point, b: Point) -> float:
    return a[0] * b[0] + a[1] * b[1]


def _norm(a: Point) -> float:
    return math.hypot(a[0], a[1])


def _to_y_up(p: Point, y_axis_up: bool) -> Point:
    return p if y_axis_up else (p[0], -p[1])


def compute_handing(g: DoorGeometry) -> HandingResult:
    """Return the handing for one leaf. Never raises; problems become warnings."""
    try:
        return _compute(g)
    except AmbiguousGeometry as e:
        return HandingResult(g.door_id, None, None, None, [str(e)])


def _compute(g: DoorGeometry) -> HandingResult:
    H = _to_y_up(g.hinge, g.y_axis_up)
    L = _to_y_up(g.latch, g.y_axis_up)
    O = _to_y_up(g.open_tip, g.y_axis_up)
    R = _to_y_up(g.reference, g.y_axis_up)
    warnings: list[str] = []

    wall = _sub(L, H)  # closed leaf, hinge -> latch
    width = _norm(wall)
    if width == 0:
        raise AmbiguousGeometry("hinge and latch points coincide; cannot define the closed leaf")

    # Signed perpendicular distance from the wall line, in plan units.
    def offset(p: Point) -> float:
        return _cross(wall, _sub(p, H)) / width

    swing_off = offset(O)
    ref_off = offset(R)
    if abs(swing_off) < _MIN_OFFSET_FRAC * width:
        raise AmbiguousGeometry(
            "open leaf / arc point lies on the wall line; swing direction is undetermined"
        )
    if abs(ref_off) < _MIN_OFFSET_FRAC * width:
        raise AmbiguousGeometry(
            "reference point lies on the wall line; cannot tell which side is the reference side"
        )

    r_open = _norm(_sub(O, H))
    if abs(r_open - width) > _RADIUS_TOL_FRAC * width:
        warnings.append(
            f"open-leaf radius ({r_open:.1f}) differs from closed-leaf width ({width:.1f}); "
            "the hinge may be misidentified (check that it is the arc centre)"
        )

    swings_toward = (swing_off > 0) == (ref_off > 0)
    swing = "toward" if swings_toward else "away"

    # Viewer stands on the reference side facing the wall.
    # Unit normal pointing from the wall toward the viewer:
    n = (-wall[1] / width, wall[0] / width)
    if ref_off < 0:
        n = (-n[0], -n[1])
    facing = (-n[0], -n[1])
    right = (facing[1], -facing[0])  # rotate facing 90 deg clockwise (y-up)

    mid = ((H[0] + L[0]) / 2, (H[1] + L[1]) / 2)
    hinge_side = "right" if _dot(_sub(H, mid), right) > 0 else "left"

    handing = {
        ("left", "away"): Handing.LH,
        ("right", "away"): Handing.RH,
        ("left", "toward"): Handing.LHR,
        ("right", "toward"): Handing.RHR,
    }[(hinge_side, swing)]
    return HandingResult(g.door_id, handing, hinge_side, swing, warnings)


def reverse_view(h: Handing) -> Handing:
    """Handing of the same door described from the opposite side.

    Useful when a schedule uses a different reference side than the plan:
    LH <-> RHR and RH <-> LHR.
    """
    return {
        Handing.LH: Handing.RHR,
        Handing.RHR: Handing.LH,
        Handing.RH: Handing.LHR,
        Handing.LHR: Handing.RH,
    }[h]

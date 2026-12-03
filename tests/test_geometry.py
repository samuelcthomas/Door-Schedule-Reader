import math

import pytest

from door_handing.geometry import DoorGeometry, Handing, compute_handing, reverse_view

# Wall along the x axis (y-up world coords). Corridor is y < 0, room is y > 0.
# Viewer stands in the corridor facing +y, so +x is on their RIGHT.
CORRIDOR = (18, -60)
INTO_ROOM = 1
INTO_CORR = -1


def door(hinge_x, latch_x, swing_dir, ref=CORRIDOR):
    h, l = (hinge_x, 0), (latch_x, 0)
    tip = (hinge_x, 36 * swing_dir)  # leaf open 90 deg
    return DoorGeometry("D", h, l, tip, ref)


@pytest.mark.parametrize(
    "hinge_x, latch_x, swing, expected",
    [
        (0, 36, INTO_ROOM, Handing.LH),  # hinges left, swings away
        (36, 0, INTO_ROOM, Handing.RH),  # hinges right, swings away
        (0, 36, INTO_CORR, Handing.LHR),  # hinges left, swings toward
        (36, 0, INTO_CORR, Handing.RHR),  # hinges right, swings toward
    ],
)
def test_four_handings(hinge_x, latch_x, swing, expected):
    assert compute_handing(door(hinge_x, latch_x, swing)).handing == expected


@pytest.mark.parametrize("angle_deg", [0, 37, 90, 180, 251])
@pytest.mark.parametrize("expected,hx,lx,sw", [(Handing.LH, 0, 36, 1), (Handing.RHR, 36, 0, -1)])
def test_rotation_invariant(angle_deg, expected, hx, lx, sw):
    a = math.radians(angle_deg)

    def rot(p):
        return (p[0] * math.cos(a) - p[1] * math.sin(a) + 500, p[0] * math.sin(a) + p[1] * math.cos(a) - 200)

    g = door(hx, lx, sw)
    g2 = DoorGeometry("D", rot(g.hinge), rot(g.latch), rot(g.open_tip), rot(g.reference))
    assert compute_handing(g2).handing == expected


def test_image_coordinates_y_down():
    # Same physical LH door drawn in an image (y down): flip y of every point.
    g = door(0, 36, INTO_ROOM)
    flip = lambda p: (p[0], -p[1])
    gi = DoorGeometry("D", flip(g.hinge), flip(g.latch), flip(g.open_tip), flip(g.reference), y_axis_up=False)
    assert compute_handing(gi).handing == Handing.LH


def test_partial_arc_point_is_enough():
    # Open tip at 45 deg rather than 90 still gives the swing side.
    g = DoorGeometry("D", (0, 0), (36, 0), (25.5, 25.5), CORRIDOR)
    assert compute_handing(g).handing == Handing.LH


def test_viewing_from_other_side_reverses():
    for h, l, s in [(0, 36, 1), (36, 0, 1), (0, 36, -1), (36, 0, -1)]:
        a = compute_handing(door(h, l, s, ref=(18, -60))).handing
        b = compute_handing(door(h, l, s, ref=(18, 60))).handing
        assert reverse_view(a) == b


def test_reference_on_wall_is_ambiguous():
    r = compute_handing(door(0, 36, 1, ref=(200, 1)))
    assert r.handing is None and "reference" in r.warnings[0]


def test_open_tip_on_wall_is_ambiguous():
    r = compute_handing(DoorGeometry("D", (0, 0), (36, 0), (-36, 0.5), CORRIDOR))
    assert r.handing is None


def test_radius_mismatch_warns():
    # Hinge/latch swapped by mistake: the "open tip" is far from the "hinge".
    r = compute_handing(DoorGeometry("D", (36, 0), (0, 0), (0, 36), CORRIDOR))
    assert r.warnings and "radius" in r.warnings[0]

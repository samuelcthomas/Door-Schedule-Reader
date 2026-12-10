"""Tiling: every door on a large sheet comes back exactly once, with sheet coordinates."""
import math
import random
import re

import pytest
from PIL import Image

from door_handing.models import DoorObservation, PlanExtraction
from door_handing.pipeline import evaluate
from door_handing.tiling import merge_tiles, plan_tiles
from door_handing.vision import extract_from_image

W, H = 4200, 3100
LEAF = 70  # px, about a 3'-0" leaf at 1/8" scale and 200 DPI


def _cover(boxes, w, h):
    """Every sampled pixel (including the last row/column) lies in some tile."""
    xs = list(range(0, w, 37)) + [w - 1]
    ys = list(range(0, h, 37)) + [h - 1]
    return all(any(x0 <= x < x1 and y0 <= y < y1 for x0, y0, x1, y1 in boxes) for x in xs for y in ys)


@pytest.mark.parametrize("w,h", [(4200, 3100), (1801, 1801), (5000, 1000), (1000, 1000)])
def test_tiles_cover_sheet_and_overlap(w, h):
    boxes = plan_tiles(w, h, 1800, 350)
    assert _cover(boxes, w, h)
    assert all(x1 - x0 <= 1800 and y1 - y0 <= 1800 for x0, y0, x1, y1 in boxes)
    assert max(b[2] for b in boxes) == w and max(b[3] for b in boxes) == h
    # neighbouring tiles overlap by at least the requested amount
    xs = sorted({b[0] for b in boxes})
    for a, b in zip(xs, xs[1:]):
        assert a + 1800 - b >= 350


def _truth(seed=7, n=60):
    """Doors scattered over the sheet, with a pair, a sliding door, and some on tile seams."""
    rng = random.Random(seed)
    doors = []
    seams = [1450, 2900]  # tile starts with 1800/350 tiles: 0, 1450, 2900 (last flush)
    for i in range(n):
        if i < 10:  # force some doors right on a seam
            hx, hy = seams[i % 2] + rng.randint(-40, 40), rng.randint(200, H - 200)
        else:
            hx, hy = rng.randint(150, W - 150), rng.randint(150, H - 150)
        a = rng.choice([0, 90, 180, 270])
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        latch = (hx + LEAF * ca, hy + LEAF * sa)
        side = rng.choice([1, -1])
        tip = (hx - side * LEAF * sa, hy + side * LEAF * ca)
        mid = ((hx + latch[0]) / 2, (hy + latch[1]) / 2)
        ref = (mid[0] + rng.choice([1, -1]) * 0.9 * LEAF * sa * -1, mid[1] + 0.9 * LEAF * ca)
        doors.append(dict(id=f"D{100 + i}", hinge=(hx, hy), latch=latch, tip=tip, ref=ref, anchor=mid))
    # make sure the reference point is off the wall line
    for d in doors:
        if abs(_off(d, d["ref"])) < 20:
            d["ref"] = (d["anchor"][0] - (d["tip"][0] - d["hinge"][0]), d["anchor"][1] - (d["tip"][1] - d["hinge"][1]))
    return doors


def _off(d, p):
    (hx, hy), (lx, ly) = d["hinge"], d["latch"]
    return ((lx - hx) * (p[1] - hy) - (ly - hy) * (p[0] - hx)) / LEAF


def _obs(d, dx, dy, *, cut=False, jitter=0.0, rng=None):
    j = (lambda: rng.uniform(-jitter, jitter)) if jitter else (lambda: 0.0)
    pt = lambda p: {"x": p[0] - dx + j(), "y": p[1] - dy + j()}
    return DoorObservation.model_validate(dict(
        door_id="D?" if cut else d["id"], door_type="swing", pair_group="",
        hinge=pt(d["hinge"]), latch=pt(d["latch"]), open_tip=pt(d["tip"]), reference=pt(d["ref"]),
        anchor=pt(d["anchor"]), reference_space="corridor", reference_reason="",
        read_hinge_side="unknown", read_swing="unknown",
        confidence="low" if cut else "high", notes="cut at tile edge" if cut else "",
    ))


def fake_reader(truth, rng):
    """Stands in for Claude: reports doors visible in the tile, in tile pixels.

    Doors wholly inside the tile come back exact. Doors that straddle the tile edge come
    back with a placeholder tag and wobbly points, like a real misread of a cut symbol.
    """
    def read(img, context):
        m = re.search(r"x (\d+)-(\d+), y (\d+)-(\d+)", context)
        x0, x1, y0, y1 = map(int, m.groups()) if m else (0, img.size[0], 0, img.size[1])
        out = []
        for d in truth:
            pts = [d["hinge"], d["latch"], d["tip"], d["anchor"]]
            inside = [x0 <= x < x1 and y0 <= y < y1 for x, y in pts]
            if all(inside) and x0 <= d["ref"][0] < x1 and y0 <= d["ref"][1] < y1:
                out.append(_obs(d, x0, y0))
            elif any(inside):
                out.append(_obs(d, x0, y0, cut=True, jitter=12, rng=rng))
        return PlanExtraction(image_width=img.size[0], image_height=img.size[1], doors=out)
    return read


def test_sheet_tiling_finds_each_door_once():
    truth = _truth()
    rng = random.Random(1)
    calls = []
    reader = fake_reader(truth, rng)

    def counting(img, ctx):
        calls.append(img.size)
        assert max(img.size) <= 1800  # each tile goes at full resolution
        return reader(img, ctx)

    sheet = Image.new("RGB", (W, H), "white")
    merged, size = extract_from_image(sheet, extractor=counting, workers=3)

    assert size == (W, H)
    assert len(calls) == len(plan_tiles(W, H))
    got = {d.door_id: d for d in merged.doors}
    assert len(merged.doors) == len(truth), sorted(got)
    for t in truth:
        d = got[t["id"]]  # real tag kept, placeholder copies dropped
        assert math.dist(d.hinge.t(), t["hinge"]) < 1e-6  # whole copy chosen, back in sheet coords
        assert evaluate(d).result.ok


def test_pair_leaves_not_merged_and_sliding_deduped_by_tag():
    def leaf(tag, hx, lx, tipy):
        return DoorObservation.model_validate(dict(
            door_id=tag, door_type="swing", pair_group="D001",
            hinge={"x": hx, "y": 500}, latch={"x": lx, "y": 500}, open_tip={"x": hx, "y": tipy},
            reference={"x": (hx + lx) / 2, "y": 560}, anchor={"x": (hx + lx) / 2, "y": 500},
            reference_space="Exterior", reference_reason="", read_hinge_side="unknown",
            read_swing="unknown", confidence="high", notes=""))

    def sliding(tag):
        return DoorObservation.model_validate(dict(
            door_id=tag, door_type="sliding", pair_group="", hinge=None, latch=None, open_tip=None,
            reference=None, reference_space="", reference_reason="", read_hinge_side="unknown",
            read_swing="unknown", confidence="high", notes=""))

    a = PlanExtraction(image_width=0, image_height=0, doors=[leaf("D001", 1000, 1070, 430), leaf("D001", 1140, 1070, 430), sliding("D154")])
    b = PlanExtraction(image_width=0, image_height=0, doors=[leaf("D001", 1000, 1070, 430), leaf("D001", 1140, 1070, 430), sliding("D154")])
    merged = merge_tiles([((0, 0, 1800, 1800), a), ((900, 0, 2700, 1800), b)], (2700, 1800))
    assert sorted(d.door_id for d in merged.doors) == ["D001", "D001", "D154"]
    assert not any("check the tag" in d.notes for d in merged.doors)


def test_same_tag_in_two_places_is_flagged():
    def door(x):
        return DoorObservation.model_validate(dict(
            door_id="D120", door_type="swing", pair_group="",
            hinge={"x": x, "y": 100}, latch={"x": x + 70, "y": 100}, open_tip={"x": x, "y": 30},
            reference={"x": x + 35, "y": 160}, reference_space="", reference_reason="",
            read_hinge_side="unknown", read_swing="unknown", confidence="high", notes=""))

    ext = PlanExtraction(image_width=0, image_height=0, doors=[door(100), door(900)])
    merged = merge_tiles([((0, 0, 1800, 1800), ext)], (1800, 1800))
    assert all("check the tag" in d.notes and d.confidence.value == "low" for d in merged.doors)


def test_small_image_is_not_tiled():
    calls = []

    def reader(img, ctx):
        calls.append(ctx)
        return PlanExtraction(image_width=0, image_height=0, doors=[])

    extract_from_image(Image.new("RGB", (1200, 900)), extractor=reader)
    assert calls == [""]

import pytest

from door_handing.models import DoorObservation, PlanExtraction
from door_handing.pipeline import check_pairs, evaluate


def obs(**kw):
    base = dict(
        door_id="101", door_type="swing", pair_group="",
        # image coords (y down): wall along y=100, corridor below (y > 100)
        hinge={"x": 100, "y": 100}, latch={"x": 136, "y": 100}, open_tip={"x": 100, "y": 64},
        reference={"x": 118, "y": 160}, reference_space="CORRIDOR", reference_reason="corridor",
        read_hinge_side="left", read_swing="away", confidence="high", notes="",
    )
    base.update(kw)
    return DoorObservation.model_validate(base)


def test_evaluate_agrees():
    # Viewer below the wall in an image faces up the page; +x is their right.
    rep = evaluate(obs())
    assert rep.to_dict()["handing"] == "LH" and not rep.needs_review


def test_evaluate_flags_disagreement():
    rep = evaluate(obs(read_hinge_side="right"))
    assert rep.needs_review and "hinge side disagreement" in rep.review_reasons[0]


def test_non_swing_has_no_handing():
    rep = evaluate(obs(door_type="sliding", hinge=None, latch=None, open_tip=None, reference=None))
    assert rep.result is None and not rep.needs_review


def test_missing_points_flagged():
    rep = evaluate(obs(reference=None))
    assert rep.needs_review


def test_pair_consistency():
    a = evaluate(obs(door_id="102A", pair_group="102"))
    b = evaluate(obs(door_id="102B", pair_group="102", hinge={"x": 172, "y": 100}, open_tip={"x": 172, "y": 64},
                     read_hinge_side="right"))
    check_pairs([a, b])
    assert (a.to_dict()["handing"], b.to_dict()["handing"]) == ("LH", "RH")
    assert not a.needs_review and not b.needs_review


def test_schema_builds_for_structured_output():
    from anthropic.lib._parse._transform import transform_schema

    schema = transform_schema(PlanExtraction)
    assert schema["type"] == "object"


ezdxf = pytest.importorskip("ezdxf")


def test_dxf_door(tmp_path):
    from door_handing.dxf import find_doors

    doc = ezdxf.new()
    msp = doc.modelspace()
    # Wall along y=0, corridor below. Hinge at (0,0), closed latch at (36,0),
    # leaf drawn open into the room (up), arc from 0 to 90 deg.
    msp.add_line((0, 0), (0, 36))
    msp.add_arc((0, 0), 36, 0, 90)
    msp.add_text("CORRIDOR", dxfattribs={"insert": (18, -48)})
    # Second door further along: hinge right, swings into corridor -> RHR
    msp.add_line((136, 0), (136, -36))
    msp.add_arc((136, 0), 36, 180, 270)
    p = tmp_path / "plan.dxf"
    doc.saveas(p)

    doors = find_doors(str(p), max_label_distance=500)
    assert [d.result.handing.value for d in doors] == ["LH", "RHR"]


def test_first_floor_example():
    """Points read by hand from examples/first_floor.png (A101 First Floor Plan)."""
    import json
    from pathlib import Path

    data = json.loads((Path(__file__).parent.parent / "examples/first_floor_manual.json").read_text())
    ext = PlanExtraction.model_validate(data)
    got = {d.door_id: evaluate(d).to_dict()["handing"] for d in ext.doors}
    assert all(got[f"Exam {n}"] == "RH" for n in range(1, 12))  # west bank
    assert all(got[f"Exam {n}"] == "LH" for n in (13, 14, 15))  # east bank, mirrored
    assert got["Exam 21"] == "LH"  # hinge on south jamb (confirmed on sharper tiles)


def test_a101_full_pass():
    """Hand-read A101 tiles: exam banks mirror, pairs consistent, no geometry/visual disagreements."""
    import importlib.util
    from pathlib import Path

    spec = importlib.util.spec_from_file_location("a101", Path(__file__).parent.parent / "examples/a101_manual.py")
    a101 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(a101)
    got = {}
    for tile in (3, 4, 5, 6):
        reps = [evaluate(d) for d in a101.observations(tile).doors]
        check_pairs(reps)
        for r in reps:
            assert not any("disagreement" in x or "radius" in x or "pair" in x for x in r.review_reasons), r.door_id
            got[r.door_id] = r.to_dict()["handing"]
    assert all(got[f"D1{n:02d}"] == "RH" for n in range(1, 12))
    assert all(got[f"D1{n:02d}"] == "LH" for n in range(13, 22))
    assert (got["D001-1"], got["D001-2"]) == ("LHR", "RHR")

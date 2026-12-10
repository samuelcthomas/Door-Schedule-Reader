"""Two-floor project (L1 first floor, L2 second floor): door points read by hand.

Coordinates are pixels of L1.png / L2.png (origin top-left, y down).
Reference side = approach / key side (exterior for exterior doors; the more
public side for interior doors; vestibule side for vestibule inner doors).

Run:  python project2_manual.py  -> table, out/project2_handing.csv/.json, overlays
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parents[1]))

from door_handing.models import PlanExtraction  # noqa: E402
from door_handing.overlay import draw_overlay  # noqa: E402
from door_handing.pipeline import check_pairs, evaluate  # noqa: E402

H_, M, L_ = "high", "medium", "low"

# (tag, hinge, latch, open_tip, reference, ref space, side, swing, conf, pair, note)
SWING = {
    "L1": [
        ("100B.2-W", (420, 208), (441, 208), (420, 190), (441, 178), "Exterior (airside)", "right", "toward", H_, "100B.2", "Airside vestibule 100B, exterior pair, outswing"),
        ("100B.2-E", (462, 208), (441, 208), (462, 190), (441, 178), "Exterior (airside)", "left", "toward", H_, "100B.2", "Airside vestibule 100B, exterior pair, outswing"),
        ("100B.1-W", (420, 278), (441, 278), (420, 258), (441, 245), "Vestibule 100B", "right", "toward", M, "100B.1", "Vestibule inner pair, swings into vestibule; reference = vestibule (approach from outside)"),
        ("100B.1-E", (462, 278), (441, 278), (462, 258), (441, 245), "Vestibule 100B", "left", "toward", M, "100B.1", "Vestibule inner pair, swings into vestibule; reference = vestibule (approach from outside)"),
        ("100A.2-W", (263, 589), (282, 589), (263, 611), (282, 622), "Exterior (landside)", "left", "toward", H_, "100A.2", "Landside vestibule 100A, exterior pair, outswing"),
        ("100A.2-E", (301, 589), (282, 589), (301, 611), (282, 622), "Exterior (landside)", "right", "toward", H_, "100A.2", "Landside vestibule 100A, exterior pair, outswing"),
        ("100A.1-W", (263, 518), (282, 518), (263, 540), (282, 552), "Vestibule 100A", "left", "toward", M, "100A.1", "Vestibule inner pair, swings into vestibule; reference = vestibule"),
        ("100A.1-E", (301, 518), (282, 518), (301, 540), (282, 552), "Vestibule 100A", "right", "toward", M, "100A.1", "Vestibule inner pair, swings into vestibule; reference = vestibule"),
        ("101", (550, 332), (530, 332), (550, 310), (540, 355), "Lobby 100", "right", "away", H_, "", "NSR Shared Office 101"),
        ("113", (638, 348), (638, 327), (617, 348), (660, 338), "Restroom vestibule", "left", "away", H_, "", "Owner Restroom 113"),
        ("111", (638, 352), (638, 374), (616, 352), (660, 363), "Restroom vestibule", "right", "away", H_, "", "Owner Restroom 111"),
        ("114", (683, 348), (683, 327), (705, 348), (661, 338), "Restroom vestibule", "right", "away", H_, "", "Owner Restroom 114"),
        ("112", (683, 352), (683, 374), (705, 352), (661, 363), "Restroom vestibule", "left", "away", H_, "", "Owner Restroom 112"),
        ("120", (680, 407), (680, 428), (702, 407), (660, 418), "Hallway 110", "left", "away", M, "", "Hallway 110 -> Hallway 120; corridor-to-corridor, 110 taken as more public"),
        ("120.1", (769, 235), (797, 235), (769, 208), (783, 215), "Exterior", "right", "toward", M, "", "Exterior door, north end of Hallway 120; outswing into recessed entry"),
        ("140.1-W", (762, 447), (783, 447), (762, 469), (783, 425), "Hallway 120", "right", "away", L_, "140.1", "Hallway 120 -> Hallway 140 pair; corridor-to-corridor, 120 taken as reference"),
        ("140.1-E", (803, 447), (783, 447), (803, 469), (783, 425), "Hallway 120", "left", "away", L_, "140.1", "Hallway 120 -> Hallway 140 pair; corridor-to-corridor, 120 taken as reference"),
        ("S1-1.1", (705, 449), (685, 449), (705, 470), (695, 430), "Hallway 120", "left", "away", H_, "", "Stair S1-1 from hallway"),
        ("S1-1.2", (650, 511), (629, 511), (650, 532), (640, 542), "Hallway 115", "right", "toward", H_, "", "Stair S1-1 to Hallway 115; outswing from stair"),
        ("142", (661, 570), (683, 570), (661, 548), (672, 590), "Hallway 140", "left", "away", H_, "", "Employee RR 142"),
        ("141", (753, 570), (731, 570), (753, 548), (742, 590), "Hallway 140", "right", "away", H_, "", "Employee RR 141"),
        ("143", (655, 600), (655, 579), (634, 600), (675, 590), "Hallway 140", "left", "away", H_, "", "Jan 143"),
        ("115.1", (556, 582), (577, 589), (551, 600), (575, 614), "Exterior", "left", "toward", M, "", "Exterior door in curved wall by Jan 143; outswing"),
        ("144", (797, 633), (783, 617), (781, 648), (806, 614), "Hallway 140", "left", "away", H_, "", "Elec 144 (diagonal wall)"),
        ("145", (803, 640), (818, 655), (788, 657), (830, 630), "Hallway 140", "right", "away", H_, "", "Telecom 145 (diagonal wall)"),
        ("140.2-N", (968, 738), (954, 753), (981, 752), (980, 785), "Exterior", "right", "toward", M, "140.2", "Exterior pair at SE end of Hallway 140; outswing"),
        ("140.2-S", (939, 768), (954, 753), (951, 781), (980, 785), "Exterior", "left", "toward", M, "140.2", "Exterior pair at SE end of Hallway 140; outswing"),
        ("FP-N", (900, 808), (886, 823), (911, 821), (905, 850), "Exterior", "right", "toward", M, "FP", "Fire Pump 146 exterior pair (no door tag on plan); outswing"),
        ("FP-S", (872, 838), (886, 823), (884, 850), (905, 850), "Exterior", "left", "toward", M, "FP", "Fire Pump 146 exterior pair (no door tag on plan); outswing"),
        ("131A", (1038, 787), (1063, 787), (1038, 812), (1050, 830), "Exterior", "left", "toward", H_, "", "Catering Kitchen 131A exterior door; outswing"),
        ("131.1", (815, 385), (842, 385), (815, 357), (830, 345), "Hallway 130", "right", "toward", M, "", "Kitchen Delivery/Staging 131 from Hallway 130 alcove; swings out of room"),
        ("131.2", (917, 470), (890, 470), (917, 444), (903, 492), "Catering Kitchen 131A", "right", "away", L_, "", "131 <-> 131A; swings into 131, so 131A taken as approach side"),
        ("132?", (972, 339), (972, 313), (1000, 339), (955, 326), "Hallway 130", "right", "away", M, "", "Door at east end of Hallway 130 into Cabin Prep 132 (no door tag on plan)"),
    ],
    "L2": [
        ("210 (balcony)", (271, 309), (291, 309), (271, 289), (281, 284), "Exterior Balcony 210", "right", "toward", M, "", "Lobby 200 -> Exterior Balcony 210; outswing. Tag 210 also used for the Hallway 210 door"),
        ("201", (248, 452), (248, 431), (227, 452), (270, 441), "Lobby 200", "left", "away", H_, "", "VIP Family 201"),
        ("202", (248, 463), (249, 484), (230, 467), (270, 474), "Lobby 200", "right", "away", H_, "", "VIP Conference 202"),
        ("203", (443, 512), (421, 512), (443, 533), (432, 495), "Owner Seating 200B", "left", "away", H_, "", "Owner Restroom 203"),
        ("204", (589, 500), (570, 500), (589, 520), (580, 485), "Owner Seating", "left", "away", H_, "", "Shared Sales 204"),
        ("205", (655, 460), (635, 460), (655, 440), (645, 480), "Owner Seating", "right", "away", H_, "", "NSR Office 205"),
        ("210 (hallway)", (661, 465), (661, 487), (683, 465), (640, 476), "Owner Seating", "left", "away", M, "", "Owner Seating -> Hallway 210. Duplicate tag with balcony door"),
        ("211", (665, 450), (687, 450), (665, 428), (676, 470), "Hallway 210", "left", "away", H_, "", "Employee RR 211"),
        ("212", (777, 445), (757, 445), (777, 424), (767, 465), "Hallway 210", "right", "away", H_, "", "Employee RR 212"),
        ("213", (783, 462), (805, 462), (783, 441), (794, 480), "Hallway 210", "left", "away", H_, "", "JC/Storage 213"),
        ("214", (840, 469), (840, 491), (862, 469), (820, 480), "Hallway 210", "left", "away", H_, "", "Crew Lounge 214"),
        ("S1-2", (671, 500), (691, 500), (671, 522), (681, 485), "Hallway 210", "right", "away", H_, "", "Stair S1-2"),
        ("214A", (806, 573), (827, 573), (806, 553), (816, 590), "Crew Lounge 214", "left", "away", H_, "", "Quiet Room 214A"),
        ("214B", (800, 600), (800, 580), (779, 600), (820, 590), "Crew Lounge 214", "left", "away", H_, "", "Quiet Room 214B"),
    ],
}

OTHER = [
    ("L1", "110A", "no door shown", "Stor 110A: no arc or leaf drawn"),
    ("L1", "100E", "opening, no leaf", "Recept Stor 100E: tagged opening with no leaf or arc drawn"),
    ("L1", "102", "open alcove", "Phone 102: no door"),
    ("L1", "100D", "open alcove", "Carts 100D: no door"),
    ("L1", "121", "open", "Line Service 121: open to Hallway 120, no door"),
]


def observations(sheet: str) -> PlanExtraction:
    pt = lambda p: {"x": p[0], "y": p[1]}
    doors = [dict(door_id=t, door_type="swing", pair_group=pair, hinge=pt(h), latch=pt(l), open_tip=pt(o),
                  reference=pt(r), reference_space=sp, reference_reason=note, read_hinge_side=side,
                  read_swing=sw, confidence=conf, notes=note)
             for t, h, l, o, r, sp, side, sw, conf, pair, note in SWING[sheet]]
    return PlanExtraction(image_width=0, image_height=0, doors=doors)


def main() -> None:
    out = HERE / "out"
    out.mkdir(exist_ok=True)
    rows = []
    for sheet in ("L1", "L2"):
        ext = observations(sheet)
        reps = [evaluate(d, y_axis_up=False) for d in ext.doors]
        check_pairs(reps)
        draw_overlay(str(HERE / f"{sheet}.png"), reps, str(out / f"{sheet}_overlay.png"))
        for d, rep in zip(ext.doors, reps):
            row = rep.to_dict()
            row.update(location=d.notes, sheet=sheet)
            rows.append(row)
    for sheet, tag, kind, note in OTHER:
        rows.append({"door_id": tag, "door_type": kind, "sheet": sheet, "location": note,
                     "needs_review": kind == "no door shown" or kind.startswith("opening"),
                     "review_reasons": [note] if kind == "no door shown" or kind.startswith("opening") else []})

    with (out / "project2_handing.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["floor", "door", "handing", "type", "pair", "hinge (from ref side)", "swing", "reference side",
                    "confidence", "location / note", "review"])
        for r in rows:
            w.writerow([r["sheet"], r["door_id"], r.get("handing") or "", r["door_type"], r.get("pair_group") or "",
                        r.get("hinge_side") or "", r.get("swing") or "", r.get("reference_space") or "",
                        r.get("confidence") or "", r["location"], "; ".join(r.get("review_reasons") or [])])
    (out / "project2_handing.json").write_text(json.dumps(rows, indent=1))
    for r in rows:
        flag = "  REVIEW: " + "; ".join(r["review_reasons"]) if r.get("review_reasons") else ""
        print(f"{r['sheet']} {r['door_id']:<15}{(r.get('handing') or r['door_type']):<16}{r.get('confidence') or '':<7}{flag}")


if __name__ == "__main__":
    main()

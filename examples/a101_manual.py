"""A101 First Floor Plan: door points read by hand from the four tiles in a101_tiles/.

Each entry: tag, (hinge), (latch), (open_tip), (reference), reference space,
my visual read of hinge side / swing, confidence, note.
Coordinates are pixels of that tile (origin top-left, y down).

Run:  python examples/a101_manual.py   -> table, a101_handing.csv, overlays
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))

from door_handing.models import PlanExtraction  # noqa: E402
from door_handing.overlay import draw_overlay  # noqa: E402
from door_handing.pipeline import check_pairs, evaluate  # noqa: E402

M, L_ = "medium", "low"

# (tag, hinge, latch, open_tip, reference, space, side, swing, conf, pair, note)
SWING = {
    3: [  # NW tile
        ("D111", (198, 152), (198, 186), (163, 152), (222, 169), "Exam Corridor W", "right", "away", "high", "", "Exam 11"),
        ("D110", (198, 265), (198, 298), (163, 265), (222, 281), "Exam Corridor W", "right", "away", "high", "", "Exam 10"),
        ("D109", (198, 374), (198, 408), (163, 374), (222, 391), "Exam Corridor W", "right", "away", "high", "", "Exam 9"),
        ("D108", (199, 494), (199, 529), (163, 494), (222, 511), "Exam Corridor W", "right", "away", "high", "", "Exam 8"),
        ("D107", (199, 609), (199, 644), (163, 609), (222, 626), "Exam Corridor W", "right", "away", "high", "", "Exam 7"),
        ("D106", (199, 723), (199, 758), (163, 723), (222, 740), "Exam Corridor W", "right", "away", "high", "", "Exam 6"),
        ("D143", (259, 555), (259, 519), (295, 555), (235, 537), "Exam Corridor W", "right", "away", "high", "", "BH Exam 143"),
        ("D142", (259, 660), (259, 624), (295, 660), (235, 642), "Exam Corridor W", "right", "away", "high", "", "WR Office 142"),
        ("D141", (259, 762), (259, 726), (295, 762), (235, 744), "Exam Corridor W", "right", "away", M, "", "JL Office 141"),
        ("D152", (293, 128), (293, 163), (257, 128), (240, 146), "Exam Corridor W", "left", "toward", "high", "", "Mechanical 152; outswing into corridor"),
        ("D004", (257, 120), (220, 120), (257, 84), (238, 98), "Exterior", "left", "toward", "high", "", "Exterior door, north end of Exam Corridor W (confirmed exterior)"),
        ("D151", (381, 376), (414, 376), (381, 340), (397, 400), "Charting / Procedure Corridor", "left", "away", "high", "", "Storage 151"),
        ("D153", (552, 376), (586, 376), (552, 340), (569, 400), "Procedure Corridor", "left", "away", "high", "", "Procedure Room 153"),
        ("D155", (630, 250), (630, 218), (598, 250), (655, 234), "Procedure / Staff Corridor", "left", "away", M, "", "Supply 155"),
        ("D156", (818, 198), (785, 198), (818, 162), (800, 220), "Staff Corridor", "right", "away", "high", "", "Sterilization 156"),
        ("D159", (832, 198), (866, 198), (832, 162), (850, 220), "Staff Corridor", "left", "away", "high", "", "IT 159"),
        ("D013", (781, 341), (745, 341), (781, 378), (763, 400), "Procedure Corridor", "right", "toward", M, "", "Corridor-to-corridor; Procedure Corridor is the more public side"),
        ("D008b", (743, 444), (777, 444), (743, 479), (760, 500), "Courtyard (exterior)", "left", "toward", M, "", "Courtyard door"),
        ("D008d", (720, 758), (688, 758), (720, 726), (704, 715), "Courtyard (exterior)", "left", "toward", M, "", "Courtyard door"),
    ],
    4: [  # NE tile
        ("D158", (120, 461), (86, 461), (120, 427), (103, 485), "Charting / corridor", "right", "away", M, "", "Procedure Room 158"),
        ("D161", (218, 461), (252, 461), (218, 425), (235, 485), "Charting / corridor", "left", "away", "high", "", "Dirty/Biohaz 161"),
        ("D160a", (72, 338), (72, 302), (35, 338), (45, 320), "Staff Corridor", "right", "toward", M, "", "Electrical 160a; outswing"),
        ("D160b", (285, 352), (285, 316), (321, 352), (305, 334), "Corridor by NE Stair", "left", "toward", "high", "", "Electrical 160a second door; outswing (confirmed on close-up 8.png)"),
        ("D300b", (290, 285), (325, 285), (290, 250), (307, 305), "Corridor by NE Stair", "left", "away", "high", "", "NE Stair 005 (confirmed on close-up 8.png)"),
        ("D003", (562, 236), (562, 270), (596, 236), (590, 253), "Exterior", "right", "toward", "high", "", "Secondary Staff Entrance/Exit"),
        ("D164", (423, 412), (423, 446), (458, 412), (400, 427), "Corridor / Charting 145", "left", "away", "high", "", "Staff Break Room 164"),
        ("D165", (362, 356), (362, 392), (325, 356), (385, 374), "Corridor", "right", "away", M, "", "Staff WC 165"),
        ("D120", (422, 580), (422, 615), (457, 580), (398, 597), "Exam Corridor E", "left", "away", "high", "", "Exam 20"),
        ("D119", (422, 693), (422, 727), (457, 693), (398, 710), "Exam Corridor E", "left", "away", "high", "", "Exam 19"),
        ("D140", (360, 642), (360, 607), (325, 642), (385, 625), "Exam Corridor E", "left", "away", "high", "", "BH Exam 140"),
        ("D139", (360, 745), (360, 710), (325, 745), (385, 728), "Exam Corridor E", "left", "away", "high", "", "APM Office 139"),
    ],
    6: [  # SE tile
        ("D118", (413, 35), (413, 68), (450, 35), (390, 52), "Exam Corridor E", "left", "away", "high", "", "Exam 18"),
        ("D117", (413, 145), (413, 181), (448, 145), (390, 163), "Exam Corridor E", "left", "away", "high", "", "Exam 17"),
        ("D116", (413, 262), (413, 297), (448, 262), (390, 280), "Exam Corridor E", "left", "away", "high", "", "Exam 16"),
        ("D115", (413, 375), (413, 410), (448, 375), (390, 393), "Exam Corridor E", "left", "away", "high", "", "Exam 15"),
        ("D114", (413, 490), (413, 525), (448, 490), (390, 508), "Exam Corridor E", "left", "away", "high", "", "Exam 14"),
        ("D113", (413, 605), (413, 641), (448, 605), (390, 623), "Exam Corridor E", "left", "away", "high", "", "Exam 13"),
        ("D138", (352, 72), (352, 38), (317, 72), (375, 55), "Exam Corridor E", "left", "away", "high", "", "SUD Office 138"),
        ("D137b", (353, 131), (353, 166), (370, 160), (380, 148), "Exam Corridor E", "right", "toward", M, "", "Care Team E 137; outswing"),
        ("D121", (353, 492), (353, 458), (317, 492), (380, 475), "Charting 130 / corridor", "left", "away", "high", "", "Exam 21"),
        ("D122b", (353, 558), (353, 593), (317, 558), (380, 575), "Charting 130 / corridor", "right", "away", "high", "", "Enrollment 122"),
        ("D122a", (347, 662), (315, 662), (347, 630), (331, 690), "Corridor (Eye Chart)", "right", "away", M, "", "Enrollment 122 second door"),
        ("D137a", (166, 211), (200, 211), (194, 227), (183, 240), "Corridor south of Care Team E", "left", "toward", M, "", "Care Team E 137; outswing"),
        ("D166", (147, 273), (112, 273), (147, 307), (130, 250), "Corridor north of Lab WC", "left", "away", "high", "", "Lab WC 166"),
        ("D129", (325, 273), (291, 273), (325, 308), (308, 250), "Corridor north of Meds", "left", "away", "high", "", "Meds 129"),
        ("D167", (150, 428), (150, 393), (115, 428), (170, 410), "Vitals 128 / Check Out Corridor E", "left", "away", "high", "", "Staff WC 167"),
        ("D124b", (153, 437), (153, 474), (118, 437), (170, 455), "Check Out Corridor E", "right", "away", "high", "", "Copy"),
        ("D123c", (206, 601), (172, 601), (206, 637), (189, 650), "Entrance-side corridor (south)", "right", "toward", M, "", "Check Out Corridor E; reference = public entrance side"),
        ("D170", (203, 760), (170, 760), (203, 725), (187, 735), "Corridor (north)", "left", "toward", "high", "", "Women's WC 170; outswing"),
        ("D171", (244, 760), (277, 760), (244, 725), (260, 735), "Corridor (north)", "right", "toward", "high", "", "Men's WC 171; outswing"),
        ("D174", (485, 760), (520, 760), (514, 742), (502, 730), "Main Staff Entrance 002", "right", "toward", M, "", "Water 174; outswing"),
    ],
    5: [  # SW tile
        ("D105", (392, 78), (392, 112), (357, 78), (415, 95), "Exam Corridor W", "right", "away", "high", "", "Exam 5"),
        ("D104", (392, 192), (392, 227), (357, 192), (415, 210), "Exam Corridor W", "right", "away", "high", "", "Exam 4"),
        ("D103", (392, 307), (392, 342), (357, 307), (415, 325), "Exam Corridor W", "right", "away", "high", "", "Exam 3"),
        ("D102", (392, 421), (392, 456), (357, 421), (415, 438), "Exam Corridor W", "right", "away", "high", "", "Exam 2"),
        ("D101", (392, 535), (392, 570), (357, 535), (415, 553), "Exam Corridor W", "right", "away", "high", "", "Exam 1"),
        ("D112", (452, 382), (452, 418), (487, 382), (430, 400), "Exam Corridor W", "left", "away", "high", "", "Exam 12"),
        ("D100b", (452, 484), (452, 520), (487, 484), (430, 502), "Exam Corridor W", "left", "away", "high", "", "Enrollment 100"),
        ("D100a", (460, 590), (494, 590), (460, 556), (477, 610), "Corridor (Eye Chart)", "left", "away", M, "", "Enrollment 100 second door"),
        ("D132", (481, 200), (515, 200), (481, 235), (498, 180), "Corridor north of Meds", "right", "away", "high", "", "Meds 132"),
        ("D169", (656, 200), (690, 200), (656, 235), (673, 180), "Corridor north of Lab WC", "right", "away", "high", "", "Lab WC 169"),
        ("D168", (652, 357), (652, 322), (687, 357), (630, 340), "Vitals 131 / Check Out Corridor W", "right", "away", "high", "", "Staff WC 168"),
        ("D124a", (652, 369), (652, 403), (688, 369), (630, 386), "Check Out Corridor W", "left", "away", "high", "", "Copy"),
        ("D123d", (599, 528), (633, 528), (599, 564), (616, 580), "Entrance Corridor (south)", "left", "toward", M, "", "Check Out Corridor W; reference = public entrance side"),
        ("D001-1", (351, 606), (351, 640), (319, 606), (310, 623), "Exterior", "left", "toward", "high", "D001", "Main Entrance pair, north leaf"),
        ("D001-2", (351, 675), (351, 640), (319, 675), (310, 658), "Exterior", "right", "toward", "high", "D001", "Main Entrance pair, south leaf"),
        ("D123a-1", (455, 606), (455, 640), (420, 606), (400, 623), "Main Entrance vestibule 001", "left", "toward", M, "D123a", "Vestibule inner pair, north leaf"),
        ("D123a-2", (455, 675), (455, 640), (420, 675), (400, 658), "Main Entrance vestibule 001", "right", "toward", M, "D123a", "Vestibule inner pair, south leaf"),
        ("D300a", (590, 687), (556, 687), (590, 653), (573, 660), "Entrance Corridor", "left", "toward", "high", "", "SW Stair 003; outswing into corridor (confirmed on close-up 9.png)"),
        ("D136a", (640, 138), (606, 138), (610, 155), (623, 170), "Lab Corridor", "right", "toward", "high", "", "Care Team W 136; outswing"),
        ("D136b", (452, 58), (452, 92), (436, 88), (425, 75), "Exam Corridor W", "left", "toward", M, "", "Care Team W 136; outswing"),
        ("D135c", (997, 140), (1031, 140), (997, 104), (1014, 165), "Lab Corridor", "left", "away", M, "", "Care Team Pod 135"),
        ("D173", (1005, 200), (968, 200), (977, 216), (987, 180), "Lab Waiting / corridor", "left", "away", M, "", "JC 173"),
        ("D127", (845, 200), (878, 200), (845, 236), (861, 180), "Lab Corridor", "right", "away", "high", "", "Lab 127"),
    ],
    7: [  # Main Staff Entrance close-up (a101_tiles/7.png)
        ("D002", (355, 121), (355, 193), (430, 121), (420, 157), "Exterior", "right", "toward", "high", "", "Main Staff Entrance exterior door; outswing"),
        ("D123b", (122, 120), (122, 195), (196, 122), (175, 157), "Main Staff Entrance vestibule 002", "right", "toward", M, "", "Vestibule inner door; arc is faint. Reference = vestibule (approach side), as for D123a"),
        ("D172", (108, 310), (30, 310), (108, 390), (70, 280), "Corridor (north)", "left", "away", M, "", "ADA WC 172; inswing"),
    ],

}

# Doors with no handing (or that I could not resolve from these tiles).
OTHER = [
    ("D150", "bifold", "Dirty 150; type confirmed by user"),
    ("D149", "bifold", "Clean 149; type confirmed by user"),
    ("D162", "bifold", "Clean 162; type confirmed by user"),
    ("D163", "bifold", "Receiving 163; type confirmed by user"),
    ("D007", "bifold", "Receiving exterior; type confirmed by user"),
    ("D154", "sliding", "Care Management 154; type confirmed by user"),
    ("D157", "sliding", "Nurse Office 157; type confirmed by user"),
    ("D135a", "sliding", "Care Team W / Pod; leaf drawn in wall line; type confirmed by user"),
    ("D135b", "sliding", "Care Team E / Pod; leaf drawn in wall line; type confirmed by user"),
    ("D125a", "sliding", "Med Recs 125; type confirmed by user"),
    ("D125b", "sliding", "Med Recs 125; type confirmed by user"),
    ("D160c", "swing - not drawn", "ATS 160b; swing door confirmed but no leaf/arc on the plan, so handing cannot be read. Get it from the door schedule or ask the architect to add it"),
]


def observations(tile: int) -> PlanExtraction:
    doors = []
    for tag, h, l, o, r, space, side, swing, conf, pair, note in SWING[tile]:
        pt = lambda p: {"x": p[0], "y": p[1]}
        doors.append(dict(
            door_id=tag, door_type="swing", pair_group=pair,
            hinge=pt(h), latch=pt(l), open_tip=pt(o), reference=pt(r),
            reference_space=space, reference_reason=note,
            read_hinge_side=side, read_swing=swing, confidence=conf, notes=note,
        ))
    return PlanExtraction(image_width=0, image_height=0, doors=doors)


def main() -> None:
    rows = []
    for tile in (3, 4, 6, 5, 7):
        ext = observations(tile)
        reps = [evaluate(d, y_axis_up=False) for d in ext.doors]
        check_pairs(reps)
        draw_overlay(str(HERE / f"a101_tiles/{tile}.png"), reps, str(HERE / f"a101_tiles/{tile}_overlay.png"))
        for d, rep in zip(ext.doors, reps):
            row = rep.to_dict()
            row["location"] = d.notes
            row["tile"] = tile
            rows.append(row)
    for tag, kind, note in OTHER:
        rows.append({"door_id": tag, "door_type": kind, "handing": None, "location": note,
                     "needs_review": kind not in ("bifold", "sliding"), "review_reasons": [note] if kind not in ("bifold", "sliding") else []})

    rows.sort(key=lambda r: r["door_id"])
    out = HERE / "a101_handing.csv"
    with out.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["door", "handing", "type", "hinge (from ref side)", "swing", "reference side", "confidence", "location / note", "review"])
        for r in rows:
            w.writerow([r["door_id"], r.get("handing") or "", r["door_type"], r.get("hinge_side") or "",
                        r.get("swing") or "", r.get("reference_space") or "", r.get("confidence") or "",
                        r["location"], "; ".join(r.get("review_reasons") or [])])
    (HERE / "a101_handing.json").write_text(json.dumps(rows, indent=1))
    for r in rows:
        flag = " REVIEW: " + "; ".join(r["review_reasons"]) if r.get("review_reasons") else ""
        print(f"{r['door_id']:<9}{(r.get('handing') or r['door_type']):<9}{r.get('confidence') or '':<7}{r['location']}{flag}")


if __name__ == "__main__":
    main()

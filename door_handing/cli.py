"""Command line: door-handing image|dxf <file> [options]."""
from __future__ import annotations

import argparse
import json
import sys


def _print_table(rows: list[dict]) -> None:
    print(f"{'DOOR':<14}{'HANDING':<9}{'HINGE':<7}{'SWING':<8}{'REFERENCE':<22}REVIEW")
    for r in rows:
        print(
            f"{r['door_id']:<14}{r.get('handing') or '-':<9}{r.get('hinge_side') or '-':<7}"
            f"{r.get('swing') or '-':<8}{(r.get('reference_space') or '')[:21]:<22}"
            f"{'; '.join(r.get('review_reasons') or [])}"
        )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="door-handing")
    sub = ap.add_subparsers(dest="cmd", required=True)

    im = sub.add_parser("image", help="raster plan (PNG/JPG/PDF) via Claude vision")
    im.add_argument("path")
    im.add_argument("--reference-rule", help="project convention for the reference side")
    im.add_argument("--page", type=int, default=0, help="PDF page index")
    im.add_argument("--overlay", help="write an annotated PNG for review")
    im.add_argument("--json", help="write results to this JSON file")
    im.add_argument("--tile", dest="tile", action="store_true", default=None, help="always split the sheet into tiles")
    im.add_argument("--no-tile", dest="tile", action="store_false", help="never tile (shrinks large sheets)")
    im.add_argument("--tile-size", type=int, default=1800, help="tile edge in px (default 1800)")
    im.add_argument("--overlap", type=int, default=350,
                    help="tile overlap in px; must exceed a door symbol plus its tag (default 350)")
    im.add_argument("--dpi", type=int, default=200, help="PDF render resolution (default 200)")
    im.add_argument("--workers", type=int, default=4, help="tiles read at once (default 4)")

    dx = sub.add_parser("dxf", help="CAD plan (DXF), no model call")
    dx.add_argument("path")
    dx.add_argument("--reference-pattern", default=r"CORR|HALL|LOBBY|EXTERIOR|OUTSIDE")
    dx.add_argument("--min-width", type=float, default=18.0)
    dx.add_argument("--max-width", type=float, default=60.0)
    dx.add_argument("--json")

    a = ap.parse_args(argv)

    if a.cmd == "image":
        from .pipeline import check_pairs, evaluate
        from .vision import DEFAULT_REFERENCE_RULE, extract_doors

        def progress(done: int, total: int) -> None:
            print(f"  read tile {done}/{total}", file=sys.stderr)

        extraction, _ = extract_doors(
            a.path, a.reference_rule or DEFAULT_REFERENCE_RULE, page=a.page,
            tile=a.tile, tile_size=a.tile_size, overlap=a.overlap, dpi=a.dpi,
            workers=a.workers, on_progress=progress,
        )
        reports = [evaluate(d, y_axis_up=False) for d in extraction.doors]
        check_pairs(reports)
        rows = [r.to_dict() for r in reports]
        if a.overlay:
            from .overlay import draw_overlay

            draw_overlay(a.path, reports, a.overlay, page=a.page, dpi=a.dpi)
    else:
        from .dxf import find_doors

        rows = []
        for d in find_doors(a.path, a.reference_pattern, a.min_width, a.max_width):
            row = d.result.to_dict() if d.result else {"door_id": d.door_id, "handing": None}
            row["reference_space"] = d.reference_label or ""
            reasons = list(row.get("warnings", []))
            if d.issue:
                reasons.append(d.issue)
            row["review_reasons"] = reasons
            rows.append(row)

    _print_table(rows)
    if a.json:
        with open(a.json, "w") as f:
            json.dump(rows, f, indent=2)
    return 1 if any(r.get("review_reasons") or not r.get("handing") for r in rows if r.get("door_type", "swing") == "swing") else 0


if __name__ == "__main__":
    sys.exit(main())

# door-handing

Works out door handing (LH / RH / LHR / RHR) from floor plans.

## How it works

1. **Extract**: find four points for each door leaf:
   hinge (the centre of the swing arc), latch (the free edge when closed), open tip (the free edge when open), and a point in the reference-side space.
   - Raster/PDF plans: Claude vision (`claude-opus-5-5`) returns these as structured JSON.
   - DXF plans: geometric heuristics (arc + leaf line + nearest room label). No model call.
2. **Compute**: `door_handing.geometry` works out the handing from the points with plain vector maths. The model never chooses the handing itself.
3. **Cross-check**: the model also gives its own left/right and toward/away read. If that disagrees with the geometry, or confidence is low, a point is missing, a pair of leaves doesn't match, or the radius is off, the door is marked for review.

## Full sheets (tiling)

A full sheet exported at 150-200 DPI is several thousand pixels across. Shrinking it to one
image makes door tags unreadable, so the image reader tiles large sheets automatically:

- The sheet is cut into overlapping tiles (default 1800 px with 350 px overlap). Each tile is
  read at full resolution, and up to four tiles are read at once.
- Points are shifted back into sheet coordinates. Each door seen in more than one tile is
  merged, keeping the copy farthest from a tile edge, since a copy near an edge may be cut off.
- A tag read at two different places on the sheet is flagged for review.

The overlap must be wider than a door symbol plus its tag. At 1/8" = 1'-0" and 200 DPI a
3'-0" leaf is about 75 px, so the default is generous. For larger-scale plans or higher DPI,
raise `--overlap`.

```bash
door-handing image A101.pdf --dpi 200 --overlay review.png --json doors.json
door-handing image big_sheet.png --tile-size 1600 --overlap 400 --workers 4
door-handing image crop.png --no-tile        # one call, shrinking if needed
```

## Convention (ANSI/BHMA)

Stand on the reference side (exterior, corridor or secure side) and face the door:

| Hinges | Swings | Handing |
|---|---|---|
| left  | away from you | LH |
| right | away from you | RH |
| left  | toward you    | LHR |
| right | toward you    | RHR |

The same door seen from the other side reads LH↔RHR and RH↔LHR (`reverse_view`).

## Usage

```bash
pip install -e ".[dxf,pdf,dev]"
export ANTHROPIC_API_KEY=...
door-handing image plan.png --overlay review.png --json doors.json \
  --reference-rule "Corridor side; exterior side for exterior doors"
door-handing dxf plan.dxf --reference-pattern "CORR|HALL|EXTERIOR"
pytest
```

The command exits with code 1 when any swing door still needs review.

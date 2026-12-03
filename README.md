# door-handing

Works out door handing (LH / RH / LHR / RHR) from floor plans.

## How it works

1. **Extract**: find four points for each door leaf:
   hinge (the centre of the swing arc), latch (the free edge when closed), open tip (the free edge when open), and a point in the reference-side space.
   - Raster/PDF plans: Claude vision (`claude-opus-5-5`) returns these as structured JSON.
   - DXF plans: geometric heuristics (arc + leaf line + nearest room label). No model call.
2. **Compute**: `door_handing.geometry` works out the handing from the points with plain vector maths. The model never chooses the handing itself.
3. **Cross-check**: the model also gives its own left/right and toward/away read. If that disagrees with the geometry, or confidence is low, a point is missing, a pair of leaves doesn't match, or the radius is off, the door is marked for review.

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

"""Combine extractor observations with the geometry core and cross-check."""
from __future__ import annotations

from dataclasses import dataclass, field

from .geometry import DoorGeometry, HandingResult, compute_handing
from .models import DoorObservation, DoorType


@dataclass
class DoorReport:
    door_id: str
    door_type: str
    pair_group: str
    result: HandingResult | None
    reference_space: str = ""
    confidence: str = ""
    needs_review: bool = False
    review_reasons: list[str] = field(default_factory=list)
    points: dict | None = None

    def to_dict(self) -> dict:
        return {
            "door_id": self.door_id,
            "door_type": self.door_type,
            "pair_group": self.pair_group,
            "handing": self.result.handing.value if self.result and self.result.handing else None,
            "hinge_side": self.result.hinge_side if self.result else None,
            "swing": self.result.swing if self.result else None,
            "reference_space": self.reference_space,
            "confidence": self.confidence,
            "needs_review": self.needs_review,
            "review_reasons": self.review_reasons,
            "points": self.points,
        }


def evaluate(obs: DoorObservation, y_axis_up: bool = False) -> DoorReport:
    rep = DoorReport(
        door_id=obs.door_id,
        door_type=obs.door_type.value,
        pair_group=obs.pair_group,
        result=None,
        reference_space=obs.reference_space,
        confidence=obs.confidence.value,
    )
    if obs.door_type != DoorType.swing:
        return rep  # no handing for sliding/pocket/etc.

    missing = [n for n in ("hinge", "latch", "open_tip", "reference") if getattr(obs, n) is None]
    if missing:
        rep.needs_review = True
        rep.review_reasons.append(f"missing points: {', '.join(missing)}")
        return rep

    rep.points = {n: getattr(obs, n).t() for n in ("hinge", "latch", "open_tip", "reference")}
    res = compute_handing(
        DoorGeometry(
            obs.door_id,
            obs.hinge.t(),
            obs.latch.t(),
            obs.open_tip.t(),
            obs.reference.t(),
            y_axis_up=y_axis_up,
        )
    )
    rep.result = res
    rep.review_reasons.extend(res.warnings)

    if res.ok:
        # Cross-check the geometry against the model's independent visual read.
        if obs.read_hinge_side.value != "unknown" and obs.read_hinge_side.value != res.hinge_side:
            rep.review_reasons.append(
                f"hinge side disagreement: geometry={res.hinge_side}, visual read={obs.read_hinge_side.value}"
            )
        if obs.read_swing.value != "unknown" and obs.read_swing.value != res.swing:
            rep.review_reasons.append(
                f"swing disagreement: geometry={res.swing}, visual read={obs.read_swing.value}"
            )
    if obs.confidence.value == "low":
        rep.review_reasons.append(f"low extractor confidence: {obs.notes or obs.reference_reason}")

    rep.needs_review = bool(rep.review_reasons) or not res.ok
    return rep


def check_pairs(reports: list[DoorReport]) -> None:
    """Both leaves of a pair should swing the same way with hinges on opposite jambs."""
    groups: dict[str, list[DoorReport]] = {}
    for r in reports:
        if r.pair_group and r.result and r.result.ok:
            groups.setdefault(r.pair_group, []).append(r)
    for gid, leaves in groups.items():
        if len(leaves) != 2:
            continue
        a, b = leaves
        if a.result.swing != b.result.swing or a.result.hinge_side == b.result.hinge_side:
            for r in leaves:
                r.needs_review = True
                r.review_reasons.append(f"pair {gid}: leaves are inconsistent ({a.result.handing.value}/{b.result.handing.value})")

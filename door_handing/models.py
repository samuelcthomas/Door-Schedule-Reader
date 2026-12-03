"""Schemas for what the extractor reports. Used as Claude structured output."""
from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class Pt(BaseModel):
    x: float
    y: float

    def t(self) -> tuple[float, float]:
        return (self.x, self.y)


class DoorType(str, Enum):
    swing = "swing"  # single swinging leaf, or one leaf of a pair
    sliding = "sliding"
    pocket = "pocket"
    bifold = "bifold"
    revolving = "revolving"
    opening = "opening"  # cased opening, no leaf
    unknown = "unknown"


class SideRead(str, Enum):
    left = "left"
    right = "right"
    unknown = "unknown"


class SwingRead(str, Enum):
    away = "away"
    toward = "toward"
    unknown = "unknown"


class Confidence(str, Enum):
    high = "high"
    medium = "medium"
    low = "low"


class DoorObservation(BaseModel):
    door_id: str = Field(description="Door tag/number as printed on the plan, or a positional name like 'D?-near-stair-2' if untagged")
    door_type: DoorType
    pair_group: str = Field(description="Shared id for the two leaves of a double door; empty string for single doors")
    hinge: Pt | None = Field(description="Pixel location of the hinge pivot = centre of the swing arc")
    latch: Pt | None = Field(description="Pixel location of the leaf's free edge in the CLOSED position (arc end lying on the wall/frame line)")
    open_tip: Pt | None = Field(description="Pixel location of the leaf's free edge in the OPEN position (arc end where the drawn leaf line ends)")
    reference: Pt | None = Field(description="A pixel point clearly inside the reference-side space, roughly one leaf-width straight out from the door centre")
    reference_space: str = Field(description="Name of the space on the reference side, e.g. 'CORRIDOR 101' or 'EXTERIOR'")
    reference_reason: str = Field(description="Why that side is the reference side under the stated convention")
    read_hinge_side: SideRead = Field(description="Your own visual read: standing in the reference space facing the door, are the hinges on your left or right?")
    read_swing: SwingRead = Field(description="Your own visual read: does the leaf swing away from or toward a person standing in the reference space?")
    confidence: Confidence
    notes: str = Field(description="Anything unusual: obscured arc, overlapping symbols, both sides are rooms, cut off at the image edge, etc.")
    anchor: Pt | None = Field(default=None, description="Pixel location of the centre of the door opening. Give it for EVERY door, including sliding/bifold/pocket doors and openings")


class PlanExtraction(BaseModel):
    image_width: int
    image_height: int
    doors: list[DoorObservation]

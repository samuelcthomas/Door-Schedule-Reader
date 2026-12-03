"""Door handing from floor plans.

Pipeline: an extractor (Claude vision for raster plans, or a DXF parser for
CAD files) locates four points per door leaf; a deterministic geometry core
turns those points into an ANSI/BHMA handing. The model never decides the
handing on its own -- it only reports what it sees, and its qualitative read
is cross-checked against the geometry.
"""
from .geometry import DoorGeometry, Handing, HandingResult, compute_handing

__all__ = ["DoorGeometry", "Handing", "HandingResult", "compute_handing"]

"""Plain data containers that get passed between the workers.

A TrailCamPhoto starts out holding just a file path. Each worker fills in
its part (StampReader -> date/temp, AnimalDetector -> detections, PhotoSorter
-> sorted_paths) and passes the same object along.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

NO_DETECTION = "no_detection"
NEEDS_REVIEW = "needs_review"


@dataclass
class Detection:
    """One animal found in a photo."""
    species: str
    confidence: float                    # 0.0 - 1.0
    bbox: tuple[int, int, int, int]      # xmin, ymin, xmax, ymax in pixels


@dataclass
class TrailCamPhoto:
    """Everything we know about one trail camera photo."""
    path: Path
    taken_at: datetime | None = None
    temperature_f: int | None = None
    camera_id: str | None = None
    habitat: str | None = None
    detections: list[Detection] = field(default_factory=list)
    annotated_path: Path | None = None
    sorted_paths: list[Path] = field(default_factory=list)
    stamp_text: str = ""                 # raw OCR text, kept for debugging
    infrared: bool = False               # black-and-white night photo (set by the pipeline)

    @property
    def filename(self) -> str:
        return self.path.name

    @property
    def has_animals(self) -> bool:
        return bool(self.detections)

    @property
    def species(self) -> list[str]:
        """Unique species in the photo, most confident first."""
        return self.species_above(0.0)

    def species_above(self, threshold: float) -> list[str]:
        """Unique species with at least one detection at `threshold` or higher, most confident first."""
        best: dict[str, float] = {}
        for d in self.detections:
            if d.confidence >= threshold:
                best[d.species] = max(best.get(d.species, 0.0), d.confidence)
        return sorted(best, key=best.get, reverse=True)

    @property
    def primary_species(self) -> str:
        """The most confidently detected species, or NO_DETECTION."""
        return self.species[0] if self.detections else NO_DETECTION

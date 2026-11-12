"""All settings in one place. main.py builds a Config from command-line arguments."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class StampSettings:
    """How to read the info strip at the bottom of the photo.

    TODO: tune these for your camera brand. Open a photo, check what fraction
    of the height the strip takes up, and what format the date/time/temp use.
    """
    crop_fraction: float = 0.07          # bottom 7% of the image holds the strip
    upscale: int = 3                     # enlarge the strip before OCR (helps accuracy)
    date_order: str = "MDY"              # "MDY" (10/14/2026) or "DMY" (14/10/2026)
    tesseract_cmd: str | None = None     # full path to tesseract.exe if it's not on PATH


@dataclass
class Config:
    model_path: Path
    source_dir: Path
    output_dir: Path = Path("output")
    threshold: float = 0.5
    sort_mode: str = "copy"              # "copy" (safe) or "move"
    multi_species: str = "primary"       # "primary", "all", or "multiple" (see sorter.py)
    dry_run: bool = False                # sorter only reports what it would do
    camera_id: str | None = None         # from --camera
    habitat: str | None = None           # from --habitat
    stamp: StampSettings = field(default_factory=StampSettings)

    @property
    def annotated_dir(self) -> Path:
        return self.output_dir / "annotated"

    @property
    def sorted_dir(self) -> Path:
        return self.output_dir / "sorted"

    @property
    def csv_path(self) -> Path:
        return self.output_dir / "detections.csv"

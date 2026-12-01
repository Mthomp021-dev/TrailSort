"""All settings in one place. main.py (command line) and gui.py (window) both build a Config."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp"}
SORT_MODES = ("copy", "move")
MULTI_MODES = ("primary", "all", "multiple")
DATE_ORDERS = ("MDY", "DMY")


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
    threshold: float = 0.5               # detections at or above this are sorted automatically
    review_threshold: float = 0.1        # between this and `threshold` -> needs_review folder
    review_night: bool = True            # infrared photos with an animal -> needs_review folder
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

    def problems(self) -> list[str]:
        """Reasons this config can't be run. An empty list means it's good to go."""
        errors = []
        if not self.model_path.is_file():
            errors.append(f"Model file not found: {self.model_path}")
        if not self.source_dir.is_dir():
            errors.append(f"Source folder not found: {self.source_dir}")
        elif self.output_dir.resolve() == self.source_dir.resolve():
            errors.append("Output folder must be different from the source folder")
        if not 0 < self.threshold <= 1:
            errors.append(f"Confidence threshold must be between 0 and 1 (got {self.threshold})")
        if not 0 < self.review_threshold <= 1:
            errors.append(f"Review threshold must be between 0 and 1 (got {self.review_threshold})")
        if not 0 < self.stamp.crop_fraction < 1:
            errors.append(f"Crop fraction must be between 0 and 1 (got {self.stamp.crop_fraction})")
        if self.stamp.tesseract_cmd and not Path(self.stamp.tesseract_cmd).is_file():
            errors.append(f"Tesseract program not found: {self.stamp.tesseract_cmd}")
        return errors

"""Files photos into one folder per species, creating folders as needed.

multi_species controls photos with more than one species:
  "primary"  - file under the most confidently detected species only
  "all"      - put a copy in every species folder present
  "multiple" - file under a "multiple" folder
Photos with no detections always go to "no_detection".

Photos go to "needs_review" instead of a species folder when:
  - no detection reaches `threshold` (the model saw something but isn't sure), or
  - `review_night` is on and it's a black-and-white infrared photo with an
    animal in it (the model mislabels these most often)
Detections below `threshold` never decide a species folder.
"""
from __future__ import annotations

import logging
import re
import shutil
from pathlib import Path

from records import NEEDS_REVIEW, NO_DETECTION, TrailCamPhoto

log = logging.getLogger(__name__)

SORT_MODES = {"copy", "move"}
MULTI_MODES = {"primary", "all", "multiple"}


class PhotoSorter:
    def __init__(self, sorted_dir: Path, mode: str = "copy",
                 multi_species: str = "primary", dry_run: bool = False,
                 threshold: float = 0.0, review_night: bool = False):
        if mode not in SORT_MODES:
            raise ValueError(f"mode must be one of {SORT_MODES}")
        if multi_species not in MULTI_MODES:
            raise ValueError(f"multi_species must be one of {MULTI_MODES}")
        self.sorted_dir = Path(sorted_dir)
        self.mode = mode
        self.multi_species = multi_species
        self.dry_run = dry_run
        self.threshold = threshold
        self.review_night = review_night

    def sort(self, photo: TrailCamPhoto) -> list[Path]:
        folders = self.destination_folders(photo)
        placed: list[Path] = []

        for i, folder in enumerate(folders):
            dest_dir = self.sorted_dir / folder
            dest = dest_dir / photo.filename

            if dest.exists():
                if photo.path.exists() and dest.stat().st_size == photo.path.stat().st_size:
                    log.debug("%s already in %s, skipping", photo.filename, folder)
                    placed.append(dest)
                    continue
                dest = self._unique_path(dest)   # different file with the same name

            if self.dry_run:
                log.info("[dry run] would %s %s -> %s", self.mode, photo.filename, dest)
                placed.append(dest)
                continue

            dest_dir.mkdir(parents=True, exist_ok=True)   # creates new species folders
            is_last = i == len(folders) - 1
            if self.mode == "move" and is_last:           # copy to the others first, move last
                shutil.move(str(photo.path), dest)
            else:
                shutil.copy2(photo.path, dest)            # copy2 keeps the original timestamps
            placed.append(dest)

        photo.sorted_paths = placed
        return placed

    def review_reason(self, photo: TrailCamPhoto) -> str:
        """Why the photo needs a person to check it, or "" if it can be sorted automatically."""
        if not photo.detections:
            return ""
        if not photo.species_above(self.threshold):
            return "low confidence"
        if self.review_night and photo.infrared:
            return "night photo"
        return ""

    def destination_folders(self, photo: TrailCamPhoto) -> list[str]:
        species = photo.species_above(self.threshold)
        if not photo.detections:
            folders = [NO_DETECTION]
        elif self.review_reason(photo):
            folders = [NEEDS_REVIEW]
        elif self.multi_species == "primary" or len(species) == 1:
            folders = [species[0]]
        elif self.multi_species == "all":
            folders = species
        else:
            folders = ["multiple"]
        return [self._safe_name(f) for f in folders]

    @staticmethod
    def _safe_name(name: str) -> str:
        """Turn a class name like 'White-tailed Deer' into a safe folder name."""
        return re.sub(r"[^\w\-]+", "_", name.strip()).strip("_").lower() or "unknown"

    @staticmethod
    def _unique_path(path: Path) -> Path:
        n = 1
        while True:
            candidate = path.with_name(f"{path.stem}_{n}{path.suffix}")
            if not candidate.exists():
                return candidate
            n += 1

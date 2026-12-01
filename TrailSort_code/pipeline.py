"""Ties the workers together: read stamp -> detect -> log -> sort, for every photo."""
from __future__ import annotations

import logging
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from threading import Event
from typing import Callable

import cv2

from config import IMAGE_EXTENSIONS, Config
from csv_logger import CsvLogger
from detector import AnimalDetector
from records import NEEDS_REVIEW, TrailCamPhoto
from sorter import PhotoSorter
from stamp_reader import StampReader

log = logging.getLogger(__name__)


# Infrared night photos are black and white, so their average colour saturation
# is near 0 (0-2 on our cameras); daytime photos measure 13 or more.
INFRARED_MAX_SATURATION = 6


def looks_infrared(image) -> bool:
    small = cv2.resize(image, (320, 180))[:162]         # skip the info strip at the bottom
    return cv2.cvtColor(small, cv2.COLOR_BGR2HSV)[..., 1].mean() < INFRARED_MAX_SATURATION


@dataclass
class RunSummary:
    threshold: float = 0.0
    photos: int = 0
    empty: int = 0
    review: int = 0
    failed: int = 0
    csv_path: Path | None = None
    detections: Counter = field(default_factory=Counter)   # species -> total animals
    photos_with: Counter = field(default_factory=Counter)  # species -> photos it appears in

    def add(self, photo: TrailCamPhoto, folders: list[str]) -> None:
        """Count a photo. Photos sent to needs_review aren't counted under a species."""
        self.photos += 1
        if not photo.detections:
            self.empty += 1
            return
        if NEEDS_REVIEW in folders:
            self.review += 1
            return
        for d in photo.detections:
            if d.confidence >= self.threshold:
                self.detections[d.species] += 1
        for s in photo.species_above(self.threshold):
            self.photos_with[s] += 1

    def report(self) -> str:
        lines = ["", "===== Detection summary ====="]
        for species, total in self.detections.most_common():
            lines.append(f"{species:<20} {total:>5} detections in {self.photos_with[species]:>5} photos")
        if not self.detections:
            lines.append("No animals detected.")
        lines.append(f"Photos processed: {self.photos}   empty: {self.empty}   "
                     f"needs review: {self.review}   failed: {self.failed}")
        return "\n".join(lines)


def find_images(folder: Path) -> list[Path]:
    return sorted(p for p in folder.iterdir()
                  if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS)


def process_folder(config: Config,
                   on_progress: Callable[[int, int], None] | None = None,
                   stop: Event | None = None) -> RunSummary:
    """Run every photo in config.source_dir through the pipeline.

    on_progress(done, total) is called before each photo and once at the end; setting the `stop`
    event ends the run after the current photo. Both are optional; the GUI uses them.
    """
    paths = find_images(config.source_dir)
    log.info("Found %d photos in %s", len(paths), config.source_dir)

    # detect down to the review cutoff; the sorter decides what is confident enough
    detector = AnimalDetector(config.model_path, min(config.threshold, config.review_threshold))
    reader = StampReader(config.stamp)
    sorter = PhotoSorter(config.sorted_dir, config.sort_mode, config.multi_species,
                         config.dry_run, config.threshold, config.review_night)
    summary = RunSummary(threshold=config.threshold)

    with CsvLogger(config.csv_path) as csv_log:
        summary.csv_path = csv_log.csv_path
        for n, path in enumerate(paths, start=1):
            if stop is not None and stop.is_set():
                log.warning("Stopped by user after %d of %d photos", n - 1, len(paths))
                break
            if on_progress is not None:
                on_progress(n - 1, len(paths))
            image = cv2.imread(str(path))      # read once, shared by reader and detector
            if image is None:
                log.warning("Could not open %s, skipping", path.name)
                summary.failed += 1
                continue

            photo = TrailCamPhoto(path=path, camera_id=config.camera_id, habitat=config.habitat,
                                  infrared=looks_infrared(image))
            try:
                reader.read(photo, image)
                detector.detect(photo, image, config.annotated_dir)
                folders = sorter.destination_folders(photo)
                reason = sorter.review_reason(photo)
                csv_log.log(photo, folders, reason)
                sorter.sort(photo)              # last, because "move" removes the original
            except Exception:
                log.exception("Failed on %s", path.name)
                summary.failed += 1
                continue

            summary.add(photo, folders)
            found = ", ".join(f"{d.species} {d.confidence:.0%}" for d in photo.detections) or "nothing"
            if reason:
                found += f" -> needs review ({reason})"
            when = photo.taken_at.strftime("%Y-%m-%d %H:%M") if photo.taken_at else "no date"
            temp = f"{photo.temperature_f}F" if photo.temperature_f is not None else "no temp"
            log.info("[%d/%d] %s (%s, %s): %s", n, len(paths), path.name, when, temp, found)
        else:   # loop finished without being stopped
            if on_progress is not None:
                on_progress(len(paths), len(paths))

    return summary

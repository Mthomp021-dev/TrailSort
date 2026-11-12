"""Ties the workers together: read stamp -> detect -> log -> sort, for every photo."""
from __future__ import annotations

import logging
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import cv2

from config import Config
from csv_logger import CsvLogger
from detector import AnimalDetector
from records import TrailCamPhoto
from sorter import PhotoSorter
from stamp_reader import StampReader

log = logging.getLogger(__name__)

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp"}


@dataclass
class RunSummary:
    photos: int = 0
    empty: int = 0
    failed: int = 0
    detections: Counter = field(default_factory=Counter)   # species -> total animals
    photos_with: Counter = field(default_factory=Counter)  # species -> photos it appears in

    def add(self, photo: TrailCamPhoto) -> None:
        self.photos += 1
        if not photo.detections:
            self.empty += 1
        for d in photo.detections:
            self.detections[d.species] += 1
        for s in photo.species:
            self.photos_with[s] += 1

    def report(self) -> str:
        lines = ["", "===== Detection summary ====="]
        for species, total in self.detections.most_common():
            lines.append(f"{species:<20} {total:>5} detections in {self.photos_with[species]:>5} photos")
        if not self.detections:
            lines.append("No animals detected.")
        lines.append(f"Photos processed: {self.photos}   empty: {self.empty}   failed: {self.failed}")
        return "\n".join(lines)


def find_images(folder: Path) -> list[Path]:
    return sorted(p for p in folder.iterdir()
                  if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS)


def process_folder(config: Config) -> RunSummary:
    paths = find_images(config.source_dir)
    log.info("Found %d photos in %s", len(paths), config.source_dir)

    detector = AnimalDetector(config.model_path, config.threshold)
    reader = StampReader(config.stamp)
    sorter = PhotoSorter(config.sorted_dir, config.sort_mode,
                         config.multi_species, config.dry_run)
    summary = RunSummary()

    with CsvLogger(config.csv_path) as csv_log:
        for n, path in enumerate(paths, start=1):
            image = cv2.imread(str(path))      # read once, shared by reader and detector
            if image is None:
                log.warning("Could not open %s, skipping", path.name)
                summary.failed += 1
                continue

            photo = TrailCamPhoto(path=path, camera_id=config.camera_id, habitat=config.habitat)
            try:
                reader.read(photo, image)
                detector.detect(photo, image, config.annotated_dir)
                csv_log.log(photo)
                sorter.sort(photo)              # last, because "move" removes the original
            except Exception:
                log.exception("Failed on %s", path.name)
                summary.failed += 1
                continue

            summary.add(photo)
            found = ", ".join(f"{d.species} {d.confidence:.0%}" for d in photo.detections) or "nothing"
            when = photo.taken_at.strftime("%Y-%m-%d %H:%M") if photo.taken_at else "no date"
            temp = f"{photo.temperature_f}F" if photo.temperature_f is not None else "no temp"
            log.info("[%d/%d] %s (%s, %s): %s", n, len(paths), path.name, when, temp, found)

    return summary

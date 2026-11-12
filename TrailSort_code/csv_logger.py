"""Writes one CSV row per detection (or one row for a photo with no animals)."""
from __future__ import annotations

import csv
from pathlib import Path

from records import NO_DETECTION, TrailCamPhoto

COLUMNS = ["file", "camera_id", "habitat", "date", "time", "temperature_f", "species",
           "confidence", "xmin", "ymin", "xmax", "ymax", "annotated_file", "ocr_text"]


class CsvLogger:
    """Use as a context manager so the file is always closed:

        with CsvLogger(path) as logger:
            logger.log(photo)
    """

    def __init__(self, csv_path: Path):
        self.csv_path = Path(csv_path)
        self._file = None
        self._writer = None

    def __enter__(self) -> "CsvLogger":
        self.csv_path.parent.mkdir(parents=True, exist_ok=True)
        is_new = not self.csv_path.exists() or self.csv_path.stat().st_size == 0
        # append mode, so re-runs add to the existing log instead of wiping it
        self._file = open(self.csv_path, "a", newline="", encoding="utf-8")
        self._writer = csv.writer(self._file)
        if is_new:
            self._writer.writerow(COLUMNS)
        return self

    def __exit__(self, *exc) -> None:
        if self._file:
            self._file.close()

    #populates the variables from the photo infomation
    def log(self, photo: TrailCamPhoto) -> None:
        date = photo.taken_at.strftime("%Y-%m-%d") if photo.taken_at else ""
        time = photo.taken_at.strftime("%H:%M:%S") if photo.taken_at else ""
        temp = photo.temperature_f if photo.temperature_f is not None else ""
        annotated = photo.annotated_path.name if photo.annotated_path else ""
        common = [photo.filename, photo.camera_id or "", photo.habitat or "", date, time, temp]
        tail = [annotated, photo.stamp_text]

        #case: no detection
        #
        if not photo.detections:
            self._writer.writerow(common + [NO_DETECTION, "", "", "", "", ""] + tail)
        for d in photo.detections:
            self._writer.writerow(common + [d.species, f"{d.confidence:.3f}", *d.bbox] + tail)

        self._file.flush()   # rows survive even if the run is interrupted

"""Runs the YOLO model on a photo and saves a copy with boxes drawn."""
from __future__ import annotations

import logging
from pathlib import Path

import cv2
import numpy as np

from records import Detection, TrailCamPhoto

log = logging.getLogger(__name__)


class AnimalDetector:
    def __init__(self, model_path: Path, threshold: float = 0.5):
        # Imported here so the rest of the project (and the tests) don't need
        # ultralytics/PyTorch installed just to import this module.
        from ultralytics import YOLO

        log.info("Loading model %s", model_path)
        self.model = YOLO(str(model_path), task="detect")   # loaded once, reused for every photo
        self.labels = self.model.names
        self.threshold = threshold

    def detect(self, photo: TrailCamPhoto, image: np.ndarray,
               annotated_dir: Path | None = None) -> TrailCamPhoto:
        """Fill photo.detections and (optionally) save an annotated copy."""
        results = self.model(image, conf=self.threshold, verbose=False)[0]

        for box in results.boxes:
            xmin, ymin, xmax, ymax = box.xyxy[0].cpu().numpy().astype(int)
            photo.detections.append(Detection(
                species=self.labels[int(box.cls.item())],
                confidence=float(box.conf.item()),
                bbox=(int(xmin), int(ymin), int(xmax), int(ymax)),
            ))

        if annotated_dir is not None:
            annotated_dir.mkdir(parents=True, exist_ok=True)
            out_path = annotated_dir / photo.filename
            # results.plot() draws boxes + "species confidence" labels for us
            if cv2.imwrite(str(out_path), results.plot()):
                photo.annotated_path = out_path
            else:
                log.warning("Could not save annotated copy of %s", photo.filename)

        return photo

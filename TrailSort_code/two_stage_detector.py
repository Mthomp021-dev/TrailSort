"""Two-stage detector: MegaDetector finds the animal, our YOLO model names it.

Stage 1, MegaDetector (https://github.com/agentmorris/MegaDetector) finds any
animal, person or vehicle in the photo but doesn't know the species.
Stage 2, our YOLO model (e.g. best.pt from v6) names the species.

For each MegaDetector box:
    person                -> "human"
    vehicle               -> "vehicle"
    animal + a YOLO box overlapping it -> YOLO's species
    animal + no YOLO box  -> "unknown_animal" (goes to its own folder for review)
If MegaDetector finds nothing, the photo is empty, even if YOLO drew a box.
This catches animals our model wasn't trained on and stops YOLO from
calling a person or a turkey "elk".

It works like AnimalDetector in detector.py (same constructor arguments and
detect() method), so the app can use it by changing one import in pipeline.py:

    from two_stage_detector import TwoStageDetector as AnimalDetector

It also runs on its own, without the rest of the app:

    python two_stage_detector.py --model best.pt --source "path/to/photos"

That prints each photo's result and writes two_stage_results.csv.

Needs: pip install megadetector  (downloads the MegaDetector v5a weights,
about 280 MB, the first time it runs).
"""
from __future__ import annotations

import argparse
import csv
import logging
from pathlib import Path

import cv2
import numpy as np

from records import Detection, TrailCamPhoto

log = logging.getLogger(__name__)

UNKNOWN_ANIMAL = "unknown_animal"
MD_LABELS = {"1": "animal", "2": "person", "3": "vehicle"}
BOX_COLORS = {"human": (255, 255, 255), "vehicle": (128, 128, 128),
              UNKNOWN_ANIMAL: (0, 165, 255)}      # BGR; species boxes are green
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp"}


def iou(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> float:
    """Overlap of two (xmin, ymin, xmax, ymax) boxes: 0 = none, 1 = identical."""
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


class TwoStageDetector:
    def __init__(self, model_path: Path, threshold: float = 0.25,
                 md_threshold: float = 0.2, min_iou: float = 0.3,
                 md_model: str = "MDV5A"):
        """
        threshold:    minimum YOLO confidence to accept its species name.
                      Below it, the animal is "unknown_animal".
        md_threshold: minimum MegaDetector confidence to count a box at all.
        min_iou:      how much a YOLO box must overlap a MegaDetector box to
                      name it.
        """
        # Imported here so the rest of the project (and the tests) don't need
        # ultralytics/PyTorch/MegaDetector installed just to import this module.
        from megadetector.detection.run_detector import load_detector
        from ultralytics import YOLO

        log.info("Loading species model %s", model_path)
        self.model = YOLO(str(model_path), task="detect")
        self.labels = self.model.names
        log.info("Loading MegaDetector %s", md_model)
        self.megadetector = load_detector(md_model)
        self.threshold = threshold
        self.md_threshold = md_threshold
        self.min_iou = min_iou

    def _megadetector_boxes(self, image: np.ndarray) -> list[tuple[str, float, tuple]]:
        """[(animal/person/vehicle, confidence, pixel box)] from MegaDetector."""
        from PIL import Image

        h, w = image.shape[:2]
        rgb = Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
        result = self.megadetector.generate_detections_one_image(
            rgb, detection_threshold=self.md_threshold)
        boxes = []
        for d in result.get("detections") or []:
            x, y, bw, bh = d["bbox"]                     # normalized x, y, width, height
            box = (int(x * w), int(y * h), int((x + bw) * w), int((y + bh) * h))
            boxes.append((MD_LABELS.get(d["category"], "animal"), float(d["conf"]), box))
        return boxes

    def _yolo_boxes(self, image: np.ndarray) -> list[tuple[str, float, tuple]]:
        """[(species, confidence, pixel box)] from our YOLO model."""
        results = self.model(image, conf=self.threshold, verbose=False)[0]
        boxes = []
        for box in results.boxes:
            xmin, ymin, xmax, ymax = box.xyxy[0].cpu().numpy().astype(int)
            boxes.append((self.labels[int(box.cls.item())], float(box.conf.item()),
                          (int(xmin), int(ymin), int(xmax), int(ymax))))
        return boxes

    def detect(self, photo: TrailCamPhoto, image: np.ndarray,
               annotated_dir: Path | None = None) -> TrailCamPhoto:
        """Fill photo.detections and (optionally) save an annotated copy."""
        yolo_boxes = self._yolo_boxes(image)
        named: list[Detection] = []
        unnamed: list[tuple[float, tuple]] = []

        for kind, md_conf, md_box in self._megadetector_boxes(image):
            if kind == "person":
                photo.detections.append(Detection("human", md_conf, md_box))
            elif kind == "vehicle":
                photo.detections.append(Detection("vehicle", md_conf, md_box))
            else:
                # Most confident YOLO box that overlaps this animal names it.
                matches = [(conf, species) for species, conf, box in yolo_boxes
                           if iou(md_box, box) >= self.min_iou]
                if matches:
                    conf, species = max(matches)
                    named.append(Detection(species, conf, md_box))
                else:
                    unnamed.append((md_conf, md_box))

        # Herds: the model often names only some animals in a group. If it
        # named any animal in this photo, the rest get that species too;
        # otherwise they're unknown.
        best = max(named, key=lambda d: d.confidence, default=None)
        for md_conf, md_box in unnamed:
            if best is not None:
                named.append(Detection(best.species, best.confidence, md_box))
            else:
                named.append(Detection(UNKNOWN_ANIMAL, md_conf, md_box))
        photo.detections.extend(named)

        if annotated_dir is not None:
            annotated_dir.mkdir(parents=True, exist_ok=True)
            out_path = annotated_dir / photo.filename
            if cv2.imwrite(str(out_path), self._draw(image, photo.detections)):
                photo.annotated_path = out_path
            else:
                log.warning("Could not save annotated copy of %s", photo.filename)

        return photo

    @staticmethod
    def _draw(image: np.ndarray, detections: list[Detection]) -> np.ndarray:
        out = image.copy()
        thick = max(2, image.shape[1] // 600)
        for d in detections:
            color = BOX_COLORS.get(d.species, (0, 200, 0))
            x1, y1, x2, y2 = d.bbox
            cv2.rectangle(out, (x1, y1), (x2, y2), color, thick)
            cv2.putText(out, f"{d.species} {d.confidence:.2f}", (x1, max(30, y1 - 10)),
                        cv2.FONT_HERSHEY_SIMPLEX, thick / 2.5, color, thick)
        return out


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description="Run MegaDetector + our species model on a folder of photos.")
    p.add_argument("--model", required=True, type=Path, help="YOLO species model, e.g. best.pt")
    p.add_argument("--source", required=True, type=Path, help="Folder of photos (subfolders included)")
    p.add_argument("--output", default=Path("two_stage_output"), type=Path,
                   help="Where annotated photos and the CSV go (default: two_stage_output)")
    p.add_argument("--thresh", default=0.25, type=float, help="Species model confidence (default 0.25)")
    p.add_argument("--md-thresh", default=0.2, type=float, help="MegaDetector confidence (default 0.2)")
    p.add_argument("--no-annotate", action="store_true", help="Don't save photos with boxes drawn")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    paths = sorted(f for f in args.source.rglob("*") if f.suffix.lower() in IMAGE_EXTENSIONS)
    if not paths:
        raise SystemExit(f"No photos found in {args.source}")
    detector = TwoStageDetector(args.model, args.thresh, args.md_thresh)
    args.output.mkdir(parents=True, exist_ok=True)
    annotated_dir = None if args.no_annotate else args.output / "annotated"

    counts: dict[str, int] = {}
    with open(args.output / "two_stage_results.csv", "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["file", "result", "all_detections"])
        for n, path in enumerate(paths, 1):
            image = cv2.imread(str(path))
            if image is None:
                log.warning("Could not read %s", path)
                continue
            photo = detector.detect(TrailCamPhoto(path=path), image, annotated_dir)
            result = photo.species[0] if photo.detections else "empty"
            details = "; ".join(f"{d.species} {d.confidence:.2f}" for d in photo.detections)
            writer.writerow([str(path.relative_to(args.source)), result, details])
            counts[result] = counts.get(result, 0) + 1
            print(f"[{n}/{len(paths)}] {path.name}: {result}  {details}")

    print("\n===== Photos by result =====")
    for result, n in sorted(counts.items(), key=lambda kv: -kv[1]):
        print(f"{result:<20} {n:>5}")
    print(f"Results written to {args.output / 'two_stage_results.csv'}")


if __name__ == "__main__":
    main()

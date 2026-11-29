"""
unknown_check.py - flag "unknown" animals using feature-vector distance.

How it works
------------
1. BUILD: For every labeled box in your training set, crop the animal, run it
   through your trained YOLO model's backbone to get a feature vector
   ("embedding"), and average the vectors per species -> one "prototype" per
   class (a "typical deer", "typical elk", ...). It also records how similar
   the real training examples are to their own prototype, and sets a
   per-class threshold from that.

2. CHECK: For each new detection, crop it, get its embedding, and compare it
   to the prototype of the class YOLO predicted. If it is less similar than
   almost all real training examples of that class were, flag it UNKNOWN,
   even if YOLO's confidence is high.

Usage
-----
  # once, after training (uses your YOLO-format train set)
  python unknown_animals/unknown_check.py build --weights runs/detect/v4/weights/best.pt \
      --images datasets/trailcam_v4/images/train \
      --labels datasets/trailcam_v4/labels/train

  # on new photos
  python unknown_animals/unknown_check.py check --weights runs/detect/v4/weights/best.pt \
      --source new_photos/ --out unknown_animals/unknown_results.csv

Requires: ultralytics, opencv-python, numpy  (all come with ultralytics)
"""

import argparse
import csv
import json
from pathlib import Path

import cv2
import numpy as np
from ultralytics import YOLO

IMG_EXTS = {".jpg", ".jpeg", ".png", ".bmp"}
HERE = Path(__file__).parent          # files live next to this script
PROTO_FILE = HERE / "prototypes.npz"
META_FILE = HERE / "prototypes_meta.json"


# ---------- helpers ----------

def crop(img, x1, y1, x2, y2, pad=0.1):
    """Crop a box from an image with a little padding, clipped to the image."""
    h, w = img.shape[:2]
    bw, bh = x2 - x1, y2 - y1
    x1 = max(0, int(x1 - pad * bw)); y1 = max(0, int(y1 - pad * bh))
    x2 = min(w, int(x2 + pad * bw)); y2 = min(h, int(y2 + pad * bh))
    if x2 - x1 < 8 or y2 - y1 < 8:
        return None
    return img[y1:y2, x1:x2]


def embed(model, crops, imgsz):
    """Return L2-normalized embeddings (N x D) for a list of BGR crops."""
    if not crops:
        return np.empty((0, 0), dtype=np.float32)
    vecs = model.embed(crops, imgsz=imgsz, verbose=False)
    arr = np.stack([v.detach().cpu().numpy().ravel() for v in vecs]).astype(np.float32)
    arr /= np.linalg.norm(arr, axis=1, keepdims=True) + 1e-8
    return arr


def iter_images(folder):
    for p in sorted(Path(folder).rglob("*")):
        if p.suffix.lower() in IMG_EXTS:
            yield p


# ---------- build ----------

def build(args):
    model = YOLO(args.weights)
    names = model.names  # {0: 'elk', 1: 'deer', 2: 'bear'}
    per_class = {i: [] for i in names}

    for img_path in iter_images(args.images):
        label_path = Path(args.labels) / (img_path.stem + ".txt")
        if not label_path.exists():
            continue  # background image, no boxes
        img = cv2.imread(str(img_path))
        if img is None:
            continue
        h, w = img.shape[:2]
        crops, classes = [], []
        for line in label_path.read_text().split("\n"):
            parts = line.split()
            if len(parts) < 5:
                continue
            c, cx, cy, bw, bh = int(parts[0]), *map(float, parts[1:5])
            x1, y1 = (cx - bw / 2) * w, (cy - bh / 2) * h
            x2, y2 = (cx + bw / 2) * w, (cy + bh / 2) * h
            cr = crop(img, x1, y1, x2, y2)
            if cr is not None:
                crops.append(cr); classes.append(c)
        for c, v in zip(classes, embed(model, crops, args.imgsz)):
            per_class[c].append(v)

    protos, meta = {}, {"percentile": args.percentile, "classes": {}}
    for c, vecs in per_class.items():
        if len(vecs) < 5:
            print(f"  skipping '{names[c]}': only {len(vecs)} examples")
            continue
        vecs = np.stack(vecs)
        proto = vecs.mean(axis=0)
        proto /= np.linalg.norm(proto) + 1e-8          # the averaged "typical" vector
        sims = vecs @ proto                              # cosine similarity of each example
        thresh = float(np.percentile(sims, args.percentile))
        protos[str(c)] = proto
        meta["classes"][str(c)] = {
            "name": names[c], "n": len(vecs), "threshold": thresh,
            "sim_mean": float(sims.mean()), "sim_min": float(sims.min()),
        }
        print(f"  {names[c]:>14}: n={len(vecs):4d}  mean sim={sims.mean():.3f}  "
              f"threshold (p{args.percentile})={thresh:.3f}")

    np.savez(PROTO_FILE, **protos)
    Path(META_FILE).write_text(json.dumps(meta, indent=2))
    print(f"Saved {PROTO_FILE} and {META_FILE}")


# ---------- check ----------

def check(args):
    model = YOLO(args.weights)
    protos = dict(np.load(PROTO_FILE))
    meta = json.loads(Path(META_FILE).read_text())["classes"]

    rows = []
    for img_path in iter_images(args.source):
        img = cv2.imread(str(img_path))
        if img is None:
            continue
        # Detect at the size the model was trained at (1280 for v2-v4)
        res = model.predict(img, conf=args.conf, imgsz=args.det_imgsz, verbose=False)[0]
        boxes = res.boxes
        if boxes is None or len(boxes) == 0:
            rows.append([img_path.name, "", "", "", "", "EMPTY"])
            continue
        crops, keep = [], []
        for b in boxes:
            x1, y1, x2, y2 = b.xyxy[0].tolist()
            cr = crop(img, x1, y1, x2, y2)
            if cr is not None:
                crops.append(cr); keep.append(b)
        for b, v in zip(keep, embed(model, crops, args.imgsz)):
            c = str(int(b.cls)); conf = float(b.conf)
            name = model.names[int(c)]
            if c not in protos:
                rows.append([img_path.name, name, f"{conf:.2f}", "", "", "NO_PROTOTYPE"])
                continue
            sim = float(v @ protos[c])
            thresh = meta[c]["threshold"]
            verdict = name if sim >= thresh else "UNKNOWN"
            rows.append([img_path.name, name, f"{conf:.2f}", f"{sim:.3f}",
                         f"{thresh:.3f}", verdict])
            flag = "  <-- flagged" if verdict == "UNKNOWN" else ""
            print(f"{img_path.name}: YOLO={name} conf={conf:.2f} sim={sim:.3f}{flag}")

    with open(args.out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["image", "yolo_class", "yolo_conf", "similarity", "threshold", "verdict"])
        w.writerows(rows)
    print(f"Wrote {args.out}")


# ---------- cli ----------

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("build", help="compute per-class prototype vectors")
    b.add_argument("--weights", required=True)
    b.add_argument("--images", required=True, help="training images folder")
    b.add_argument("--labels", required=True, help="YOLO-format labels folder")
    b.add_argument("--imgsz", type=int, default=224, help="crop size for embedding")
    b.add_argument("--percentile", type=float, default=5,
                   help="threshold = this percentile of training similarities (lower = fewer flags)")

    c = sub.add_parser("check", help="flag detections far from their class prototype")
    c.add_argument("--weights", required=True)
    c.add_argument("--source", required=True, help="folder of new images")
    c.add_argument("--conf", type=float, default=0.25)
    c.add_argument("--imgsz", type=int, default=224, help="crop size for embedding")
    c.add_argument("--det_imgsz", type=int, default=1280,
                   help="photo size for detection (must match training, 1280 for v4)")
    c.add_argument("--out", default=str(HERE / "unknown_results.csv"))

    args = ap.parse_args()
    build(args) if args.cmd == "build" else check(args)

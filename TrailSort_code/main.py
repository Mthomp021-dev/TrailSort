"""Command-line entry point.

Example:
    python main.py --model best.pt --source "C:/TrailCam/SD_card" --dry-run
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from config import Config, StampSettings


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Detect, log and sort trail camera photos.")
    p.add_argument("--model", required=True, type=Path, help="YOLO model file, e.g. best.pt")
    p.add_argument("--source", required=True, type=Path, help="Folder of trail camera photos")
    p.add_argument("--output", default=Path("output"), type=Path,
                   help="Where annotated copies, sorted folders and the CSV go (default: output)")
    p.add_argument("--thresh", default=0.5, type=float, help="Minimum confidence (default: 0.5)")
    p.add_argument("--mode", default="copy", choices=["copy", "move"],
                   help="Copy photos into species folders (default) or move them")
    p.add_argument("--multi", default="primary", choices=["primary", "all", "multiple"],
                   help="How to sort photos with more than one species (default: primary)")
    p.add_argument("--dry-run", action="store_true", help="Show where photos would go without copying")
    p.add_argument("--crop", default=0.07, type=float, help="Fraction of image height holding the info strip")
    p.add_argument("--date-order", default="MDY", choices=["MDY", "DMY"], help="Date format on the stamp")
    p.add_argument("--tesseract", default=None, help="Path to tesseract.exe if not on PATH")
    p.add_argument("--verbose", action="store_true", help="Show extra debugging output")
    #csv line argument inputs
    p.add_argument("--habitat", default=None, type=str, help="Habitat info of the source input")
    p.add_argument("--camera", default=None, type=str, help="Camera identification number info of the source input")

    return p.parse_args()

def main() -> int:
    args = parse_args()
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(levelname)s: %(message)s")
    # ultralytics is chatty at DEBUG level; keep it quiet
    logging.getLogger("ultralytics").setLevel(logging.WARNING)

    if not args.model.is_file():
        logging.error("Model file not found: %s", args.model)
        return 1
    if not args.source.is_dir():
        logging.error("Source folder not found: %s", args.source)
        return 1
    if args.output.resolve() == args.source.resolve():
        logging.error("--output must be different from --source")
        return 1

    config = Config(
        model_path=args.model,
        source_dir=args.source,
        output_dir=args.output,
        threshold=args.thresh,
        sort_mode=args.mode,
        multi_species=args.multi,
        dry_run=args.dry_run,
        stamp=StampSettings(crop_fraction=args.crop, date_order=args.date_order,
                            tesseract_cmd=args.tesseract),
        habitat=args.habitat,
        camera_id=args.camera,

    )

    from pipeline import process_folder   # imported late so --help works without ultralytics
    try:
        summary = process_folder(config)
    except KeyboardInterrupt:
        logging.warning("Interrupted - rows logged so far are saved in %s", config.csv_path)
        return 130

    print(summary.report())
    print(f"CSV log: {config.csv_path.resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

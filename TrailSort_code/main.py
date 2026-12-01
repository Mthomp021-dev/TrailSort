"""Entry point: opens the window, or runs from the command line.

Examples:
    python main.py                                   # opens the GUI
    python main.py --gui --model best_V3.pt          # opens the GUI with fields pre-filled
    python main.py --model best.pt --source "C:/TrailCam/SD_card" --dry-run   # command line
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from config import DATE_ORDERS, MULTI_MODES, SORT_MODES, Config, StampSettings


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Detect, log and sort trail camera photos. "
                    "Run with no arguments (or with --gui) to open the graphical interface.")
    p.add_argument("--gui", action="store_true",
                   help="Open the graphical interface; any other options given pre-fill its fields")
    p.add_argument("--model", default=None, type=Path, help="YOLO model file, e.g. best.pt (required without --gui)")
    p.add_argument("--source", default=None, type=Path, help="Folder of trail camera photos (required without --gui)")
    p.add_argument("--output", default=Path("output"), type=Path,
                   help="Where annotated copies, sorted folders and the CSV go (default: output)")
    p.add_argument("--thresh", default=0.5, type=float,
                   help="Confidence needed to sort a photo automatically (default: 0.5)")
    p.add_argument("--review-min", default=0.1, type=float,
                   help="Photos whose best guess is between this and --thresh go to needs_review "
                        "(default: 0.1; set it equal to --thresh to turn this off)")
    p.add_argument("--no-review-night", action="store_true",
                   help="Sort night (infrared) photos like any other instead of sending them to needs_review")
    p.add_argument("--mode", default="copy", choices=SORT_MODES,
                   help="Copy photos into species folders (default) or move them")
    p.add_argument("--multi", default="primary", choices=MULTI_MODES,
                   help="How to sort photos with more than one species (default: primary)")
    p.add_argument("--dry-run", action="store_true", help="Show where photos would go without copying")
    p.add_argument("--crop", default=0.07, type=float, help="Fraction of image height holding the info strip")
    p.add_argument("--date-order", default="MDY", choices=DATE_ORDERS, help="Date format on the stamp")
    p.add_argument("--tesseract", default=None, help="Path to tesseract.exe if not on PATH")
    p.add_argument("--verbose", action="store_true", help="Show extra debugging output")
    # values written into every CSV row
    p.add_argument("--habitat", default=None, type=str, help="Habitat info of the source input")
    p.add_argument("--camera", default=None, type=str, help="Camera identification number info of the source input")
    return p


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = build_parser()
    args = p.parse_args(argv)
    if not args.gui and (args.model is None or args.source is None):
        p.error("--model and --source are required (or use --gui)")
    return args


def config_from_args(args: argparse.Namespace) -> Config:
    return Config(
        model_path=args.model,
        source_dir=args.source,
        output_dir=args.output,
        threshold=args.thresh,
        review_threshold=args.review_min,
        review_night=not args.no_review_night,
        sort_mode=args.mode,
        multi_species=args.multi,
        dry_run=args.dry_run,
        stamp=StampSettings(crop_fraction=args.crop, date_order=args.date_order,
                            tesseract_cmd=args.tesseract),
        habitat=args.habitat,
        camera_id=args.camera,
    )


def setup_logging(verbose: bool, handler: logging.Handler | None = None) -> None:
    """Shared by the command line and the GUI (which passes its own handler)."""
    logging.basicConfig(level=logging.DEBUG if verbose else logging.INFO,
                        format="%(levelname)s: %(message)s",
                        handlers=[handler] if handler else None, force=True)
    # ultralytics is chatty at DEBUG level; keep it quiet
    logging.getLogger("ultralytics").setLevel(logging.WARNING)


def run_cli(args: argparse.Namespace) -> int:
    setup_logging(args.verbose)
    config = config_from_args(args)
    problems = config.problems()
    for problem in problems:
        logging.error(problem)
    if problems:
        return 1

    from pipeline import process_folder   # imported late so --help works without ultralytics
    try:
        summary = process_folder(config)
    except KeyboardInterrupt:
        logging.warning("Interrupted - rows logged so far are saved in %s", config.csv_path)
        return 130

    print(summary.report())
    print(f"CSV log: {(summary.csv_path or config.csv_path).resolve()}")
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    args = parse_args(argv or ["--gui"])     # no arguments at all -> open the window
    if args.gui:
        from gui import run_gui
        return run_gui(args)
    return run_cli(args)


if __name__ == "__main__":
    sys.exit(main())

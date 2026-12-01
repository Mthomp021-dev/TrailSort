import csv
from datetime import datetime
from pathlib import Path

from csv_logger import COLUMNS, CsvLogger
from records import Detection, TrailCamPhoto


def read_rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_one_row_per_detection_and_empty_row(tmp_path):
    csv_path = tmp_path / "out" / "detections.csv"
    two_deer = TrailCamPhoto(Path("a.jpg"), datetime(2026, 10, 14, 5, 42), 45,
                             detections=[Detection("deer", 0.91, (1, 2, 3, 4)),
                                         Detection("deer", 0.72, (5, 6, 7, 8))])
    empty = TrailCamPhoto(Path("b.jpg"))

    with CsvLogger(csv_path) as log:
        log.log(two_deer)
        log.log(empty)

    rows = read_rows(csv_path)
    assert len(rows) == 3
    assert rows[0]["date"] == "2026-10-14" and rows[0]["time"] == "05:42:00"
    assert rows[0]["temperature_f"] == "45" and rows[0]["confidence"] == "0.910"
    assert rows[2]["species"] == "no_detection" and rows[2]["date"] == ""


def test_header_written_once_across_runs(tmp_path):
    csv_path = tmp_path / "detections.csv"
    for _ in range(2):
        with CsvLogger(csv_path) as log:
            log.log(TrailCamPhoto(Path("a.jpg")))
    lines = csv_path.read_text(encoding="utf-8").splitlines()
    assert lines[0] == ",".join(COLUMNS)
    assert len(lines) == 3      # header + one row per run

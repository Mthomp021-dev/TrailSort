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


def test_sorted_folder_and_review_reason_columns(tmp_path):
    csv_path = tmp_path / "detections.csv"
    unsure = TrailCamPhoto(Path("c.jpg"), detections=[Detection("bear", 0.2, (1, 2, 3, 4))])
    with CsvLogger(csv_path) as log:
        log.log(unsure, ["needs_review"], "low confidence")
    row = read_rows(csv_path)[0]
    assert row["sorted_to"] == "needs_review" and row["review_reason"] == "low confidence"


def test_old_csv_is_left_alone(tmp_path):
    csv_path = tmp_path / "detections.csv"
    old_text = "file,species\nx.jpg,deer\n"
    csv_path.write_text(old_text, encoding="utf-8")
    with CsvLogger(csv_path) as log:
        log.log(TrailCamPhoto(Path("a.jpg")))
    assert log.csv_path == tmp_path / "detections_2.csv"
    assert csv_path.read_text(encoding="utf-8") == old_text
    assert read_rows(log.csv_path)[0]["file"] == "a.jpg"

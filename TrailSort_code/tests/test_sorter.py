"""Tests for PhotoSorter. pytest's tmp_path gives each test its own empty folder."""
from pathlib import Path

import pytest

from records import Detection, TrailCamPhoto
from sorter import PhotoSorter


def make_photo(folder: Path, name="IMG_0001.JPG", species=()) -> TrailCamPhoto:
    """Create a small fake photo file plus a TrailCamPhoto for it."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_bytes(b"fake image data")
    photo = TrailCamPhoto(path=path)
    for s, conf in species:
        photo.detections.append(Detection(s, conf, (0, 0, 10, 10)))
    return photo


def test_creates_species_folder_and_copies(tmp_path):
    photo = make_photo(tmp_path / "src", species=[("deer", 0.9)])
    sorter = PhotoSorter(tmp_path / "sorted")
    placed = sorter.sort(photo)
    assert placed == [tmp_path / "sorted" / "deer" / "IMG_0001.JPG"]
    assert placed[0].exists()
    assert photo.path.exists()               # copy mode keeps the original


def test_empty_photo_goes_to_no_detection(tmp_path):
    photo = make_photo(tmp_path / "src")
    placed = PhotoSorter(tmp_path / "sorted").sort(photo)
    assert placed[0].parent.name == "no_detection"


@pytest.mark.parametrize("mode, expected", [
    ("primary", ["elk"]),
    ("all", ["elk", "deer"]),
    ("multiple", ["multiple"]),
])
def test_multi_species_modes(tmp_path, mode, expected):
    photo = make_photo(tmp_path / "src", species=[("deer", 0.6), ("elk", 0.95)])
    placed = PhotoSorter(tmp_path / "sorted", multi_species=mode).sort(photo)
    assert [p.parent.name for p in placed] == expected


def test_move_removes_original(tmp_path):
    photo = make_photo(tmp_path / "src", species=[("turkey", 0.8)])
    PhotoSorter(tmp_path / "sorted", mode="move").sort(photo)
    assert not photo.path.exists()
    assert (tmp_path / "sorted" / "turkey" / "IMG_0001.JPG").exists()


def test_dry_run_changes_nothing(tmp_path):
    photo = make_photo(tmp_path / "src", species=[("deer", 0.9)])
    PhotoSorter(tmp_path / "sorted", dry_run=True).sort(photo)
    assert not (tmp_path / "sorted").exists()


def test_rerun_does_not_duplicate(tmp_path):
    photo = make_photo(tmp_path / "src", species=[("deer", 0.9)])
    sorter = PhotoSorter(tmp_path / "sorted")
    sorter.sort(photo)
    sorter.sort(photo)
    assert len(list((tmp_path / "sorted" / "deer").iterdir())) == 1


def test_same_name_different_file_gets_new_name(tmp_path):
    sorter = PhotoSorter(tmp_path / "sorted")
    sorter.sort(make_photo(tmp_path / "card1", species=[("deer", 0.9)]))
    other = make_photo(tmp_path / "card2", species=[("deer", 0.9)])
    other.path.write_bytes(b"a different, longer fake image")
    placed = sorter.sort(other)
    assert placed[0].name == "IMG_0001_1.JPG"


def test_folder_names_are_safe(tmp_path):
    photo = make_photo(tmp_path / "src", species=[("White-tailed Deer", 0.9)])
    placed = PhotoSorter(tmp_path / "sorted").sort(photo)
    assert placed[0].parent.name == "white-tailed_deer"


def folder_names(placed):
    return [p.parent.name for p in placed]


def test_unsure_photo_goes_to_needs_review(tmp_path):
    photo = make_photo(tmp_path / "src", species=[("bear", 0.3)])
    placed = PhotoSorter(tmp_path / "sorted", threshold=0.5).sort(photo)
    assert folder_names(placed) == ["needs_review"]


def test_unsure_detection_does_not_add_a_species(tmp_path):
    photo = make_photo(tmp_path / "src", species=[("elk", 0.9), ("deer", 0.2)])
    placed = PhotoSorter(tmp_path / "sorted", multi_species="all", threshold=0.5).sort(photo)
    assert folder_names(placed) == ["elk"]


def test_night_photo_goes_to_needs_review(tmp_path):
    photo = make_photo(tmp_path / "src", species=[("deer", 0.8)])
    photo.infrared = True
    sorter = PhotoSorter(tmp_path / "sorted", threshold=0.5, review_night=True)
    assert sorter.review_reason(photo) == "night photo"
    assert folder_names(sorter.sort(photo)) == ["needs_review"]


def test_night_review_can_be_turned_off(tmp_path):
    photo = make_photo(tmp_path / "src", species=[("deer", 0.8)])
    photo.infrared = True
    placed = PhotoSorter(tmp_path / "sorted", threshold=0.5, review_night=False).sort(photo)
    assert folder_names(placed) == ["deer"]


def test_empty_night_photo_is_still_no_detection(tmp_path):
    photo = make_photo(tmp_path / "src")
    photo.infrared = True
    placed = PhotoSorter(tmp_path / "sorted", threshold=0.5, review_night=True).sort(photo)
    assert folder_names(placed) == ["no_detection"]

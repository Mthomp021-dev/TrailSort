"""Tests for the info strip reader — R2: Date/Time & R5: Temperature 

Design choice: split the work into two layers 
    1. Pure paring function that take OCR *text* (fast, no images needed) 
    2. read_strip(image_path) that runs Tesseract, then calls the parsers 
Most tests hit layer 1 so they run instantly and are easy to debug
""" 

from datetime import date, time
from pathlib import Path 

import pytest 

from info_strip_reader import parse_datetime, parse_temp_f, convert_f_to_c, parse_camera, read_strip 

# parse_datetime: returns (date, time) or (none, none)

@pytest.mark.parametrize("text, expected", [
    ("68F 06/29/2026 07:28PM CAMERA1", (date(2026, 6, 29), time(19, 28))),
    ("04/29/2026 06:06AM", (date(2026, 4, 29), time(6, 6))),
    ("09/12/2026 07:03PM CAMERA1", (date(2026, 9, 12), time(19, 3))),
])

def test_parse_datetime_valid(text, expected):
    assert parse_datetime(text) == expected


def test_parse_datetime_tolerates_ocr_letter_o_for_zero():
    # Tesseract often reads 0 as o 
    assert parse_datetime("O6/O1/2026 O7:28 PM") == (date(2026, 6, 1), time(19, 28))

@pytest.mark.parametrize("text", [
    "",                               # blank strip
    "CAMERA01",                       # no date at all
    "13/45/2026 99:99",               # impossible values
    "garbage ###",
])

def test_parse_datetime_unreadable_returns_none(text):
    # Risk table: "blank + flag if unreadable" never crash, or None 
    assert parse_datetime(text) == (None, None)

# parse_temp_f: returns degrees F as a number, or None 

@pytest.mark.parametrize("text, expected", [
    ("58F 09/02/2026 9:14 PM", 58),
    ("44F 14C", 44),
    ("-5F 4C", -5),
])
def test_parse_temp_f_reads_fahrenheit(text, expected):
    assert parse_temp_f(text) == expected

@pytest.mark.parametrize("text, expected", [
    ("32F 09/02/2026 9:14 PM", 0),
    ("09/22/2026", None),
    ("-5F CAMERA1", pytest.approx(-20, abs=0.5)),
])
def test_convert_f_to_c(text, expected):
    assert convert_f_to_c(parse_temp_f(text)) == expected
 
def test_parse_temp_converts_celsius_only_strip():
    # Some cameras only show C. 14C -> ~57F
    assert parse_temp_f("14C 09/02/2026") == pytest.approx(57.2, abs=0.5)
 
 
@pytest.mark.parametrize("text", ["", "no temp here", "09/02/2026 2:05 PM"])
def test_parse_temp_unreadable_returns_none(text):
    assert parse_temp_f(text) is None

# parse_camera: return camera name (CAMERA#), or None 
@pytest.mark.parametrize("text , expected", 
                    [ ("98F 01/23/2026 2:54AM CAMERA1", "CAMERA1"),
                      ("No Camera", None),
                    ])
def test_parse_camera(text, expected):
    assert parse_camera(text) == expected

 
 
# read_strip: end-to-end on real sample images 
# Put a few real strip photos in tests/data/ and fill in the true values
# Skipped until you add the files.
 
SAMPLE = Path(__file__).parent / "tests" / "data" / "TestImages" / "IMG_0476.JPG"
 
 
@pytest.mark.skipif(not SAMPLE.exists(), reason="add a known sample image first")
def test_read_strip_known_image():
    result = read_strip(SAMPLE, None , "Site A")

    assert result["date"] == date(2026, 3, 11)  
    assert result["time"] == time(5, 48)
    assert result["temp_f"] == 20
    assert result["camera"] == "CAMERA1"
    assert result["location"] == "Site A"
 
 
def test_read_strip_missing_file_raises():
    with pytest.raises(FileNotFoundError):
        read_strip(Path("does_not_exist.jpg"), None, None)
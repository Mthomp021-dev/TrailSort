"""Tests for the stamp text parsing. These don't need Tesseract or a camera photo.

TODO: once your OCR is working, add the real text it reads from your photos
(see the ocr_text column in detections.csv) as new test cases.
"""
from datetime import datetime

from config import StampSettings
from stamp_reader import StampReader

reader = StampReader(StampSettings())


def test_us_date_12_hour_time_and_fahrenheit():
    when, temp = reader.parse("CAMERA01 10/14/2026 05:42 AM 45°F 7°C")
    assert when == datetime(2026, 10, 14, 5, 42)
    assert temp == 45


def test_pm_time():
    when, _ = reader.parse("10/14/2026 07:15 PM 60F")
    assert when == datetime(2026, 10, 14, 19, 15)


def test_noon_and_midnight():
    assert reader.parse("10/14/2026 12:30 PM")[0].hour == 12
    assert reader.parse("10/14/2026 12:30 AM")[0].hour == 0


def test_iso_date_24_hour_and_celsius_only():
    when, temp = reader.parse("2026-10-14 17:05:30 12C")
    assert when == datetime(2026, 10, 14, 17, 5, 30)
    assert temp == 54          # 12 C = 53.6 F


def test_ocr_misreads_degree_sign():
    assert reader.parse("10/14/2026 45oF")[1] == 45
    assert reader.parse("10/14/2026 45 F")[1] == 45


def test_negative_temperature():
    assert reader.parse("01/02/2026 06:00 AM -5°F")[1] == -5


def test_day_month_order():
    dmy = StampReader(StampSettings(date_order="DMY"))
    assert dmy.parse("14/10/2026 08:00")[0] == datetime(2026, 10, 14, 8, 0)


def test_garbage_returns_none():
    assert reader.parse("@@ no stamp here @@") == (None, None)


def test_invalid_date_returns_none():
    assert reader.parse("13/45/2026 08:00")[0] is None

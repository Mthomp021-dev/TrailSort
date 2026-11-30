"""Reads date, time and temperature for a photo.

Order of attempts:
  1. Date/time from the photo's EXIF data (fast and reliable on most cameras)
  2. OCR of the info strip at the bottom of the image for temperature,
     and for date/time if EXIF didn't have them

OCR uses Tesseract (pip install pytesseract + install the Tesseract program).
If Tesseract isn't available, the reader still returns EXIF date/time and
leaves temperature empty instead of crashing.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from config import StampSettings
from records import TrailCamPhoto

try:
    import pytesseract
except ImportError:          # OCR is optional
    pytesseract = None

log = logging.getLogger(__name__)

# OCR often misreads the degree sign, so accept °, º, o, O, * or nothing.
_TEMP_F = re.compile(r"(-?\d{1,3})\s*[°ºoO*]?\s*F\b")
_TEMP_C = re.compile(r"(-?\d{1,3})\s*[°ºoO*]?\s*C\b")
_DATE = re.compile(r"(\d{1,4})[/\-.](\d{1,2})[/\-.](\d{1,4})")
_TIME = re.compile(r"(\d{1,2}):(\d{2})(?::(\d{2}))?\s*([AaPp][Mm])?")


class StampReader:
    def __init__(self, settings: StampSettings | None = None):
        self.settings = settings or StampSettings()
        self._ocr_ok = pytesseract is not None
        if not self._ocr_ok:
            log.warning("pytesseract not installed - temperatures will not be read.")
        elif self.settings.tesseract_cmd:
            pytesseract.pytesseract.tesseract_cmd = self.settings.tesseract_cmd

    # ------------------------------------------------------------------ public
    def read(self, photo: TrailCamPhoto, image: np.ndarray) -> TrailCamPhoto:
        photo.taken_at = self._read_exif_datetime(photo.path)

        text = self._ocr_strip(image)
        photo.stamp_text = text
        if text:
            ocr_datetime, temperature = self.parse(text)
            if photo.taken_at is None:
                photo.taken_at = ocr_datetime
            photo.temperature_f = temperature

        if photo.taken_at is None:
            log.debug("No date/time found for %s", photo.filename)
        return photo

    def parse(self, text: str) -> tuple[datetime | None, int | None]:
        """Pull (datetime, temperature in F) out of the stamp text."""
        return self._parse_datetime(text), self._parse_temperature(text)

    # ------------------------------------------------------------------- EXIF
    @staticmethod
    def _read_exif_datetime(path: Path) -> datetime | None:
        try:
            with Image.open(path) as img:
                exif = img.getexif()
                # 0x8769 = Exif sub-IFD, 36867 = DateTimeOriginal, 306 = DateTime
                raw = exif.get_ifd(0x8769).get(36867) or exif.get(306)
            if raw:
                return datetime.strptime(raw.strip(), "%Y:%m:%d %H:%M:%S")
        except Exception as exc:
            log.debug("EXIF read failed for %s: %s", path.name, exc)
        return None

    # -------------------------------------------------------------------- OCR
    def _ocr_strip(self, image: np.ndarray) -> str:
        if not self._ocr_ok:
            return ""
        try:
            strip = self._preprocess(self._crop_strip(image))
            # psm 7 = "treat the image as a single line of text"
            return pytesseract.image_to_string(strip, config="--psm 7").strip()
        except pytesseract.TesseractNotFoundError:
            log.warning("Tesseract program not found - temperatures will not be read. "
                        "Install it or set --tesseract to its path.")
            self._ocr_ok = False
            return ""

    def _crop_strip(self, image: np.ndarray) -> np.ndarray:
        """Cut out the info strip. Finds the solid dark bar most cameras print
        the stamp on, so no grass or sky gets in (that confuses the OCR). Falls
        back to the bottom `crop_fraction` of the photo if there's no dark bar."""
        height = image.shape[0]
        search_top = int(height * 0.85)                  # the bar is always in the bottom 15%
        gray = cv2.cvtColor(image[search_top:], cv2.COLOR_BGR2GRAY)
        is_bar_row = (gray < 40).mean(axis=1) > 0.6      # row is mostly near-black
        if is_bar_row[-3:].any():                        # bar must touch the bottom edge
            last = len(is_bar_row) - 1 - int(np.argmax(is_bar_row[::-1]))
            top = last
            while top > 0 and is_bar_row[top - 1]:
                top -= 1
            if last - top >= 10:                         # ignore a few stray dark rows
                return image[search_top + top:search_top + last + 1, :]
        top = int(height * (1 - self.settings.crop_fraction))
        return image[top:, :]

    def _preprocess(self, strip: np.ndarray) -> np.ndarray:
        gray = cv2.cvtColor(strip, cv2.COLOR_BGR2GRAY)
        gray = cv2.resize(gray, None, fx=self.settings.upscale, fy=self.settings.upscale,
                          interpolation=cv2.INTER_CUBIC)
        _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        # Tesseract prefers dark text on a light background; stamps are often the reverse.
        if binary.mean() < 127:
            binary = cv2.bitwise_not(binary)
        return binary

    # ---------------------------------------------------------------- parsing
    @staticmethod
    def _parse_temperature(text: str) -> int | None:
        temp = None
        if m := _TEMP_F.search(text):
            temp = int(m.group(1))
        elif m := _TEMP_C.search(text):         # only Celsius on the stamp: convert
            temp = round(int(m.group(1)) * 9 / 5 + 32)
        # An icon read as a digit gives things like "813F" - drop impossible values.
        if temp is not None and not -60 <= temp <= 140:
            return None
        return temp

    def _parse_datetime(self, text: str) -> datetime | None:
        date_match = _DATE.search(text)
        if not date_match:
            return None
        a, b, c = date_match.groups()
        if len(a) == 4:                          # 2026-10-14
            year, month, day = a, b, c
        elif self.settings.date_order == "DMY":  # 14/10/2026
            day, month, year = a, b, c
        else:                                    # 10/14/2026
            month, day, year = a, b, c
        year = int(year)
        if year < 100:
            year += 2000

        hour = minute = second = 0
        # search for the time only after the date so digits in the date aren't reused
        if time_match := _TIME.search(text, date_match.end()) or _TIME.search(text):
            hour, minute = int(time_match.group(1)), int(time_match.group(2))
            second = int(time_match.group(3) or 0)
            ampm = (time_match.group(4) or "").upper()
            if ampm == "PM" and hour != 12:
                hour += 12
            elif ampm == "AM" and hour == 12:
                hour = 0

        try:
            return datetime(year, int(month), int(day), hour, minute, second)
        except ValueError:
            return None

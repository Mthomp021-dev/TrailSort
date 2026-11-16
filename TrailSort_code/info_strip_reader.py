"""
info_strip_reader.py 
====================

Preprocess the given image into a strip, uses Tesseract to read text, and 
parses individual fields (date, time, temperature, camera). Unrecognized parsed fields are 
represented by None 
"""

import os, shutil
import re, pytesseract

from dotenv import load_dotenv
from pathlib import Path 
from datetime import date, time
from PIL import Image, ImageOps, ImageEnhance 

# Load .env file 
load_dotenv()

def _find_tesseract():
    """Find tesseract .exe

    Checks for .env or system PATH. If neither are found we return None. 
    """

    # .env Check 
    env = os.getenv("TESSERACT_CMD")
    if env:
        return env 

    # System PATH Check 
    on_path = shutil.which("tesseract")
    if on_path:
        return on_path

    # Neither 
    return None 

_cmd = _find_tesseract()
if _cmd:
    pytesseract.pytesseract.tesseract_cmd = _cmd

CENTER_ADJUST = 200;        # Amount to move right from center
STRIP_FRACTION_X = 0.50     # Starting from CENTER_ADJUST, keep 50% of the width

STRIP_FRACTION_Y = 0.038    # Bottom 4% of the photo 
UPSCALE = 2
TESS_CONFIG = "--psm 7"     # Treat the image crop as a single line of text 

temp_replacements = {
    "D" : "5",
    " " : ""
}


def parse_datetime(text): 
    """Extract date and time from OCR text. 

    Returns a tuple with (date, time) objects. The format is YYYY-MM-DD H:MM

    Returns (None, None) when given impossible data/time values 
    or cannot find a match 

    Need to replace O's with 0's for correct read 
    """

    text = text.replace("O", "0")

    pattern = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})\s+(\d{1,2}):(\d{2})\s*([AP]M)", text , re.IGNORECASE)

    if not pattern:
        return (None, None)
    month, day, year, hour, minute = map(int, pattern.groups()[:5])

    # Need to turn AM/PM formate to 24-hour format 
    meridiem = pattern.group(6).upper()

    if meridiem == "PM" and hour != 12: 
        hour += 12
    elif meridiem == "AM" and hour == 12:
        hour = 0

    try: 
        return (date(year, month, day), time(hour, minute))
    except ValueError:          # Impossible date/time 
        return (None, None)

def parse_temp_f(text):
    """Extracts temperature from OCR text 

    Returns an integer. The read value should be in Fahrenheit. Has Celsius fallback 
    if Fahrenheit is unmatched. 

    Returns None if unmatched in both.  

    Switches D's to 5's and removes spaces for correct read.  
    """

    text = re.sub(r"[D ]", lambda match: temp_replacements[match.group(0)], text)

    # Search for fahrenheit 
    pattern = re.search(r"((-?\d{1,3})[°oO]?)F", text, re.IGNORECASE)

    if pattern:
        return int(pattern.group(1))

    # Search for Celsius - TODO: Check if we really need this  
    pattern = re.search(r"((-?\d{1,3})[°oO]?)C", text, re.IGNORECASE)

    if pattern:
        return round(int(pattern.group(1)) * 9 / 5 + 32, 1)

    return None

def convert_f_to_c(temp_f):
    """Convert Fahrenheit to Celsius 

    Returns an integer. Checks for none before returning 
    converted temperature. 
    """

    return None if temp_f is None else round(int((temp_f - 32) * 5 / 9), 1)


def parse_camera(text):
    """Extract camera name from OCR text. 

    Returns camera name if matched. None if unmatched. 

    Replaces ’‘ for 1's for correct read. 
    """

    # Correct OCR text to include 1 after CAMERA 
    # With testing, 1 after CAMERA became a ’ or a ‘. 
    # Only wrong in the CAMERA field. 
    text = re.sub(r"[’‘]", "1", text)

    pattern = re.search(r"(CAMERA\s*\d+)", text)

    if pattern:
        return str(pattern.group(1))

    return None


# This function actually takes the image and crops it down to the value strip 
# It then calls the parse function and returns those values in a dictionary 
def read_strip(image_path, camera_id, location):
    """Read Image Text 
    
    Open the given image path and calls image_to_string to process the image into correct format. 
    Uses Tesseract to read the text on the processed image. 

    Returns a dictionary holding: date, time, temperature, camera, location, and readable.  
    It finds date and time from parse_datetime and temperature from parse_temp_f.
    Camera is from either parse_camera or from the function call and location is ONLY from function call 

    Photo is unreadable if date/time or temp returned None.
    """
    image_path = Path(image_path)

    if not image_path.exists():
        raise FileNotFoundError(image_path)

    with Image.open(image_path) as img:
    
        text = pytesseract.image_to_string(crop_and_invert_image(img), config=TESS_CONFIG)

    d , t = parse_datetime(text)

    return {
        "date" : d, 
        "time": t, 
        "temp_f": parse_temp_f(text), 
        "camera" : camera_id or parse_camera(text), 
        "location" : location or "Unknown",
        "strip_readable": d is not None and t is not None,
    }

def crop_and_invert_image(img):
    """Process image to readable image strip 
    
    It takes the full image and crops, enhances, and inverts it so the return value 
    is a highly readable image strip read by Tesseract 
    """
    width, height = img.size

    # X boundary for cropping 
    margin = int(width * (1 - STRIP_FRACTION_X) / 2)
 
    # Image crop boundaries 
    left, right = margin, width - margin + CENTER_ADJUST
    upper, lower = int(height * (1 - STRIP_FRACTION_Y)), height

    img_strip = img.crop((left, upper , right , lower)).convert("L")

    img_strip = ImageOps.autocontrast(img_strip)

    img_padded = ImageOps.expand(img_strip, border=130, fill=0)

    img_inverted = ImageOps.invert(img_padded)

    enhancer = ImageEnhance.Contrast(img_inverted)
    img_inverted = enhancer.enhance(1.5) 

    resize = img_inverted.resize((img_inverted.width * UPSCALE, img_inverted.height * UPSCALE), Image.Resampling.LANCZOS)

    #resize.show()


    return resize 
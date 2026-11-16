# Info Strip Reader and Accuracy Check 
Covers requirements **R2** (date/time) and **R5** (temperature), plus camera name as a extra field. 

## 1. What the info strip looks like 
Trail camera put a text strip on the bottom of each photo. The reader expects this layout (one line, left to right): 

```
68F 6/29/2026 07:28PM CAMERA1
```

| Part | Example | Parsed Into |
|----- | ------- | ----------- | 
| **Temperature**| 68F | temp_f = 68|
| **Date** | 06/27/2026 | date = 2026-06-29 |
| **Time** | 07:28PM | time = 19:28 (24-hour)|
| **Camera** | CAMERA1 | camera = "CAMERA1" |

If a filed could not be read, it is returned as none. `strip_readable` is true only when both date and time were found. 

### Preprocessing steps (`crop_and_invert_image`)
1. Crop the bottom `STRIP_FRACTION_Y` (3.8%) of the photo
2. Crop horizontally to the middle `STRIP_FRACTION_X` (50%), shifted right by `CENTER_ADJUST` (200px) 
3.  Convert to grayscale and autocontrast 
4.  Pad with a boarder, invert, boost contrast (1.5x)
5.  Upscale by 2x (`UPSCALE`) and run Tesseract with `--psm 7` (single line)

These constants are tuned to one camera brand. A different strip position or font will need new values. 

### OCR corrections applied 

| Field | OCR mistake | Fix |
|-------|-------------|-----|
| Date/time | letter `O` | replaced with `0` |
| Temperature | letter `D` | replaced with `5` |
| Temperature | spaces | removed |
| Camera | `'` or `'` after CAMERA | replaced with `1` |

## 2. Setup

1. Install [Tesseract](https://github.com/tesseract-ocr/tesseract).
2. Copy `.env.example` to `.env` and set your path if Tesseract is not on
   your system PATH:
   ```
   TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe
   ```
3. Install dependencies: `pip install -r requirements.txt` (Need to create this)

## 3. Reading one image 
```python 
from info_strip_reader import read_strip 

result = read_strip("IMG_0701.JPG", camera_id=None, location="Site A")
print(result["date"], result["time"], result["temp_f"], result["camera"])
```

## 4. Checking accuracy 
`check_accuracy.py` runs `read_strip()` on every image listed in a CSV and compares the result with the values typed in by hand 

### Labels CSV format 
Columns (header row required, names are trimmed of spaces): 

| Column | Format | Example |
|--------|--------|---------|
| `filename` | image file name inside the folder | `IMG_0701.JPG` |
| `date` | `MM/DD/YYYY` | `03/26/2026` |
| `time` | `HH:MM AM/PM`, zero-padded | `08:25 AM` |
| `temp_f` | number in Fahrenheit | `68` |
| `camera` | text on the strip | `CAMERA1` |

```csv 
filename, date, time, temp_f, camera
IMG_0701.JPG,03/26/2026,08:25 AM,68,CAMERA1
IMG_0699.JPG,03/25/2026,06:50 AM,36,CAMERA1
IMG_0684.JPG,03/21/2026,05:28 PM,79,CAMERA1
IMG_0624.JPG,03/21/2026,05:19 PM,81,CAMERA1
```

Tips: 
- Hours must include running 0 (`08:25 AM`, not `8:25 AM`) because the checker compares formatted strings 
- Save as CSV UTF-8 
- Label from the photo itself, not form the OCR output 

### Running it 
```
python check_accuracy.py <image_folder> <labels.csv>
```

Example: 

```
python check_accuracy.py tests/data/TestImages tests/data/TestData.csv
```

### Reading the output 
```
Images: 50
Date/Time  (R2, target >= 95%): 96.0% 
Temp:      (R5, target >= 95%): 98.0%
Camera     (R?, target >= 95%): 100.0%
    MISS IMG_0682.JPG temp: expected 81.0 got 31 
```

- Percentage is correct images divided by total images 
- Each `MISS` line gives the file, the filed, the value entered, and what OCR returned. FIx the label if it was wrong, otherwise OCR needs to be tuned 
- The numbers above are a **sample format only**.

### Results log

| Date | Images | Date/Time | Temp | Camera | Notes |
|------|--------|-----------|------|--------|-------|
| 10/20/26 |   50   |    100%   |   100%    | 100%  | Need to test with it connect to the system| 

## 5. Requirement traceability

| Req | Tests |
|-----|-------|
| R2 | `test_parse_datetime_valid`, `test_parse_datetime_tolerates_ocr_letter_o_for_zero`, `test_parse_datetime_unreadable_returns_none`, `test_read_strip_known_image` |
| R5 | `test_parse_temp_f_reads_fahrenheit`, `test_convert_f_to_c`, `test_parse_temp_converts_celsius_only_strip`, `test_parse_temp_unreadable_returns_none`, `test_read_strip_known_image` |
| Camera (supplementary) | `test_parse_camera`, `test_read_strip_known_image` |
| Accuracy targets (R2, R5) | `check_accuracy.py` on the labeled set |

Run all tests with `pytest`.


 
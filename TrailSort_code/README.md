# TrailCam Sorter

Runs a YOLO model over a folder of trail camera photos, then for each photo:

1. Reads the date, time and temperature (EXIF first, then OCR of the info strip)
2. Detects animals and saves a copy with boxes drawn
3. Logs everything to a CSV file
4. Copies the photo into a folder named after the species (folders are created as needed)

## Project layout

| File | What it does |
|---|---|
| `main.py` | Entry point. Start here. Opens the GUI, or runs from the command line when given options. |
| `gui.py` | `TrailSortApp`: the window (tkinter), runs the pipeline on a background thread |
| `config.py` | All settings (`Config`, `StampSettings`) |
| `records.py` | Data classes: `Detection`, `TrailCamPhoto` |
| `detector.py` | `AnimalDetector`: YOLO model, annotated copies |
| `stamp_reader.py` | `StampReader`: EXIF + OCR for date/time/temperature |
| `csv_logger.py` | `CsvLogger`: one row per detection |
| `sorter.py` | `PhotoSorter`: species folders |
| `pipeline.py` | `process_folder()`: runs every photo through the steps above |
| `tests/` | pytest tests (run without the model or Tesseract) |

## Setup

In Anaconda Prompt:

```
conda create -n yolo python=3.11
conda activate yolo
cd path\to\trailcam
python -m pip install -r requirements.txt
```
## Not currently oporating - TO DO
**Tesseract (for temperatures):** `pytesseract` is only a wrapper; the OCR program itself is
a separate install. On Windows, use the installer from the UB Mannheim build of Tesseract.
If it isn't on your PATH, pass its location: `--tesseract "C:\Program Files\Tesseract-OCR\tesseract.exe"`.
Without Tesseract the program still runs; temperatures are just left blank.

**VS Code:** open the `trailcam` folder (File > Open Folder), press `Ctrl+Shift+P` >
*Python: Select Interpreter* > pick `yolo` (or your chosen env with the requirements in requirements.txt), then open a **new** terminal.

**Anaconda promt** 
conda activate (chosen evnvironment)
python -m pip install -r requirements.txt


## Running

### With the window (GUI)

```
python main.py
```

Running it with no options opens the window. In the window you can:
- browse for the model file, the photo folder and the output folder. "Pick a photo…" lets you choose any photo, and its folder becomes the photo folder.
- set every option from the command line
- click **Run** and watch progress and the log. **Stop** finishes the current photo and then stops.

`python main.py --gui --model best_V3.pt --source testset_V3` opens the window with those fields already filled in.

See [GUI.md](GUI.md) for full details on the window and how it works in the code.

### From the command line
most recent model best.pt is in the main branch of the forlder with main.py

# Command Example 
python main.py --model best_V3.pt --source testset_V3 --output output_V3

if you are usung a different model, put your model (e.g. `best.pt`) in this folder, then:

```
python main.py --model best.pt --source "C:\TrailCam\SD_card" --dry-run
python main.py --model best.pt --source "C:\TrailCam\SD_card"
```

Or use the Run and Debug panel (`Ctrl+Shift+D`): the configurations in `.vscode/launch.json`
already have the arguments filled in. Edit the `--source` path there to your photo folder.

Useful options (`python main.py --help` lists them all):

| Option | Default | Meaning |
|---|---|---|
| `--output` | `output` | Where results go |
| `--thresh` | `0.5` | Minimum confidence |
| `--mode` | `copy` | `copy` keeps originals; `move` removes them from the source |
| `--multi` | `primary` | Photos with several species: `primary`, `all`, or `multiple` |
| `--dry-run` | off | Show where photos would go without copying anything |
| `--crop` | `0.07` | Fraction of the image height holding the info strip |
| `--date-order` | `MDY` | `MDY` or `DMY` stamp dates |
| `--verbose` | off | Extra detail, e.g. photos where no date was found |

Output:

```
output/
├── annotated/          copies with boxes drawn
├── sorted/<species>/   photos filed by species (and sorted/no_detection/)
└── detections.csv      one row per detection
```

The CSV is appended to on each run, so delete it if you want a fresh log.

## Tuning the stamp reader for your camera

1. Run once with `--dry-run` on a handful of photos.
2. Open `output/detections.csv` and look at the `ocr_text` column.
   - Empty or garbage: adjust `--crop` so only the info strip is captured.
   - Readable but temperature blank: adjust the patterns at the top of `stamp_reader.py`.
3. Add the real `ocr_text` values as test cases in `tests/test_stamp_reader.py`.

## Tests

```
python -m pytest
```

Or use the Testing panel (beaker icon) in VS Code.

## Ideas for later

- Group burst photos (same species within ~60 s) into single visits
- Batch inference for speed on large folders
- A daily/weekly activity chart from the CSV

# TrailCam Sorter GUI

The window is a front end for the same pipeline that runs from the command line. Every
command-line option has a matching control, and both run through the same code path, so the
settings and checks are identical. The command line (argparse) is still there for development.

## Starting the GUI

From the `yolo` conda environment, in the project folder:

| Command | What happens |
|---|---|
| `python main.py` | Opens the window (no arguments means GUI) |
| `python main.py --gui` | Opens the window |
| `python main.py --gui --model best_V3.pt --source testset_V3` | Opens the window with those fields filled in. Any command-line option can be used this way. |
| `python gui.py` | Opens the window directly |
| `python main.py --model best.pt --source <folder> [options]` | Runs on the command line, with no window |

The GUI uses `tkinter`, which comes with Python, so there is nothing extra to install.

## Using the window

### Files

| Field | Buttons | Notes |
|---|---|---|
| YOLO model | **Browse…** (shows `.pt` files) | Starts filled in with the newest `.pt` file in the project folder |
| Photo folder | **Choose folder…**, **Pick a photo…** | Windows folder dialogs hide the files inside a folder. **Pick a photo…** lets you choose any photo instead, and its folder is used. The line under the field shows how many photos are in the folder, or "folder not found". |
| Output folder | **Choose folder…** | Defaults to `output` in the folder you ran the program from. It's created on the first run. |

You can also type or paste paths straight into the fields. Each file dialog opens at the
current value of its field, or at the project folder if the field is empty.

### Settings

Each control matches a command-line option:

| Control | Command-line option | Default |
|---|---|---|
| Confidence slider (0.05–1.00) | `--thresh` | 0.50 |
| Mode: Copy / Move | `--mode` | Copy |
| Several species: primary / all / multiple (a short description is shown under it) | `--multi` | primary |
| Dry run checkbox | `--dry-run` | off |
| Verbose log checkbox | `--verbose` | off |
| Crop fraction spinbox (0.01–0.50) | `--crop` | 0.07 |
| Date order: MDY / DMY | `--date-order` | MDY |
| Tesseract path + **Browse…** (optional) | `--tesseract` | blank (uses PATH) |
| Habitat (written to the CSV) | `--habitat` | blank |
| Camera ID (written to the CSV) | `--camera` | blank |

### Running

- **Run** checks the settings first. Any problems are listed in one message, for example a
  missing model file, a missing photo folder, the output folder being the same as the photo
  folder, a value out of range, or a Tesseract path that doesn't exist.
- In **Move** mode (without dry run), you're asked to confirm, because moving removes
  the photos from the photo folder.
- While a run is going, the settings are locked. The progress bar and status show
  `done / total photos`, and the log panel shows the same messages the command line prints.
  Warnings are orange, errors are red, and the final summary is bold.
- **Stop** finishes the current photo and then stops. Rows already written to the CSV are kept.
- **Open output folder** opens the output folder in File Explorer.
- Closing the window during a run asks first. The window then waits for the current photo
  to finish before closing, so a photo is never left half-copied or half-moved.

## Code changes

### New file: `gui.py`

| Part | Purpose |
|---|---|
| `run_gui(args)` | Creates the Tk window and the app. `args` pre-fills the fields. Called by `main.py`. |
| `TrailSortApp` | The window: layout, file pickers, settings, and run control |
| `QueueLogHandler` | A logging handler that sends log records to the window instead of the terminal |
| `count_images()`, `newest_model()`, `open_in_file_browser()` | Small helpers for the photo count, the default model, and the **Open output folder** button |

How a run works:

1. `_collect_args()` reads the controls into an `argparse.Namespace` with the same fields
   the command line produces.
2. `main.config_from_args()` builds the `Config`, and `Config.problems()` checks it. This is
   the same code the command line uses.
3. `process_folder()` runs on a background thread. `pipeline` (and therefore ultralytics) is
   imported on that thread, so the window doesn't freeze while the model loads.
4. The worker thread never touches the widgets. It puts `("log" | "progress" | "done" | "failed", ...)`
   events on a queue. The main thread reads that queue every 100 ms (`POLL_MS`) in `_poll_events()`
   and updates the window. tkinter requires this, because widgets may only be changed from
   the main thread.

**Theme:** the window uses the system's default ttk theme. A line in `run_gui()` that
sets a theme is commented out. To try one, uncomment it and choose from `"clam"`, `"alt"`,
`"default"`, `"classic"`, and on Windows `"vista"`, `"winnative"`, `"xpnative"`:

```python
ttk.Style(root).theme_use("clam")
```

### `main.py`

- New `--gui` option.
- `--model` and `--source` are no longer marked `required=True`. `parse_args()` still exits
  with `--model and --source are required (or use --gui)` when they're missing and `--gui` isn't given.
- Running with no arguments opens the GUI.
- The code was split into reusable functions:
  - `build_parser()`: the argparse definition
  - `parse_args(argv)`: parses and checks the arguments
  - `config_from_args(args)`: turns the options into a `Config`. Used by both the command line and the GUI.
  - `setup_logging(verbose, handler=None)`: sets up logging. The GUI passes its `QueueLogHandler`.
  - `run_cli(args)`: the original command-line run
  - `main(argv)`: chooses between the GUI and the command line
- The `choices=` for `--mode`, `--multi` and `--date-order` now come from `config.py`.

### `config.py`

- New constants, shared by argparse, the GUI and the pipeline: `IMAGE_EXTENSIONS` (moved
  here from `pipeline.py`), `SORT_MODES`, `MULTI_MODES`, `DATE_ORDERS`.
- New `Config.problems()` returns a list of error messages, and an empty list means the
  settings are OK. It checks the model file, the photo folder, that the output folder differs
  from the photo folder, `0 < threshold <= 1`, `0 < crop_fraction < 1`, and the Tesseract path
  if one is given. The command line now checks the same things. The last three checks are new
  for the command line.

### `pipeline.py`

`process_folder(config, on_progress=None, stop=None)` takes two optional arguments:

- `on_progress(done, total)` is called before each photo and once at the end.
- `stop` is a `threading.Event`. When it's set, the run ends before the next photo.

Both default to `None`, so the command line works exactly as before.

## Known limitations

- Settings aren't saved between sessions. Each time the window opens, it starts from the
  command-line defaults, or from any options given with `--gui`.
- **Stop** waits for the current photo to finish. A run can't be interrupted while the
  model is still loading.
- The CSV is still appended to on every run, the same as on the command line.

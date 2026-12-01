"""Graphical front end for TrailCam Sorter, built with tkinter (part of the standard library).

Open it with `python main.py` (no arguments) or `python main.py --gui`. Every option on
the command line has a matching control here. The window builds the same argparse-style
Namespace the command line does, so both paths share main.config_from_args() and
Config.problems().

The pipeline runs on a background thread so the window stays responsive. Log messages
and progress updates are passed back through a queue, because tkinter widgets must only
be touched from the main thread.
"""

from __future__ import annotations

import argparse
import logging
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from config import DATE_ORDERS, IMAGE_EXTENSIONS, MULTI_MODES, SORT_MODES, Config

APP_DIR = Path(__file__).resolve().parent
POLL_MS = 100     # how often the window checks the queue for news from the worker thread

MULTI_HELP = {
    "primary": "file under the most confident species only",
    "all": "put a copy in every species folder present",
    "multiple": "file under a 'multiple' folder",
}
IMAGE_FILETYPES = [("Images", " ".join(f"*{ext}" for ext in sorted(IMAGE_EXTENSIONS))),
                   ("All files", "*.*")]


class QueueLogHandler(logging.Handler):
    """Sends log records to the window instead of the terminal."""

    def __init__(self, events: queue.Queue):
        super().__init__()
        self.events = events

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self.events.put(("log", record.levelno, self.format(record)))
        except Exception:
            self.handleError(record)


def count_images(folder: Path) -> int:
    try:
        return sum(1 for p in folder.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS)
    except OSError:
        return 0


def newest_model(folder: Path) -> Path | None:
    models = sorted(folder.glob("*.pt"), key=lambda p: p.stat().st_mtime, reverse=True)
    return models[0] if models else None


def open_in_file_browser(path: Path) -> None:
    if sys.platform.startswith("win"):
        os.startfile(path)                                   # noqa: S606 (Windows only)
    elif sys.platform == "darwin":
        subprocess.run(["open", str(path)], check=False)
    else:
        subprocess.run(["xdg-open", str(path)], check=False)


class TrailSortApp(ttk.Frame):
    def __init__(self, root: tk.Tk, initial: argparse.Namespace):
        super().__init__(root, padding=10)
        self.root = root
        self.events: queue.Queue = queue.Queue()
        self.stop_event = threading.Event()
        self.worker: threading.Thread | None = None
        self.close_when_done = False
        self.inputs: list[ttk.Widget] = []     # disabled while a run is in progress

        model = initial.model or newest_model(APP_DIR)
        self.model_var = tk.StringVar(value=str(model) if model else "")
        self.source_var = tk.StringVar(value=str(initial.source) if initial.source else "")
        self.output_var = tk.StringVar(value=str(Path(initial.output).resolve()))
        self.thresh_var = tk.DoubleVar(value=initial.thresh)
        self.review_var = tk.DoubleVar(value=getattr(initial, "review_min", 0.1))
        self.review_night_var = tk.BooleanVar(value=not getattr(initial, "no_review_night", False))
        self.mode_var = tk.StringVar(value=initial.mode)
        self.multi_var = tk.StringVar(value=initial.multi)
        self.dry_run_var = tk.BooleanVar(value=initial.dry_run)
        self.crop_var = tk.StringVar(value=str(initial.crop))
        self.date_order_var = tk.StringVar(value=initial.date_order)
        self.tesseract_var = tk.StringVar(value=initial.tesseract or "")
        self.verbose_var = tk.BooleanVar(value=initial.verbose)
        self.habitat_var = tk.StringVar(value=initial.habitat or "")
        self.camera_var = tk.StringVar(value=initial.camera or "")

        self._build()
        self.source_var.trace_add("write", lambda *_: self._update_photo_count())
        self._update_photo_count()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(POLL_MS, self._poll_events)

    # ------------------------------------------------------------------ layout
    def _build(self) -> None:
        self.grid(sticky="nsew")
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=1)

        files = ttk.LabelFrame(self, text="Files", padding=8)
        files.grid(row=0, column=0, columnspan=2, sticky="ew")
        files.columnconfigure(1, weight=1)
        self._path_row(files, 0, "YOLO model:", self.model_var,
                       [("Browse…", self._browse_model)])
        self._path_row(files, 1, "Photo folder:", self.source_var,
                       [("Choose folder…", self._browse_source),
                        ("Pick a photo…", self._browse_source_from_photo)])
        self.photo_count = ttk.Label(files, foreground="gray")
        self.photo_count.grid(row=2, column=1, sticky="w")
        self._path_row(files, 3, "Output folder:", self.output_var,
                       [("Choose folder…", self._browse_output)])

        # --- detection and sorting (left column)
        sort = ttk.LabelFrame(self, text="Detection and sorting", padding=8)
        sort.grid(row=1, column=0, sticky="nsew", pady=(8, 0), padx=(0, 4))
        sort.columnconfigure(1, weight=1)

        for row, (label, var) in enumerate([("Auto-sort at:", self.thresh_var),
                                            ("Review from:", self.review_var)]):
            ttk.Label(sort, text=label).grid(row=row, column=0, sticky="w")
            value_label = ttk.Label(sort, width=5, text=f"{var.get():.2f}")
            scale = ttk.Scale(sort, from_=0.05, to=1.0, variable=var,
                              command=lambda v, lbl=value_label: lbl.config(text=f"{float(v):.2f}"))
            scale.grid(row=row, column=1, sticky="ew", padx=4)
            value_label.grid(row=row, column=2)
            self.inputs.append(scale)
        ttk.Label(sort, text="guesses between these two go to needs_review",
                  foreground="gray").grid(row=2, column=1, columnspan=2, sticky="w", padx=4)

        ttk.Label(sort, text="Mode:").grid(row=3, column=0, sticky="w", pady=(6, 0))
        modes = ttk.Frame(sort)
        modes.grid(row=3, column=1, columnspan=2, sticky="w", pady=(6, 0))
        for mode in SORT_MODES:
            rb = ttk.Radiobutton(modes, text=mode.capitalize(), value=mode, variable=self.mode_var)
            rb.pack(side="left", padx=(0, 10))
            self.inputs.append(rb)

        ttk.Label(sort, text="Several species:").grid(row=4, column=0, sticky="w", pady=(6, 0))
        multi = ttk.Combobox(sort, textvariable=self.multi_var, values=MULTI_MODES,
                             state="readonly", width=10)
        multi.grid(row=4, column=1, sticky="w", padx=4, pady=(6, 0))
        self.inputs.append(multi)
        multi_help = ttk.Label(sort, foreground="gray", wraplength=260)
        multi_help.grid(row=5, column=1, columnspan=2, sticky="w", padx=4)
        show_help = lambda *_: multi_help.config(text=MULTI_HELP.get(self.multi_var.get(), ""))
        self.multi_var.trace_add("write", show_help)
        show_help()

        night = ttk.Checkbutton(sort, text="Send night (infrared) photos to needs_review",
                                variable=self.review_night_var)
        night.grid(row=6, column=0, columnspan=3, sticky="w", pady=(8, 0))
        dry = ttk.Checkbutton(sort, text="Dry run (show where photos would go, copy nothing)",
                              variable=self.dry_run_var)
        dry.grid(row=7, column=0, columnspan=3, sticky="w")
        verbose = ttk.Checkbutton(sort, text="Verbose log (extra debugging detail)",
                                  variable=self.verbose_var)
        verbose.grid(row=8, column=0, columnspan=3, sticky="w")
        self.inputs += [night, dry, verbose]

        # --- info strip OCR and CSV fields (right column)
        right = ttk.Frame(self)
        right.grid(row=1, column=1, sticky="nsew", pady=(8, 0), padx=(4, 0))
        right.columnconfigure(0, weight=1)

        stamp = ttk.LabelFrame(right, text="Info strip (date / time / temperature)", padding=8)
        stamp.grid(row=0, column=0, sticky="ew")
        stamp.columnconfigure(1, weight=1)
        ttk.Label(stamp, text="Crop fraction:").grid(row=0, column=0, sticky="w")
        crop = ttk.Spinbox(stamp, from_=0.01, to=0.5, increment=0.01, width=6,
                           textvariable=self.crop_var)
        crop.grid(row=0, column=1, sticky="w", padx=4)
        ttk.Label(stamp, text="Date order:").grid(row=1, column=0, sticky="w", pady=(6, 0))
        orders = ttk.Frame(stamp)
        orders.grid(row=1, column=1, sticky="w", pady=(6, 0))
        self.inputs.append(crop)
        for order in DATE_ORDERS:
            rb = ttk.Radiobutton(orders, text=order, value=order, variable=self.date_order_var)
            rb.pack(side="left", padx=(4, 10))
            self.inputs.append(rb)
        ttk.Label(stamp, text="Tesseract:").grid(row=2, column=0, sticky="w", pady=(6, 0))
        tess = ttk.Frame(stamp)
        tess.grid(row=2, column=1, sticky="ew", pady=(6, 0))
        tess.columnconfigure(0, weight=1)
        tess_entry = ttk.Entry(tess, textvariable=self.tesseract_var)
        tess_entry.grid(row=0, column=0, sticky="ew", padx=4)
        tess_btn = ttk.Button(tess, text="Browse…", command=self._browse_tesseract)
        tess_btn.grid(row=0, column=1)
        ttk.Label(stamp, text="optional; leave blank if tesseract is on PATH",
                  foreground="gray").grid(row=3, column=1, sticky="w", padx=4)
        self.inputs += [tess_entry, tess_btn]

        csv = ttk.LabelFrame(right, text="CSV details (optional)", padding=8)
        csv.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        csv.columnconfigure(1, weight=1)
        for row, (label, var) in enumerate([("Habitat:", self.habitat_var),
                                            ("Camera ID:", self.camera_var)]):
            ttk.Label(csv, text=label).grid(row=row, column=0, sticky="w", pady=2)
            entry = ttk.Entry(csv, textvariable=var)
            entry.grid(row=row, column=1, sticky="ew", padx=4, pady=2)
            self.inputs.append(entry)

        # --- run controls
        controls = ttk.Frame(self)
        controls.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(10, 4))
        controls.columnconfigure(3, weight=1)
        self.run_btn = ttk.Button(controls, text="Run", command=self._start)
        self.run_btn.grid(row=0, column=0)
        self.stop_btn = ttk.Button(controls, text="Stop", command=self._stop, state="disabled")
        self.stop_btn.grid(row=0, column=1, padx=6)
        ttk.Button(controls, text="Open output folder",
                   command=self._open_output).grid(row=0, column=2)
        self.progress = ttk.Progressbar(controls, mode="determinate")
        self.progress.grid(row=0, column=3, sticky="ew", padx=(10, 6))
        self.status = ttk.Label(controls, text="Ready", width=24)
        self.status.grid(row=0, column=4, sticky="e")

        # --- log
        self.log_box = ScrolledText(self, height=14, state="disabled", wrap="word",
                                    font=("Consolas", 9))
        self.log_box.grid(row=3, column=0, columnspan=2, sticky="nsew")
        self.log_box.tag_config("warning", foreground="#b36b00")
        self.log_box.tag_config("error", foreground="#c00000")
        self.log_box.tag_config("summary", font=("Consolas", 9, "bold"))
        self.rowconfigure(3, weight=1)

    def _path_row(self, parent, row, label, var, buttons) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=2)
        entry = ttk.Entry(parent, textvariable=var)
        entry.grid(row=row, column=1, sticky="ew", padx=4, pady=2)
        self.inputs.append(entry)
        for col, (text, command) in enumerate(buttons, start=2):
            btn = ttk.Button(parent, text=text, command=command)
            btn.grid(row=row, column=col, padx=(0, 4), pady=2)
            self.inputs.append(btn)

    # ------------------------------------------------------------------ file pickers
    def _start_dir(self, var: tk.StringVar) -> str:
        current = Path(var.get().strip()) if var.get().strip() else APP_DIR
        while not current.is_dir() and current != current.parent:
            current = current.parent
        return str(current if current.is_dir() else APP_DIR)

    def _browse_model(self) -> None:
        path = filedialog.askopenfilename(title="Choose YOLO model", initialdir=self._start_dir(self.model_var),
                                          filetypes=[("YOLO model", "*.pt"), ("All files", "*.*")])
        if path:
            self.model_var.set(str(Path(path)))

    def _browse_source(self) -> None:
        path = filedialog.askdirectory(title="Choose the folder of trail camera photos",
                                       initialdir=self._start_dir(self.source_var), mustexist=True)
        if path:
            self.source_var.set(str(Path(path)))

    def _browse_source_from_photo(self) -> None:
        """Pick any photo; its folder becomes the source (handy because folder dialogs hide files)."""
        path = filedialog.askopenfilename(title="Pick any photo in the folder to process",
                                          initialdir=self._start_dir(self.source_var),
                                          filetypes=IMAGE_FILETYPES)
        if path:
            self.source_var.set(str(Path(path).parent))

    def _browse_output(self) -> None:
        path = filedialog.askdirectory(title="Choose where results go",
                                       initialdir=self._start_dir(self.output_var))
        if path:
            self.output_var.set(str(Path(path)))

    def _browse_tesseract(self) -> None:
        types = [("Tesseract", "tesseract.exe"), ("All files", "*.*")] if sys.platform.startswith("win") \
            else [("All files", "*")]
        path = filedialog.askopenfilename(title="Locate the Tesseract program",
                                          initialdir=self._start_dir(self.tesseract_var), filetypes=types)
        if path:
            self.tesseract_var.set(str(Path(path)))

    def _update_photo_count(self) -> None:
        text = self.source_var.get().strip()
        folder = Path(text) if text else None
        if folder is None:
            self.photo_count.config(text="")
        elif folder.is_dir():
            n = count_images(folder)
            self.photo_count.config(text=f"{n} photo{'s' if n != 1 else ''} found")
        else:
            self.photo_count.config(text="folder not found")

    # ------------------------------------------------------------------ running
    def _collect_args(self) -> argparse.Namespace:
        """Read the controls into the same shape argparse produces. Raises ValueError on bad input."""
        def required_path(var: tk.StringVar, name: str) -> Path:
            text = var.get().strip()
            if not text:
                raise ValueError(f"Please choose the {name}.")
            return Path(text)

        try:
            crop = float(self.crop_var.get())
        except ValueError:
            raise ValueError(f"Crop fraction must be a number (got {self.crop_var.get()!r}).") from None

        return argparse.Namespace(
            gui=True,
            model=required_path(self.model_var, "YOLO model file"),
            source=required_path(self.source_var, "photo folder"),
            output=required_path(self.output_var, "output folder"),
            thresh=round(self.thresh_var.get(), 2),
            review_min=round(self.review_var.get(), 2),
            no_review_night=not self.review_night_var.get(),
            mode=self.mode_var.get(),
            multi=self.multi_var.get(),
            dry_run=self.dry_run_var.get(),
            crop=crop,
            date_order=self.date_order_var.get(),
            tesseract=self.tesseract_var.get().strip() or None,
            verbose=self.verbose_var.get(),
            habitat=self.habitat_var.get().strip() or None,
            camera=self.camera_var.get().strip() or None,
        )

    def _start(self) -> None:
        from main import config_from_args, setup_logging

        try:
            args = self._collect_args()
        except ValueError as e:
            messagebox.showerror("Check settings", str(e), parent=self.root)
            return
        config = config_from_args(args)
        problems = config.problems()
        if problems:
            messagebox.showerror("Check settings", "\n".join(problems), parent=self.root)
            return
        if config.sort_mode == "move" and not config.dry_run:
            if not messagebox.askyesno(
                    "Move photos?",
                    "Move mode removes the photos from the source folder after sorting them.\n\n"
                    f"{config.source_dir}\n\nContinue?", icon="warning", parent=self.root):
                return

        handler = QueueLogHandler(self.events)
        handler.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
        setup_logging(args.verbose, handler)

        self._clear_log()
        self.stop_event.clear()
        self._set_running(True)
        self.progress.config(value=0, maximum=1)
        self.status.config(text="Loading model…")
        self.worker = threading.Thread(target=self._run_pipeline, args=(config,), daemon=True)
        self.worker.start()

    def _run_pipeline(self, config: Config) -> None:
        """Runs on the worker thread: talk to the window only through self.events."""
        try:
            from pipeline import process_folder   # slow import (ultralytics), so done off the main thread
            summary = process_folder(config, stop=self.stop_event,
                                     on_progress=lambda done, total: self.events.put(("progress", done, total)))
            report = f"{summary.report()}\nCSV log: {(summary.csv_path or config.csv_path).resolve()}"
            self.events.put(("done", report))
        except Exception as e:   # show the error in the window rather than losing it
            logging.exception("Run failed")
            self.events.put(("failed", str(e)))

    def _stop(self) -> None:
        self.stop_event.set()
        self.stop_btn.config(state="disabled")
        self.status.config(text="Stopping after this photo…")

    def _poll_events(self) -> None:
        try:
            while True:
                kind, *data = self.events.get_nowait()
                if kind == "log":
                    level, message = data
                    tag = "error" if level >= logging.ERROR else "warning" if level >= logging.WARNING else None
                    self._append_log(message, tag)
                elif kind == "progress":
                    done, total = data
                    self.progress.config(maximum=max(total, 1), value=done)
                    if not self.stop_event.is_set():
                        self.status.config(text=f"{done} / {total} photos")
                elif kind == "done":
                    self._append_log(data[0], "summary")
                    self._finish("Stopped" if self.stop_event.is_set() else "Finished")
                elif kind == "failed":
                    self._finish("Failed")
                    messagebox.showerror("Run failed", data[0], parent=self.root)
        except queue.Empty:
            pass
        self.after(POLL_MS, self._poll_events)

    def _finish(self, status: str) -> None:
        self._set_running(False)
        self.status.config(text=status)
        if self.close_when_done:
            self.root.destroy()

    def _set_running(self, running: bool) -> None:
        for widget in self.inputs:
            widget.state(["disabled"] if running else ["!disabled"])
        self.run_btn.config(state="disabled" if running else "normal")
        self.stop_btn.config(state="normal" if running else "disabled")

    def _open_output(self) -> None:
        folder = Path(self.output_var.get().strip() or ".")
        if not folder.is_dir():
            messagebox.showinfo("Output folder", f"{folder}\n\ndoesn't exist yet; it is created on the first run.",
                                parent=self.root)
            return
        open_in_file_browser(folder)

    def _on_close(self) -> None:
        if self.worker is not None and self.worker.is_alive():
            if messagebox.askyesno("Run in progress",
                                   "Stop after the current photo and close the window?", parent=self.root):
                self.close_when_done = True
                self._stop()
            return
        self.root.destroy()

    # ------------------------------------------------------------------ log box
    def _append_log(self, message: str, tag: str | None = None) -> None:
        self.log_box.config(state="normal")
        self.log_box.insert("end", message + "\n", (tag,) if tag else ())
        self.log_box.see("end")
        self.log_box.config(state="disabled")

    def _clear_log(self) -> None:
        self.log_box.config(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.config(state="disabled")


def run_gui(args: argparse.Namespace | None = None) -> int:
    """Open the window. `args` (from main.parse_args) pre-fills the fields."""
    if args is None:
        from main import parse_args
        args = parse_args(["--gui"])
    root = tk.Tk()
    root.title("TrailCam Sorter")
    ttk.Style(root).theme_use("xpnative")
    root.minsize(760, 600)
    TrailSortApp(root, args)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(run_gui())

# Usage (from the main Trail_Cam folder): python unknown_animals/unknown_report.py [RESULTS_CSV] [EXPORT_JSON] [DATASET_FOLDER]
#   e.g. python unknown_animals/unknown_report.py unknown_animals/unknown_results.csv exports/exportV3.json datasets/trailcam_v4
# Turns unknown_check.py's results (one row per box) into one row per photo,
# with what is really in the photo and whether the UNKNOWN check got it right.
# Writes unknown_animals/unknown_report.csv (open it in Excel or Numbers) and prints a summary.
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

results_file = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).parent / "unknown_results.csv")
export_file = sys.argv[2] if len(sys.argv) > 2 else "exports/exportV3.json"
dataset = Path(sys.argv[3] if len(sys.argv) > 3 else "datasets/trailcam_v4")
classes = ["elk", "deer", "bear"]

# What's really in each photo: elk/deer/bear from the label files...
truth = {}
for label in (dataset / "labels" / "val").glob("*.txt"):
    truth[label.stem] = {classes[int(l.split()[0])] for l in label.read_text().split("\n") if l.strip()}

# ...and other animals / people from the Label Studio export (they have no label boxes)
others = {}
for task in json.load(open(export_file)):
    name = Path(task["data"]["gcs_file"].replace("gs://", "").split("/", 1)[1].replace("/", "_").replace(" ", "_")).stem
    labels = {b["value"]["rectanglelabels"][0] for b in task["annotations"][0]["result"]}
    others[name] = sorted(labels - set(classes) - {"Elk_2.0", "Deer_2.0"})

# Group the box rows by photo
boxes = defaultdict(list)
for row in csv.DictReader(open(results_file)):
    boxes[row["image"]].append(row)

report = []
for image, rows in boxes.items():
    stem = Path(image).stem
    real = sorted(truth.get(stem, set())) or others.get(stem) or ["nothing"]
    found = [r for r in rows if r["verdict"] != "EMPTY"]
    said = ", ".join(f'{r["yolo_class"]} {r["yolo_conf"]} (sim {r["similarity"]})' for r in found) or "nothing"
    kept = {r["verdict"] for r in found} - {"UNKNOWN"}       # boxes that passed as elk/deer/bear
    flagged = any(r["verdict"] == "UNKNOWN" for r in found)

    if truth.get(stem):                                        # really elk/deer/bear
        if kept == truth[stem]: result = "OK: right species"
        elif kept: result = "BAD: wrong species"
        elif flagged: result = "BAD: real animal flagged UNKNOWN"
        else: result = "BAD: animal missed"
    elif real != ["nothing"]:                                  # people or other animals
        if kept: result = "BAD: called elk/deer/bear"
        elif flagged: result = "OK: caught as UNKNOWN"
        else: result = "OK: not detected"
    else:                                                      # empty photo
        result = "BAD: false detection" if kept or flagged else "OK: empty"

    short = stem.replace("BestofBestSite1and2and3_20242025_", "")
    report.append({"result": result, "photo": short, "really in photo": ", ".join(real),
                   "YOLO said": said, "flagged UNKNOWN": "yes" if flagged else ""})

report.sort(key=lambda r: (not r["result"].startswith("BAD"), r["result"], r["photo"]))
with open(Path(__file__).parent / "unknown_report.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(report[0]))
    w.writeheader()
    w.writerows(report)

for result, n in sorted(Counter(r["result"] for r in report).items()):
    print(f"{n:3d}  {result}")
print("\nBAD photos:")
for r in report:
    if r["result"].startswith("BAD"):
        print(f'  {r["result"]:<34} {r["photo"][:38]:<38} really: {r["really in photo"]:<12} YOLO: {r["YOLO said"]}')
print("\nWrote unknown_animals/unknown_report.csv")

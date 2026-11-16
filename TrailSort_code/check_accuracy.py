"""
check_accuracy.py 
=================
This is to check OCR accuracy. Target is >= 95% for eac category. 

Takes in an image folder and .csv file to compare OCR results against expected
results stored in the .csv. 

Returns a % of each requirement and each MISS a photo had.
"""

import csv 
import sys
from pathlib import Path

from info_strip_reader import read_strip

def main(folder, labels_csv):
    folder = Path(folder)

    total = date_time_ok = temp_ok = camera_ok = 0 
    misses = [] 

    # Open csv file and removes any hidden BOMs 
    # Ensures csv is read correctly 
    with open(labels_csv, mode="r", encoding="utf-8-sig") as f: 
        
        reader = csv.DictReader(f)

        reader.fieldnames = [name.strip() for name in reader.fieldnames if name]
        
        for row in reader:
            filename = row.get("filename")

            if not filename or "filename" in filename or "-" in filename:
                continue

            total += 1 

            result = read_strip(folder / filename, None, None)

            got_date_time = (
                result["date"].strftime("%m/%d/%Y") if result["date"] else None,
                result["time"].strftime("%I:%M %p") if result ["time"] else None, 
            )

            want_date_time = (row["date"], row["time"])
            want_temp = float(row["temp_f"])
            want_camera = str(row["camera"])

            if got_date_time == want_date_time: 
                date_time_ok += 1
            else: 
                misses.append((row["filename"], "date/time", want_date_time, got_date_time))

            if result["temp_f"] is not None and abs(result["temp_f"] - want_temp) < 0.5: 
                temp_ok += 1
            else: 
                misses.append((row["filename"], "temp", want_temp, result["temp_f"]))

            if result["camera"] is not None and result["camera"] == want_camera:
                camera_ok += 1
            else: 
                misses.append((row["filename"], "camera", want_camera, result["camera"]))

    print(f"Images: {total}")
    print(f"Date/Time (R2, target >= 95%): {date_time_ok / total * 100}%")
    print(f"Temp:     (R5, target >= 95%): {temp_ok / total * 100}%")
    print(f"Camera    (R?, target >= 95%): {camera_ok / total * 100}%")


    for name, field, want, got in misses:
        print(f" MISS {name} {field}: expected {want}, got {got}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
            
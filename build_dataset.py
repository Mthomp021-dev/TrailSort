# Usage: python build_dataset.py EXPORT_JSON DATASET_FOLDER [CLASSES]
#   e.g. python build_dataset.py exports/exportV3.json datasets/trailcam_v4
#        python build_dataset.py exports/exportV5.json datasets/trailcam_v5 elk,deer,bear,coyote,turkey
#        python build_dataset.py exports/exportV6.json datasets/trailcam_v6 "elk,deer,bear,coyote,turkey,bobcat,mountain lion"
# CLASSES defaults to elk,deer,bear. Labels not in CLASSES become background.
# Also writes DATASET_FOLDER.yaml (e.g. datasets/trailcam_v3.yaml) for training.
import json
import re
import sys
from collections import Counter
from pathlib import Path
from google.cloud import storage

classes = sys.argv[3].split(",") if len(sys.argv) > 3 else ["elk", "deer", "bear"]

# Groups held out for validation: never used for training
#   lila_val: LILA photos from camera spots not used in lila_images (training)
val_sites = ["MigrationSep16toOct32025", "S2A", "S2C", "S1", "lila_val"]


# Find which site or folder a photo came from
def get_site(address):
    # LILA photos: lila_val anywhere in the path means val, otherwise train
    # (their filenames could look like site codes, so check this first;
    # some val folders were uploaded inside lila_images/)
    top_folder = address.replace("gs://", "").split("/")[1]
    if top_folder.startswith("lila"):
        return "lila_val" if "/lila_val/" in address else "lila_images"

    # The filename is the part after the last "/"
    filename = address.split("/")[-1]

    # Look for an S, then one or more digits, then optionally one capital letter
    match = re.search(r"S\d+[A-Z]?", filename)
    if match:
        return match.group()

    # No site code in the filename: use the top folder in the bucket instead
    return address.replace("gs://", "").split("/")[1]


# Open the Label Studio export and load it into a list called tasks
export_file = sys.argv[1] if len(sys.argv) > 1 else "exports/export_v2.json"
dataset = Path(sys.argv[2] if len(sys.argv) > 2 else "datasets/trailcam_v2")

with open(export_file) as f:
    tasks = json.load(f)

# List of photos to keep
photos = []
# Count of boxes for labels we don't detect (they become background)
other_labels = Counter()

# OUTER LOOP: go through every photo
for task in tasks:
    address = task["data"]["gcs_file"]
    annotation = task["annotations"][0]

    lines = []

    # INNER LOOP: go through every box on this photo
    for box in annotation["result"]:
        species = box["value"]["rectanglelabels"][0]
         # Partners' labels count as the regular species
        label_fixes = {"Elk_2.0": "elk", "Deer_2.0": "deer"}
        species = label_fixes.get(species, species)

        # Only keep boxes for our classes. Other labels (human, bobcat, ...)
        # get no box, so the photo still trains the model that those are
        # background, not one of our classes.
        if species in classes:
            class_number = classes.index(species)
            value = box["value"]

            # Convert from Label Studio to YOLO
            x_center = (value["x"] + value["width"] / 2) / 100
            y_center = (value["y"] + value["height"] / 2) / 100
            width = value["width"] / 100
            height = value["height"] / 100

            line = f"{class_number} {x_center} {y_center} {width} {height}"
            lines.append(line)
        else:
            other_labels[species] += 1

    photos.append((address, lines))

print(len(tasks), "photos in the export")
print(len(photos), "photos kept")
print("boxes left out as background:", dict(other_labels))


# Count boxes for each site and species
site_counts = Counter()
for address, lines in photos:
    site = get_site(address)
    for line in lines:
        species = classes[int(line.split()[0])]
        site_counts[(site, species)] += 1

for (site, species), count in sorted(site_counts.items()):
    print(site, species, count)


# Split by site: val groups go to val, everything else to train
train_photos = []
val_photos = []
for address, lines in photos:
    if get_site(address) in val_sites:
        val_photos.append((address, lines))
    else:
        train_photos.append((address, lines))

print(len(train_photos), "train photos")
print(len(val_photos), "val photos")


client = storage.Client.create_anonymous_client()   # our connection to Google Cloud


def save_group(group, split_name):
    # Make the folders, e.g. datasets/trailcam/images/train
    images_folder = dataset / "images" / split_name
    labels_folder = dataset / "labels" / split_name
    images_folder.mkdir(parents=True, exist_ok=True)
    labels_folder.mkdir(parents=True, exist_ok=True)

    for address, lines in group:
        # Split "gs://bucket/folder/photo.JPG" into the bucket and the file's path
        bucket_name, blob_name = address.replace("gs://", "").split("/", 1)

        # Local file name: the full path, so names are always unique
        image_name = blob_name.replace("/", "_").replace(" ", "_")
        image_path = images_folder / image_name
        label_path = labels_folder / (Path(image_name).stem + ".txt")

        # Download the photo, unless we already have it
        if not image_path.exists():
            client.bucket(bucket_name).blob(blob_name).download_to_filename(image_path)
            print("downloaded", image_name)

        # Write this photo's label file, one box per line
        label_path.write_text("\n".join(lines))


# Build the full dataset
save_group(train_photos, "train")
save_group(val_photos, "val")


# Write the data yaml that training uses, pointing at this dataset
yaml_path = dataset.with_suffix(".yaml")
yaml_lines = [f"path: {dataset.resolve()}", "train: images/train", "val: images/val", "names:"]
yaml_lines += [f"  {i}: {name}" for i, name in enumerate(classes)]
yaml_path.write_text("\n".join(yaml_lines) + "\n")
print("wrote", yaml_path)

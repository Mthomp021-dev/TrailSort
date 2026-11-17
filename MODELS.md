# Model Runs

One row per training run. Add a row every time you train. All runs are YOLO
detection (Ultralytics) with 3 classes: elk, deer, bear.

| Run folder (`runs/detect/`) | Version | Dataset | Base model | imgsz | Epochs | Batch | mAP50 (val) | Notes |
|---|---|---|---|---|---|---|---|---|
| `train-2` | early test | unknown (see below) | yolo26n.pt | 640 | 50 | 16 | 0.964 | Same settings as train-3. Trained before `datasets/trailcam` was last rebuilt, so the dataset can't be confirmed. Not comparable to v2. |
| `train-3` | **v1** | `datasets/trailcam` (189 train / 49 val) | yolo26n.pt | 640 | 50 | 16 | 0.915 | Built from `exportv1.json`. Not comparable to v2: different val set. |
| `trailcam_v2_1280` | **v2** | `datasets/trailcam_v2` (669 train / 51 val, site split) | yolo26n.pt | 1280 | 100 | 8 | 0.894 | Built from `export_v2.json` by `build_dataset.py`. Val = held-out sites S1, S2A, S2C, MigrationSep16toOct32025. Only `weights/best.pt` and a few images were kept (no `results.csv`); the mAP50 comes from the commit message. |
| `v3_herds_empties_n_1280` | **v3** | `datasets/trailcam_v3` (701 train / 62 val, site split) | yolo26n.pt | 1280 | 100 | 8 | 0.868 | Same settings as v2; only the data changed. **Adds herd photos and more empty photos** (see "What changed in v3" below). Trained in Colab with `train_v3_colab.ipynb` (saved with its output). On the same v3 val set, v2 also scores 0.868 mAP50, so it's a tie on mAP50; v3 is better on mAP50-95 (0.567 vs 0.514) and precision (0.899 vs 0.826), and v2 is better on recall (0.816 vs 0.775). See "v2 vs v3" below. |

Other folders in `runs/detect/` that are **not** training runs:

- `compare_1280`: a `yolo detect val` run (charts only, no weights).
- `v2_on_v3_val`: v2 scored on the v3 val set in Colab (charts only). Its numbers weren't saved in Colab, so they were re-run on the Mac; see "v2 vs v3" below.

## Datasets

| Dataset | Built from | Train | Val | Empty (background) photos | Split |
|---|---|---|---|---|---|
| `datasets/trailcam` | `exportv1.json` | 189 | 49 | not checked | unknown |
| `datasets/trailcam_v2` | `export_v2.json` | 669 | 51 | 10 train, 2 val | by camera site |
| `datasets/trailcam_v3` | `exportV3.json` | 701 | 62 | 20 train, 9 val | by camera site (same val sites as v2) |

Build any dataset with `python build_dataset.py EXPORT_JSON DATASET_FOLDER`,
e.g. `python build_dataset.py exportV3.json datasets/trailcam_v3`. It also
writes the matching yaml (`datasets/trailcam_v3.yaml`).

### What changed in v3

v3 is everything in v2 plus 43 new photos. No photos were removed.

- **Herd photos (26 new).** Photos of elk and deer in groups, with 2 to 5
  animals per photo (59 elk boxes, 22 deer boxes). All 26 have boxes that
  overlap. They teach the model to find each animal separately when
  animals stand in front of each other. Most come from
  `CastleOct3toDec152025`. 4 are in the val set (`MigrationSep16toOct32025`).
- **Empty photos (17 new).** Photos with no animals: snow, vegetation, a moving
  branch, moths, a butterfly, a moved camera, a chipmunk and a skunk (not
  classes we detect). They teach the model to avoid false detections on
  false triggers. Empties went from 12 to 29 (20 train, 9 val).

Because 11 of the new photos fall in held-out val sites, the v3 val set is
different from v2's. That's why v2 is re-scored on the v3 val set.

`Empty Photos.json` was an in-between export (v2 + 16 of the empties). Everything
in it is in `exportV3.json`, so it was never trained on its own.

## v2 vs v3

Both models scored on the same 62 v3 val photos (68 animals), imgsz 1280:

| Model | Precision | Recall | mAP50 | mAP50-95 | Elk mAP50 | Deer mAP50 | Bear mAP50 |
|---|---|---|---|---|---|---|---|
| v2 | 0.826 | **0.816** | 0.868 | 0.514 | **0.936** | 0.815 | 0.855 |
| v3 | **0.899** | 0.775 | 0.868 | **0.567** | 0.916 | **0.826** | **0.862** |

v3 makes fewer false detections (higher precision) and draws tighter boxes
(higher mAP50-95), which fits what the extra empty and herd photos teach.
v2 misses fewer animals (higher recall). Overall mAP50 is a tie.

**Against our goals** (fewer missed photos, better herd detection). The
confidence cutoff is the minimum score a detection needs to count; 0.25 is
Ultralytics' default.

| Cutoff | Model | Animal photos with no detection (of 53) | Herd animals found (of 26) | Empty photos flagged (of 9) |
|---|---|---|---|---|
| 0.25 | v2 | **0** | **19** | 1 |
| 0.25 | v3 | 6 | 18 | 0 |
| 0.10 | v2 | **0** | **21** | 1 |
| 0.10 | v3 | 1 | 20 | 0 |
| 0.05 | v2 | **0** | **23** | 1 |
| 0.05 | v3 | 0 | 20 | 2 |

v3 gives lower confidence scores overall (likely from the extra empty
photos), so at the default cutoff it skips whole photos that v2 catches.
The 26 new herd photos (on top of ~185 already in v2; 211 of 701 v3
training photos have 2+ animals) did not improve herd detection. **v2 stays the
better model for our goals.**

## Current choice: v2 at a 0.1 cutoff

Use `runs/detect/trailcam_v2_1280/weights/best.pt` with `conf=0.1` when
sorting. On the v3 val set it misses no animal photos, finds 21 of 26
herd animals, and wrongly flags 1 of 9 empty photos.

The cutoff (`conf`) is the minimum confidence score (0 to 1) a detection
needs to count. Lower catches more animals but allows more false alarms.
Our top goal is not missing photos, so we use a lower cutoff than the
Ultralytics default of 0.25.

## Error review (v3 val set)

### Herd photos (v2 at 0.1)

All 11 herd photos (2+ animals) in val had at least one animal detected, so
no herd photo would be missed when sorting. v2 missed 5 of 26 animals, one
each in 5 photos:

| Photo | Missed | Box size (% of photo) | Overlap with another animal |
|---|---|---|---|
| S2A IMG_1070 (elk) | 1 elk | 1.4% | none |
| S2C IMG_4299 (bear and cub) | the cub | 2.1% | none |
| Migration IMG_0078 | 1 elk | 1.0% | 4% |
| Migration IMG_0097 (mule deer) | 1 deer | 0.01% | none |
| Migration IMG_0110 | 1 deer | 3.7% | 23% |

4 of the 5 are small, distant animals; only IMG_0110 is an
animals-overlapping miss. **Small, far-away animals are the remaining herd
weakness, not overlap.**

**To check:** the IMG_0097 box is only 0.01% of the photo (a few pixels), so
it may be a labeling mistake. If so, v2 missed 4 of 25.

### Close-up deer called a bear (S1 IMG_0543)

The deer's face fills the frame. It is labeled deer in both `export_v2.json`
and `exportV3.json` (the label never changed). The models are unsure and
guess differently: v3 says bear (0.3), v2 says elk (0.35) or nothing. Few
training photos are extreme close-ups, so the model has little to go on
without a body shape. The photo is still flagged as having an animal, just
with the wrong species.

## Biggest open issues

1. **Close-up photos:** animals right at the camera get the wrong species
   (e.g. S1 IMG_0543, deer face called bear).
2. **Unknown animals:** the model only knows elk, deer and bear, so anything
   else is forced into one of them. On unseen photos v3 tagged a turkey as
   deer and a person as elk. Goal: flag animals outside our three as
   unknown.

Cause of (2): `build_dataset.py` drops every photo containing any other
label (`keep = False`), so 94 photos in `exportV3.json` were never trained
on: human 38, coyote 10, squirrel 10, bird 10, turkey 9, bobcat 6,
racoon 4, mountain lion 4, skunk 2, rabbit 1. The model never saw a person
or a non-target animal, even as background.

Options for (2):

- **Keep those 94 photos as background**: drop only the non-target boxes.
  Teaches "turkey/person is not elk/deer" without turkey boxes.
- **"other" class** (or "human" + "other animal"): pools the rare
  animals so there is enough data.
- **Review folder**: auto-sort only confident detections (e.g. 0.4+), send
  0.1 to 0.4 to a "check me" folder.
- **Two-stage (recommended)**: [MegaDetector](https://github.com/agentmorris/MegaDetector)
  finds any animal or person, then our model labels it elk/deer/bear if
  confident, else "unknown animal". [SpeciesNet](https://github.com/google/cameratrapai)
  can name the unknowns.

## Ideas for v4

1. **Close-up photos:** label 20 to 30 deer, elk and bear photos where the
   animal is right at the camera (face or partial body filling the frame).
2. **Small, distant animals:** add photos with far-away animals, which is
   where herd misses come from. Adding herds in general is not the fix
   (211 of 701 training photos already have 2+ animals).
3. **Try yolo26s** (bigger than yolo26n): better at small and overlapping
   objects.
4. Only needed if we want exact per-photo animal counts; for sorting, v2 at
   0.1 already meets both goals.

## Comparing runs

mAP50 is only comparable between runs that used the **same val set**. The v2
val set holds out whole camera sites, which is harder (and a more honest test)
than the v1 val set, so v1's higher number does not mean v1 is better.

## Checklist for new runs

1. Build each dataset into a new folder (e.g. `datasets/trailcam_v3`) so
   `build_dataset.py` writes a new yaml (`datasets/trailcam_v3.yaml`), and
   don't edit it after training. Run `args.yaml` files only record the yaml's
   filename, not what it pointed to; the Colab notebook copies the yaml into
   the run folder for that reason.
2. Name the run after what's in it, e.g. `name=v3_herds_empties_n_1280`.
3. If training in Colab, download the **whole** run folder, not just
   `best.pt`.
4. Add a row to the table above.

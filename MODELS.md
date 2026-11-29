# Model Runs

One row per training run. Add a row every time you train. All runs are YOLO
detection (Ultralytics) with 3 classes: elk, deer, bear.

Folders: `exports/` (Label Studio exports), `notebooks/` (Colab training
notebooks, saved with their output), `models/` (copies of `best.pt` to upload
to Colab), `runs/detect/` (one folder per run), `datasets/` (built by
`build_dataset.py`, not in git), `presentation/` (final deck),
`unknown_animals/` (unknown-animal test: `unknown_check.py` flags detections
that don't look like their class, `unknown_report.py` scores the results).

| Run folder (`runs/detect/`) | Version | Dataset | Base model | imgsz | Epochs | Batch | mAP50 (val) | Notes |
|---|---|---|---|---|---|---|---|---|
| `train-2` | early test | unknown (see below) | yolo26n.pt | 640 | 50 | 16 | 0.964 | Same settings as train-3. Trained before `datasets/trailcam` was last rebuilt, so the dataset can't be confirmed. Not comparable to v2. |
| `train-3` | **v1** | `datasets/trailcam` (189 train / 49 val) | yolo26n.pt | 640 | 50 | 16 | 0.915 | Built from `exportv1.json`. Not comparable to v2: different val set. |
| `trailcam_v2_1280` | **v2** | `datasets/trailcam_v2` (669 train / 51 val, site split) | yolo26n.pt | 1280 | 100 | 8 | 0.894 | Built from `export_v2.json` by `build_dataset.py`. Val = held-out sites S1, S2A, S2C, MigrationSep16toOct32025. Only `weights/best.pt` and a few images were kept (no `results.csv`); the mAP50 comes from the commit message. |
| `v3_herds_empties_n_1280` | **v3** | `datasets/trailcam_v3` (701 train / 62 val, site split) | yolo26n.pt | 1280 | 100 | 8 | 0.868 | Same settings as v2; only the data changed. **Adds herd photos and more empty photos** (see "What changed in v3" below). Trained in Colab with `train_v3_colab.ipynb` (saved with its output). On the same v3 val set, v2 also scores 0.868 mAP50, so it's a tie on mAP50; v3 is better on mAP50-95 (0.567 vs 0.514) and precision (0.899 vs 0.826), and v2 is better on recall (0.816 vs 0.775). See "v2 vs v3" below. |
| `v4` | **v4** | `datasets/trailcam_v4` (767 train / 90 val, site split) | yolo26n.pt | 1280 | 100 | 8 | 0.876 | Same settings as v3; only the data changed. Built from `exportV3.json` with the new `build_dataset.py`, which keeps the 94 photos with people and other animals (human 48 boxes, turkey 12, bird 14, coyote 11, ...) as background instead of dropping them. Trained in Colab with `train_v4_colab.ipynb` (saved with its output; 3.25 hours). From Drive only `weights/best.pt`, `results.csv` and `results.png` were downloaded (no `train_batch` images); the val charts and `val_batch` images were re-made on the Mac with `yolo detect val` (mAP50 0.875, matching Colab). On the same v4 val set v3 scores 0.766. See "v3 vs v4" below. |
| `v5` | **v5** | `datasets/trailcam_v5` (868 train / 90 val, site split) | yolo26n.pt | 1280 | 100 | 8 | 0.787 (5 classes) | Same settings as v4. **5 classes: elk, deer, bear, coyote, turkey.** Built from `exports/exportV5.json` = exportV3 + 99 LILA photos in the bucket's `lila_images/` folder (44 coyote, 88 turkey boxes; from NACTI, Caltech Camera Traps, Oregon Critters, Seattle(ish), Felidae, ENA24, California Small Animals) + 2 Castle photos. LILA photos are all in train; val is the same 90 photos as v4. Trained in Colab (browser) with `notebooks/train_v5_colab.ipynb` (3.66 hours; saved with output). Colab run name `v5_coyote_turkey_n_1280`; downloaded `best.pt`, `results.csv`, `goal_check.txt` and the yaml only. mAP50 is over 5 classes, so compare per class with v4 (see "v4 vs v5"). |
| `v6` | **v6** | `datasets/trailcam_v6` (1344 train / 196 val, site split) | yolo26n.pt | 1280 | 100 | 8 | 0.727 (11 classes; best epoch 80: 0.741) | Same settings as v5. **11 classes: elk, deer, bear, coyote, turkey, bobcat, mountain lion, dog, fox, racoon, human.** Built from `exports/exportV6.json` (more LILA photos; `exports/exportV6_dropped.txt` lists 138 photos left out). Val adds LILA photos from camera spots not used in training (`lila_val/`), so it's 196 photos, not v5's 90: mAP50 is **not comparable** with v4/v5. Trained in Colab with `notebooks/train_v6_colab.ipynb`, run name `v6_11class_n_1280`. Kept in git: `best.pt`, `results.csv`, `goal_check.txt`, the yaml; `val_predictions/` and `photo_sheets/` are local only (590 MB). See "v5 vs v6". |

Other folders in `runs/detect/` that are **not** training runs:

- `compare_1280`: a `yolo detect val` run (charts only, no weights).
- `v4/test_photos_conf0.1`: v4's boxes (colored) and the labels (white) drawn on all 90 v4 val photos at a 0.1 cutoff, sorted into missed / wrong tag / found / correctly ignored. Local only (352 MB, not in git).
- `v2_on_v3_val`: v2 scored on the v3 val set in Colab (charts only). Its numbers weren't saved in Colab, so they were re-run on the Mac; see "v2 vs v3" below.

## Datasets

| Dataset | Built from | Train | Val | Empty (background) photos | Split |
|---|---|---|---|---|---|
| `datasets/trailcam` | `exportv1.json` | 189 | 49 | not checked | unknown |
| `datasets/trailcam_v2` | `export_v2.json` | 669 | 51 | 10 train, 2 val | by camera site |
| `datasets/trailcam_v3` | `exportV3.json` | 701 | 62 | 20 train, 9 val | by camera site (same val sites as v2) |
| `datasets/trailcam_v4` | `exportV3.json` (new `build_dataset.py`) | 767 | 90 | 86 train, 37 val (28 of the val ones show people or other animals) | by camera site (same val sites as v2) |
| `datasets/trailcam_v5` | `exports/exportV5.json`, classes `elk,deer,bear,coyote,turkey` | 868 | 90 | train: coyote 52 boxes, turkey 94; val: coyote 3, turkey 6 | by camera site (same val photos as v4) |
| `datasets/trailcam_v6` | `exports/exportV6.json`, 11 classes (see v6 row) | 1344 | 196 | val: 90 v5 val photos + 106 LILA val photos | by camera site; LILA by camera spot (`lila_val/`) |

Build any dataset with `python build_dataset.py EXPORT_JSON DATASET_FOLDER`,
e.g. `python build_dataset.py exports/exportV3.json datasets/trailcam_v3`. It also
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

## v3 vs v4

Both scored on the same 90 v4 val photos (53 with elk/deer/bear, 37 without;
28 of those 37 show people, coyotes, bobcats, turkeys, skunks or a raccoon).

| Model | Precision | Recall | mAP50 | mAP50-95 | Elk mAP50 | Deer mAP50 | Bear mAP50 |
|---|---|---|---|---|---|---|---|
| v3 | 0.737 | **0.730** | 0.766 | 0.506 | 0.881 | 0.780 | 0.638 |
| v4 | **0.907** | 0.703 | **0.876** | **0.571** | **0.922** | **0.812** | **0.894** |

**Against our goals**, by cutoff (`runs/detect/v4/goal_check.txt`;
run on the Mac CPU, because the Mac GPU mode (`mps`) gave wrong v3 results):

| Cutoff | Model | No-animal photos wrongly tagged (of 37) | Animal photos with no detection (of 53) |
|---|---|---|---|
| 0.5 (app default) | v3 | 11 | 9 |
| 0.5 (app default) | v4 | **3** | **7** |
| 0.25 | v3 | 17 | 6 |
| 0.25 | v4 | **6** | **4** |
| 0.10 | v3 | 21 | **1** |
| 0.10 | v4 | **8** | 2 |
| 0.05 | v3 | 24 | **0** |
| 0.05 | v4 | **9** | 1 |

Keeping people and other animals as background worked: at 0.1, wrong tags
drop from 21 to 8 of 37. v4 correctly ignores 10 of 12 people photos (v3: 1
of 12), all skunks and the raccoon, 3 of 4 turkeys and 4 of 6 bobcats. v4
misses one more animal photo than v3 at 0.1 and 0.05.

What v4 still gets wrong at 0.1:

- **Coyotes:** all 3 called deer, two with high confidence (0.78, 0.84). Only
  11 coyote boxes in training; coyotes look more like deer than people do.
- People: 2 of 12 (bear 0.71, bear 0.36). Bobcats: 2 of 6 (deer 0.14, bear
  0.35). Turkeys: 1 of 4 (deer 0.17).
- Missed animal photos: Migration IMG_0109 (2 deer; v3 found one at 0.72, v4
  nothing) and S2A IMG_1088 (bull elk; v4 only 0.07).
- **The close-up deer (S1 IMG_0543) got worse:** v4 says bear at 0.81 (v3: bear
  0.19). Close-ups are still unsolved and need more close-up training photos.

## Two-stage test: MegaDetector + v4

[MegaDetector v5a](https://github.com/agentmorris/MegaDetector) (`pip install
megadetector`, version 10.0.28, MIT license) finds any animal, person or
vehicle but doesn't name the species. Combined with v4:

1. MegaDetector box, **person** (conf 0.2+): photo is **human**.
2. MegaDetector box, **animal** (conf 0.2+): if a v4 box (conf 0.25+) overlaps
   it (IoU 0.3+), use v4's species; otherwise **unknown animal**.
3. Nothing from MegaDetector: **empty** (v4 boxes alone are ignored).

On the same 90 v4 val photos:

| Photos | v4 alone at 0.1 | MegaDetector + v4 |
|---|---|---|
| 53 with elk/deer/bear | 51 found, **2 missed** | 50 named, 3 sent to unknown, **0 missed** |
| 12 with people | 10 ignored, 2 called bear | **12 sorted as human** |
| 16 with other animals | 10 ignored, 6 called elk/deer/bear | **11 sorted as unknown animal**, 5 called elk/deer/bear |
| 9 empty | 9 empty | 9 empty |

The two-stage setup loses no animal photos and sends every person to "human".
The 3 elk/deer/bear photos it sends to unknown are v4's 2 misses (Migration
IMG_0109, S2A IMG_1088) plus S1 IMG_0441 (deer buck, v4 only 0.48 on the
MegaDetector box).

What it can't fix: v4 **confidently** naming the wrong species. All 3 coyotes
are still called deer and 2 bobcats bear (S2A IMG_1293, IMG_1295), because
MegaDetector correctly finds an animal and v4 is sure it's ours. Raising
v4's cutoff doesn't help much: at 0.6 only 1 more is caught and 9 real
elk/deer/bear go to unknown. The fix for those is coyote and bobcat
training photos, or a species classifier such as
[SpeciesNet](https://github.com/google/cameratrapai) for the second stage.

MegaDetector at a 0.1 cutoff gives the same results, except it flags 1 empty
photo as an unknown animal.

## v4 vs v5

Same 90 val photos (53 elk/deer/bear, 37 without; 3 coyote and 4 turkey
photos among the 37). Per-class mAP50 from training's final validation:

| Model | Elk | Deer | Bear | Coyote | Turkey |
|---|---|---|---|---|---|
| v4 | **0.922** | **0.812** | **0.894** | n/a | n/a |
| v5 | 0.888 | 0.776 | 0.777 | 0.806 | 0.688 |

Against our goals (`runs/detect/v5/goal_check.txt`):

| Cutoff | Model | Wrong elk/deer/bear tags (of 37) | Missed animal photos (of 53) | Coyote named (of 3) | Turkey named (of 4) |
|---|---|---|---|---|---|
| 0.5 | v4 | 3 | 7 | 0 | 0 |
| 0.5 | v5 | **2** | 7 | **3** | **2** |
| 0.25 | v4 | 6 | 4 | 0 | 0 |
| 0.25 | v5 | **5** | **2** | **3** | **4** |
| 0.10 | v4 | 8 | 2 | 0 | 0 |
| 0.10 | v5 | **6** | **1** | **3** | **4** |
| 0.05 | v4 | 9 | 1 | 0 | 0 |
| 0.05 | v5 | **8** | 1 | **3** | **4** |

v5 names all 3 coyotes (0.55, 0.72, 0.55; v4 called all three deer) and all 4
turkeys at 0.1 to 0.25, and is equal or better than v4 on both original goals
at every cutoff. Cost: elk/deer/bear mAP50 dropped, most for bear (0.894 to
0.777). With only 3 coyote and 4 turkey val photos, those results are a
direction, not proof.

**Correction: how photos are padded changes v5's coyote results.** The Colab
goal check passed all 90 photos in one `predict` call. Because the photos
have different sizes, YOLO pads each one to a 1280x1280 square. The TrailSort
app calls the model one photo at a time, and then YOLO pads to a rectangle
(e.g. 1280x736). Same pixels, different answers: S1 IMG_0702 is "coyote 0.55,
deer 0.39" as a square but "deer 0.73, coyote 0.34" as a rectangle. Re-run
one photo at a time, like the app (`runs/detect/v5/goal_check_single_photo.txt`):

| Cutoff | Model | Wrong elk/deer/bear tags (of 37) | Missed animal photos (of 53) | Coyote named (of 3) | Coyote is the top guess | Turkey named (of 4) |
|---|---|---|---|---|---|---|
| 0.25 | v4 | 7 | **2** | 0 | 0 | 0 |
| 0.25 | v5 | **5** | 3 | **3** | **1** | **3** |
| 0.10 | v4 | 9 | 2 | 0 | 0 | 0 |
| 0.10 | v5 | **5** | 2 | **3** | **1** | **4** |

So, as the app runs it, v5 always draws a coyote box but only 1 of 3 coyotes
gets coyote as its strongest guess (IMG_0445, 0.87); the other two are
deer first. Turkeys and fewer wrong tags hold up. MegaDetector + v5 (same
one-photo-at-a-time boxes, MegaDetector 0.2, v5 0.25, most confident
overlapping v5 box) still calls 2 coyotes deer, because MegaDetector finds the
animal but can't name it. v4's numbers barely change between the two ways.

What v5 still gets wrong at 0.1 (square padding, Colab):

- **Double boxes on coyotes:** 2 of 3 coyote photos also get a weaker deer box
  on the same animal (0.39, 0.30). Gone at a 0.4 cutoff.
- People: Migration IMG_0188 called bear 0.79 (v4: bear 0.36). Bobcats:
  IMG_1295 bear 0.77, IMG_1292 coyote 0.70. A butterfly (S2C IMG_6766) elk 0.37.
- Elk vs deer mix-ups on S1/S2A deer (e.g. S1 IMG_0720 deer called elk 0.80).
- Missed: S1 IMG_0441 (deer buck). S2A IMG_1374 (bear) called deer.
- **Close-up deer (S1 IMG_0543):** bear 0.25 (v4: bear 0.81), still wrong.

## SpeciesNet test

[SpeciesNet](https://github.com/google/cameratrapai) (`pip install speciesnet`,
version 5.0.6, model 4.0.3a, Apache 2.0) runs MegaDetector and then names
each animal box (~2,000 species), here with `--country USA`. Its names map
to ours: elk / "cervus species" = elk, mule deer / white-tailed deer = deer,
American black bear = bear. Any other species name is kept as that animal
(coyote, bobcat, ...). When it only gives a vague answer ("animal",
"mammal", "cervidae family"), v4 names the box instead (v4 conf 0.25+,
IoU 0.3+), else unknown animal.

Same 90 v4 val photos:

| Photos | v4 alone at 0.1 | MegaDetector + v4 | SpeciesNet alone | **SpeciesNet + v4 for vague** |
|---|---|---|---|---|
| 53 elk/deer/bear: right species | 44 | 47 | 50 | **52** |
| 53 elk/deer/bear: wrong species | 7 | 3 | 0 | 0 |
| 53 elk/deer/bear: unknown/other | 0 | 3 | 3 | 1 |
| 53 elk/deer/bear: missed | 2 | 0 | 0 | 0 |
| 12 people: called elk/deer/bear | 2 | 0 | 0 | 0 |
| 16 other animals: called elk/deer/bear | 7 | 5 | 0 | 0 |
| 9 empty: flagged | 0 | 0 | 0 | 0 |

SpeciesNet named all 3 coyotes, 6 bobcats, 4 turkeys, 2 skunks and the
raccoon correctly (0.93 to 1.00), and all 12 people. It also got the
close-up deer (S1 IMG_0543) right as mule deer (0.98), which v4 calls bear.
Its one miss: S2A IMG_1380 (bear) called wild boar (0.79; black bear was
its 2nd choice).

Caveats: 90 photos is a small test (only 3 coyotes). The photo-level
"right species" count doesn't check animal counts in herds. SpeciesNet is a
bigger model than v4, so sorting is slower.

## v5 vs v6

Same 196 v6 val photos, one photo at a time (`runs/detect/v6/goal_check.txt`):

| Cutoff | Model | Wrong elk/deer/bear tags (of 37) | Missed elk/deer/bear photos (of 53) |
|---|---|---|---|
| 0.5 | v5 | 2 | **8** |
| 0.5 | v6 | **1** | 10 |
| 0.25 | v5 | 5 | **3** |
| 0.25 | v6 | **2** | 8 |
| 0.1 | v5 | 5 | **2** |
| 0.1 | v6 | **2** | 6 |

Top guess right (conf 0.1+): elk 17/17, deer 15/24, bear 8/12 (v5: 11/12),
coyote 12/22, turkey 19/23, bobcat 14/23, mountain lion 9/15, dog 8/15,
fox 5/12, racoon 4/10, human 12/12.

**Why bear dropped:** the bear training data is the same as v5 (82 boxes, 66
photos), but only 1 of those 66 photos is night/IR, against 89% of racoon,
76% of fox and 61% of bobcat photos. v6 loses only 4 hard bears: two
night/IR blurs (S2A IMG_1374 called bobcat 0.60, IMG_1380 racoon 0.78) and
two close-ups (S2C IMG_1475 elk 0.51, Migration IMG_0045 elk 0.20). v5
only got IMG_1380 and IMG_0045 at 0.36 and 0.34 (bear was the default for
dark fur with 5 classes) and also missed IMG_1374 (deer). Fix if retrained:
night/IR bear photos and bear close-ups.

## Two-stage: MegaDetector + v6

`TrailSort_code/two_stage_detector.py` (branch `megadetector-two-stage`)
runs MegaDetector v5a (0.2) and v6 (0.25): person = human, animal with an
overlapping v6 box (IoU 0.3+) = v6's species, animal with no v6 box =
`unknown_animal`, nothing = empty. In herds, unnamed animals get the species
v6 found elsewhere in the same photo. Same constructor and `detect()` as
`detector.py`, so the app can switch with one import.

On the 196 v6 val photos: 134 right. All 11 photos with no labeled animal
correct (9 empty, 2 skunks sent to unknown_animal), people 12/12, elk 17/17,
deer 16/24, turkey 19/23, bobcat 13/23, coyote 12/22, bear 8/12, mountain
lion 9/15, dog 8/15, fox 5/12, racoon 4/10. Remaining errors are v6 naming
the wrong species, which MegaDetector can't fix.

## Earlier choice: v2 at a 0.1 cutoff

(Made before v4. The team later chose v3 over v2; v4 beats v3 on wrong tags.)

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

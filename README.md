# TrailSort

**AI trail camera wildlife identifier.** Point TrailSort at a folder of trail
camera photos and it removes empty shots, identifies each species with a
confidence score, reads the date, time and temperature from the camera's info
strip, and sorts everything into species folders with CSV logs ready for
analysis.

Stakeholder: Colorado Parks and Wildlife (CPW)
Course: CS 3300 Introduction to Software Engineering, UCCS

## Why

Biologists can have 50,000+ camera photos to sort by hand, many of them false
triggers. TrailSort aims to cut hours of manual sorting down to minutes while
sending uncertain IDs to a human for review.

## How it works

1. **Import**: load JPG/PNG images from an SD card folder (including subfolders).
2. **Identify**: detect animals, then classify species with a confidence score.
   Confidence below the threshold (default 70%) goes to `needs_review/`.
3. **Read the info strip**: OCR (Tesseract) extracts date, time, temperature
   and camera ID. Photos here have no usable date metadata, so OCR on the strip
   is the date/time source.
4. **Sort and export**: copy images into species folders and write per-species
   and master CSV files.

```
results/
├── mule_deer/        
├── black_bear/      
├── needs_review/
├── empty/
└── species_all.csv  
```

## Privacy and ethics

- Photos containing people are excluded from outputs; only a count is logged.
- GPS data is stripped from all exported files to protect sensitive species.
- Only footage we own or have permission to use is used for development.
- Accuracy claims are measured results only. The tool is not infallible.

## Licensing
This software is licensed under the GNU Affero General Public License v3.0 (AGPL-3.0). 

Under this license, you may use, modify, and distribute this code, but modified versions must
note what was changed, stay under AGPL-3.0, and make their source code available,
including to users who interact with it over a network.
This summary is not a substitute for the license text.

See the [LICENSE](LICENSE) file for more details. 



Copyright (C) 2026 Mindy Thompson, Lauren Freiler, Isaiah Hoffer

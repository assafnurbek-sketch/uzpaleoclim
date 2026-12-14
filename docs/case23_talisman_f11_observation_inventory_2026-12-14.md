# Case 23 — Talisman F11 observation inventory and source-integrity audit

## Purpose

Case 23 inventories the three original NOAA F11 files after Case 21 has downloaded and preserved them. It verifies each file against the SHA-256 and byte length recorded in the source manifest, then reports un-commented data-row counts, consistent row widths, exact duplicate rows, and NOAA variable-definition lines.

## Run

From the repository root:

\`\`\`bash
python scripts/inventory_talisman_f11_observations.py
\`\`\`

The script reads \`data/raw/talisman_f11/\` and writes \`reports/case23/f11_observation_inventory.json\`. Paths can be overridden with \`--raw-dir\` and \`--output\`.

## Safety and scientific limits

- Source files are read-only; no original bytes are changed.
- A missing file, changed SHA-256, byte-length mismatch, empty data section, or inconsistent row width stops the inventory.
- NOAA \`##\` variable-definition lines are retained verbatim. This script does not infer column names, units, isotope meaning, trace-element meaning, or sentinel values.
- The 33 commented U-Th dated horizons are not assigned to individual observation rows.
- No age-depth model, chronology interpolation, COPRA posterior, resampling, or climate conversion is performed.
- The drought/PCA index remains a separate published derived series, not an independent fourth proxy.

Tests use synthetic fixtures only. They validate file-integrity and structural behavior; they are not paleoclimate observations and do not establish that the real NOAA files have passed this inventory.

## Prerequisites and next step

Run Case 21 to obtain the original NOAA files and manifest. Run this inventory against those downloaded files. Case 24 must not assign ages to observations until the actual variable definitions, row structure, depth convention, and chronology evidence have been reviewed from the preserved originals.

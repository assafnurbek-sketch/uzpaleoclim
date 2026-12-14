# Case 24 — F11 chronology structural checks and age-model readiness gate

## Purpose

Case 24 checks the NOAA F11 U-Th dated-horizon table for required fields, 33 unique sample IDs, unique numeric depths, finite corrected ages, positive source-reported marginal 2σ uncertainties, and monotonic corrected ages with depth.

## Run

\`\`\`bash
python scripts/case24_f11_chronology_readiness_gate.py
\`\`\`

The default input is \`data/raw/talisman_f11/tan2024-f11_iso.txt\`. The report is written to \`reports/case24/f11_chronology_readiness.json\`.

## Decision

A structurally valid dated-horizon table does not automatically authorize age assignment to proxy observations. This case deliberately does not convert 2σ to 1σ, sample an assumed probability distribution, interpolate ages, or run COPRA. The source's marginal horizon uncertainties do not supply a complete age-model posterior or cross-depth covariance.

Observation age assignment remains blocked until Case 23 has been run on the actual original files, the proxy observation depth field and units have been inspected, uncertainty assumptions and model settings have been reviewed, and an independent age-model validation plan is approved.

Tests use synthetic fixtures only and do not establish the real NOAA source's structural status.

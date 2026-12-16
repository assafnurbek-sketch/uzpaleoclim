# Tonnel'naya source acquisition and trace-element QA — 2026-12-17

Status: complete raw-file acquisition and conservative depth crosswalk; **not production integration**. Source: NOAA/WDS study 21350, dataset DOI 10.25921/73x9-kn53, Cheng et al. (2016), publication DOI 10.1038/srep36975. The four exact NOAA URLs, byte sizes, row counts, missing values, hashes, age checks, hiatuses and per-depth mismatch records are in `tonnelnaya_trace_audit.json`. Both previously archived isotope files were independently downloaded and proven byte-identical to the existing repository copies. The two element files retain their original bytes (including original line endings). SHA-256 values are locally calculated fingerprints, not published checksums.

## Source-level results

| Measure | TON-1 | TON-2 |
|---|---:|---:|
| Element rows (Sr/Ca and S/Ca both present) | 2007 | 1276 |
| Isotope table rows / paired nonmissing | 3820 / 3791 | 2489 / 2467 |
| Distinct element depths | 1949 | 1227 |
| Shared exact depths (unique) | 1949 | 1219 |
| Shared depths with identical NOAA age | 1949 | 1202 |
| Shared depths with different NOAA age | 0 | 17 |
| Repeated element depth groups | 58 | 49 |
| Inferred monotonic scan runs (from raw order) | 5 | 2 |
| Hiatus boundaries | 7 | 9 |
| Active U–Th horizons | 27 | 46 |
| Three-proxy exact-depth candidates passing conservative screening | 1701 | 1066 |

Both element columns are raw dimensionless ITRAX ratios, not concentrations, rainfall or air temperature. Distinct repeat measurements are retained with original line numbers, not averaged or dropped from the archive. Scan-run IDs are inferred from resets in observed depth, **not laboratory-confirmed scan identifiers**. Any overlap between inferred run ranges is excluded from the conservative unique-depth candidate set.

## Corrections to the previous audit

- TON-1 at 1.5 mm is **8171 cal yr BP** in the isotope file and 8171 ± 110 yr in the U–Th table. The previously reported 7969 BP is at 0.0 mm, not 1.5 mm. There is no 202-year exact-depth discrepancy at this anchor. This supersedes the earlier closure/remediation audit claim.
- TON-2 at 1.5 mm remains 950 BP vs 691 ± 92 yr at the dated horizon, a 259-year discrepancy. The isotope measurement and the radiometric date must both remain unchanged and labeled. Neither element file contains 1.5 mm. TON-2 trace-element coverage starts at 5.2 mm.
- Active date count is 73 (27+46) in the NOAA/SISAL-derived tables; do not confuse this with an independently reconciled original-paper date count. There are 16 hiatuses (7+9), not 46 hiatuses in TON-2.
- TON-2 element and isotope age values differ by 2–79 years at 17 common exact depths, 5.2–8.4 mm, with trace-element ages older. All are excluded from same-age pairing until age-model provenance is resolved.
- TON-1 isotope source ages contain eight adjacent one-year decreases at 167.5–169.0 mm; retained and recorded, not silently smoothed. This interval has a bracket crossing the 169.05 mm hiatus and is excluded from the screened candidate set. The element source order resets four times in TON-1 and once in TON-2. These reset intervals are not automatically geological reversals.

## Integration decision

Archive all raw observations and retain each variable separately. Permit only descriptive comparisons of the conservative matched subset after four-direction integration is reviewed. The 2767 candidate rows are a depth/age and hiatus screening result, **not an age-model posterior, validated climate event series or numerical humidity estimate**. No averaging of repeats, age substitution, cross-hiatus interpolation, extrapolation or climate-variable transfer is performed. Maintain ISO-001/ISO-002 disabled for TON.

Reproduce from repository root:
```sh
python scripts/audit_tonnelnaya_trace_elements.py data --output /tmp/ton-audit
python -m unittest discover -s tests -p test_tonnelnaya_trace_audit.py -v
```
The SHA-256 and exact-source regression test ran locally successfully against the four original files. Full application CI and API/UI testing were not run in this audit. No production proxy product rebuilt and no Render deployment initiated.

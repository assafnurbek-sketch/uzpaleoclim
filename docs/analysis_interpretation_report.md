# UzPaC analysis interpretation and conclusions

## Purpose

The results page presents a readable, period-specific interpretation instead of exposing raw API status strings as the primary output. The report is available in Uzbek and English and follows the selected CE interval.

## Report structure

1. **Selected period and status** — exact inclusive CE bounds, descriptive report status, and separate scientific-reconstruction status.
2. **Key indicators** — registered datasets, documented period overlap, out-of-period and undocumented coverage, selected-period speleothem observations, calibrated-model count, and regional evidence counts.
3. **Findings** — concise explanations of what the counts mean and what they do not prove.
4. **Conclusions** — bounded statements based on the registered evidence only.
5. **Proxy series** — each cave/core/isotope series is kept separate; source units, sample count, mean, standard deviation, minimum, and maximum are shown only when observations exist in the selected interval.
6. **Dataset inventory** — provenance class, source status, selected-period coverage status, and registry row count.
7. **Regional evidence and source catalogue** — period-matched, out-of-period, and date-unresolved evidence remain distinct; unresolved candidate sites are not promoted to confirmed membership.
8. **Next scientific tasks** — data coverage, proxy-specific calibration, and regional source/chronology completion.
9. **Technical JSON** — raw API payload remains available in a collapsed details panel for audit and reproducibility.

## Status semantics

- EXPLORATORY: descriptive inventory or proxy statistics; not an absolute climate reconstruction.
- VALIDATED: only used when the calibration report explicitly states scientific_status=VALIDATED and reports at least one scientifically calibrated model.
- BLOCKED: scientific reconstruction cannot be claimed from the current evidence/readiness state.

The report status and scientific-reconstruction status are independent. A descriptive report can be EXPLORATORY while scientific reconstruction is BLOCKED.

## Interpretation safeguards

- Registry coverage overlap is not proof of complete observations.
- NOT_DOCUMENTED is not equivalent to data absence.
- NO_OVERLAP means the registered period does not overlap the selected interval.
- Speleothem δ18O and δ13C remain separate proxy series in their source units; no conversion to °C or mm is inferred.
- Summary means and standard deviations are descriptive only. The report does not infer a trend, climate anomaly, causal relationship, or palaeotemperature.
- Regional evidence with unparseable dates is shown as unresolved, not counted as evidence for the selected period.
- A numerical regional climate ranking remains blocked unless the upstream evidence API explicitly permits it.
- Unknown source/status codes are displayed as recorded rather than guessed or silently translated.

## Architecture

uzpac/api/analysis_interpretation.py is a deterministic report builder. It accepts the existing data-analysis and regional-evidence API payloads and returns a structured bilingual JSON report. /api/analysis_report assembles those inputs for one explicit period. The frontend renders the structured report using the active UZ or EN language selection and re-renders cached report data when the language changes.

No generative AI call is used to write conclusions. This makes the same evidence produce the same interpretation and keeps every statement auditable against the API payload.
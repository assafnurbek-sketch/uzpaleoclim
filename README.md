# UzPaC — Uzbekistan Paleoclimate Research Platform

**Version:** 1.1.1 — Render routing and API stability hotfix on the 1.1.0 engineering baseline; not independently scientifically validated.

UzPaC is an open-source research prototype for organizing archaeological site
metadata, instrumental climate inputs, proxy records, and exploratory
paleoclimate/agroecological analyses for Uzbekistan and Central Asia.

**Scientific status:** the repository contains legacy scripts and custom
prototype algorithms. Their outputs must not automatically be interpreted as
validated paleoclimate reconstructions, observed river discharge, or crop yield.
Input provenance, calibration domain, chronology uncertainty, and independent
validation must be checked for each analysis. Missing or unverified inputs are
not to be replaced silently with synthetic values.

## Requirements

- Python 3.11 or newer
- Runtime dependency: `gunicorn` is listed for deployment compatibility.
- Development tools: Ruff and jsonschema (see `requirements-dev.txt`).

## Local setup

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app_web.py
```

The current web application is a legacy synchronous HTTP server. Do not expose
it publicly without a deployment review, request limits, and production
hardening. Expensive analysis runs execute inside the request lifecycle.

## Command-line analysis

List sites and inspect CLI options:

```bash
python uzpaleoclim.py --list-sites
python uzpaleoclim.py --help
```

An example historical analysis invocation (only use after confirming required
local proxy and climate inputs are available):

```bash
python uzpaleoclim.py --site axsikent --start 300 --end 400 --step 10
```

## Tests and contract validation

```bash
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
python tests/check_js_syntax.py
python audit_data_registry.py
python scripts/audit_d18o_sources.py
python scripts/validate_contracts.py
python -m ruff check uzpac tests/test_domain_contracts.py tests/test_contract_registry.py scripts/validate_contracts.py
```

GitHub Actions runs the supported runtime compile set, unit/regression tests,
JSON Schema validation, and linting for the new domain/API foundation. Legacy
one-off patch scripts and research prototypes are deliberately not executed by
CI.

## Repository structure

- `data/`: source datasets, caches, registries, and derived data. These are not
  yet fully separated into immutable raw, normalized, and derived layers.
- `results/`: historical and generated reports. Tracked outputs may be legacy
  artifacts; their provenance must be verified before scientific reuse.
- `schemas/`: run-manifest/module contracts, dataset registry, proxy measurement and archaeobotanical sample schemas.
- `data/dataset_registry.json`: initial dataset inventory; entries remain subject to source/chronology review.
- `DATA_GOVERNANCE.md` and `ML_METHODS.md`: provenance policy and reconstruction-method caveats.
- `audit_data_registry.py`: read-only file-integrity and registry audit.
- `scripts/audit_d18o_sources.py`: read-only NOAA-to-clean-CSV δ18O source and chronology audit; it never edits source files.
- `uzpac/domain/`: evidence, method-card, and run-manifest contracts.
- `uzpac/api/`: request validation, API error taxonomy, and download path
  security helpers.
- `tests/`: unit and scientific regression tests.
- `docs/a0-a9-architecture-audit-baseline-2026-12-12.md`: repository audit.
- `docs/a1-a9-implementation-plan.md`: delivered foundations and remaining
  validation/release blockers.

## Scientific evidence policy

- Do not invent provenance records for data whose origin cannot be established.
- Do not treat synthetic, imputed, unreviewed, or unknown inputs as verified
  calibration evidence.
- Do not extrapolate beyond proxy coverage unless a separately reviewed method
  explicitly authorizes it.
- Preserve units, chronology conventions, source identifiers, checksums, and
  uncertainty.
- Report unavailable inputs and partial coverage instead of presenting a
  complete-looking result.
- A passing software test is not a substitute for independent scientific
  validation.

## Module status

The M01–M15 registry currently documents required evidence, methods, validation
criteria, and known blockers. New module contracts are marked
`specification_only` until implementation and validation are independently
demonstrated. The platform is not yet ready for a scientific or production release.

## Development and release safety

Work on a feature branch, keep changes small, and add regression tests before
changing scientific calculations. Merge engineering changes only after CI and
code/security review pass. Do not deploy to production or describe results as
scientifically validated until data provenance checks, independent validation,
and production smoke tests have passed.

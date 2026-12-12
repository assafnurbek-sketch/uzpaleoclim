# UzPaC Phase 7.3–7.6 — controlled pseudoproxy experiments, verification and external-comparison gate

**Date:** 2026-12-12  
**Branch:** \`feature/phase7-pseudoproxy-experiments\`  
**Scientific status:** controlled method demonstration on synthetic/modelled data; not a real iCESM/PAGES2k experiment and not a production paleoclimate validation.

## Executive result

Phase 7.3–7.5 now has an executable, deterministic, standard-library-only benchmark. It generates a known synthetic annual climate-anomaly field, samples it at synthetic proxy sites, adds Gaussian white noise at explicitly defined SNR levels, applies temporal and spatial coverage designs, calibrates site-level transfer functions on the first 60% of the chronology, reconstructs the synthetic field, and verifies it against the exact generating field over the final 40%.

The full experiment matrix contains **54 scenarios**:

- SNR: \`∞\`, \`10\`, \`2\`, \`1\`, \`0.5\`, \`0.25\`;
- temporal availability stress tests: 100%, 65%, 35%;
- spatial networks: 3 distributed sites, 5 distributed sites, and 5 clustered sites.

All generated values are labelled \`SYNTHETIC/MODELLED\`. The experiment design is named \`tpwn_reference\` because it is a deliberately simple local-field-plus-white-noise benchmark. It is **not** a VS-Lite proxy-system model and is not represented as a reproduction of pseudoPAGES2k.

## 7.3 — Noise, SNR, temporal sampling and spatial coverage

### Implemented

- White-noise standard deviation is defined by \`SNR = sd(signal) / sd(noise)\`. Infinite SNR means zero added noise.
- Both target and realized noise standard deviations, target SNR and realized SNR are recorded per synthetic site.
- Deterministic pseudo-random seeds make every scenario reproducible.
- Missing-year masks are explicit and seeded; target sampling fractions are 1.00, 0.65 and 0.35.
- Spatial layouts test a distributed 3-site network, a distributed 5-site network, and a clustered 5-site network on the same 1-D synthetic grid.
- Source series, generated pseudoproxies, truth fields and reconstructed fields remain separate objects; generated series carry explicit provenance labels.

### Important distinction

The 65% and 35% availability cases are **random missingness stress tests**, not the published pseudoPAGES2k \`rta\` chronology mask. No actual PAGES2k chronology mask was imported or copied. The 100% case is a full-availability control analogous in spirit to \`fta\`, but its synthetic time axis is not the published 850–2005 CE model record.

The model does not yet generate tree-ring width using VS-Lite. Phase 7.2 established that a defensible Kyrgyz TRW forward model requires monthly temperature and precipitation, site seasonality, calibrated temperature/moisture thresholds and validated monthly input metadata. Those inputs and the licensed/integrity-checked pseudoPAGES2k archive are not present. Accordingly, the present \`tpwn_reference\` is a controlled benchmark only; a full TRW PSM/\`ppwn\` branch remains blocked until those prerequisites are met.

## 7.4 — Reconstruction versus known synthetic truth

### Implemented

1. A deterministic annual anomaly field is generated for nine abstract grid cells.
2. Synthetic site series sample selected cells and receive the specified white-noise perturbation.
3. Each site's ordinary-least-squares proxy-to-local-field transfer is fitted only on the first 60% of years.
4. Site estimates are blended across the abstract grid with a Gaussian distance-weighted anomaly smoother.
5. The final 40% of years are withheld from coefficient fitting and used only for verification.
6. The original truth field and reconstructed field are retained in the JSON experiment output so every score can be recomputed.

This field is intentionally one-dimensional and has arbitrary synthetic units. It is not a geographical reconstruction of Kyrgyzstan, Central Asia, or any iCESM grid. No elevation correction, grid mapping, climate calendar, or physical units are implied.

## 7.5 — Error, skill, bias and uncertainty diagnostics

For the withheld period, the experiment reports:

- MAE, RMSE and prediction-minus-truth bias;
- correlation and R²;
- reduction of error (RE) against the training-period climatology;
- coefficient of efficiency (CE) against the verification-period mean;
- RMSE skill against training climatology;
- one-step persistence RMSE and skill against persistence;
- 90% site-bootstrap interval width and empirical truth coverage.

The persistence benchmark is explicitly one-step: the previous year's known synthetic truth is used as the forecast for the next year. It is a benchmark, not a reconstruction input.

### Observed synthetic experiment behaviour

In the default deterministic 54-scenario run (seed 7, 40 site-bootstrap replicates):

- RMSE ranged from **0.0647 to 0.6466 synthetic units** across scenarios.
- Skill against training climatology ranged from **−0.0573 to 0.8942**.
- Skill against one-step persistence ranged from **−1.4513 to 0.7547**.
- The 90% site-bootstrap interval's empirical truth coverage ranged only from **5.8% to 57.2%**, well below its nominal 90%.

For the five-site distributed network at full temporal coverage, RMSE was 0.0647 at infinite SNR, 0.3858 at SNR 1, and 0.5885 at SNR 0.25. Skill against climatology declined from 0.8942 to 0.3692 to 0.0377, respectively. At SNR 0.25 the model barely improved on climatology, while it performed worse than one-step persistence in every SNR 0.25 scenario.

The distributed five-site network performed better than the clustered five-site network in the noise-free full-coverage case (RMSE 0.0647 versus 0.1049). This is a result for the specified synthetic field and interpolation method only; it is not evidence that these exact network layouts are optimal for Kyrgyzstan.

### Uncertainty warning

The bootstrap resamples sites, not years, proxy-formation processes, climate-model members, chronology ensembles or calibration residual structures. Its intervals are therefore only a network-sampling diagnostic. Their observed under-coverage is an explicit failure, not a success. The code reports this so the interval cannot be mistaken for calibrated total reconstruction uncertainty. A future uncertainty model must include at least proxy noise, calibration residuals, chronology/age uncertainty where relevant, spatial representativeness and climate-model/forcing uncertainty, then demonstrate empirical coverage on withheld truth.

No universal \`R²\` or skill threshold is declared. A positive code test or a positive synthetic score does not validate any real proxy transfer function.

## 7.6 — Comparison with independent published reconstructions

### Reference register

| Published record | Variable / season | Period | Geography | Current status |
|---|---|---:|---|---|
| Chen et al. (2019), Tien Shan 391-year reconstruction; NOAA study 27670, DOI 10.25921/rveq-yk57; paper DOI 10.1029/2019JD030301 | Summer temperature, July–August, based on MXD | 1615–2005 CE | Tien Shan | Strong candidate for a future like-for-like comparison; raw series is publicly archived by NOAA, but no real UzPaC reconstruction with matching physical target/season/grid has been produced in this phase |
| Solomina, Maximova & Cook (2014), DOI 10.24057/2071-9388-2014-7-1-66-79 | May–August temperature from MXD; separate drought index from lower-treeline TRW | 1626–1995 CE (temperature); 1680–2000 CE (drought) | Kyrgyz Tien Shan | Candidate regional reference; separate archive types and seasons must not be conflated |
| Zhang et al. (2015), DOI 10.1016/j.quaint.2014.10.054 | July–June precipitation from TRW | 1756–2009 CE | Western Tien Shan | Candidate only for a precipitation-specific model with the same July–June target definition |
| Davi et al. (2015), DOI 10.1016/j.quascirev.2015.05.020; NOAA study 20650, DOI 10.25921/06zp-ye28 | June–July summer temperature | 931–2005 CE | Northern Mongolia / broader Central Asian context | Contextual comparison only; the sampling site is in Mongolia, not the Kyrgyz Tien Shan |

### Comparison decision

No numerical comparison is reported in this phase. The executable PPE output is an abstract synthetic annual field with arbitrary units and no physical season or geospatial footprint. Comparing it numerically with July–August Tien Shan temperature, May–August Kyrgyz temperature, or July–June precipitation would violate the project's own matching rules. The comparator function therefore fails closed unless variable, unit, season, start/end year and geography all match exactly.

The 13 PAGES2k v2.0.0 Kyrgyz \`trsgi\` records are not treated as an independent published reconstruction: they are already part of UzPaC's source/reference work, and they are site proxy indices rather than an independent climate-field reconstruction. pseudoPAGES2k v1.4 is a methodological/source reference, not an independent regional reconstruction against which this synthetic test field can be scored.

### Required next inputs for a real comparison

- A scientifically eligible UzPaC reconstruction with declared target variable, units, season, time axis, spatial support and provenance;
- the NOAA-hosted Tien Shan 2019 annual reconstruction series and its metadata/checksum;
- source and sample-overlap checks against the current KYRG raw-RWL/PAGES2k records, especially before claiming independence;
- matching temporal overlap and anomaly/reference-period conventions;
- a predeclared comparison protocol, including shared-period correlation, bias, RMSE, RE/CE where their baselines are meaningful, and uncertainty overlap.

Until these conditions are met, status is \`NOT_NUMERICALLY_ASSESSED\` rather than a fabricated agreement score.

## Reproducibility

Run the full matrix:

\`\`\`bash
python scripts/phase7_pseudoproxy_experiments.py \\
  --suite --bootstrap-replicates 40 \\
  --output-dir results/phase7-pseudoproxy
\`\`\`

Outputs:

- \`phase7_ppe_suite.json\`
- \`phase7_ppe_suite.csv\`

Run one scenario and retain the complete truth/reconstruction fields:

\`\`\`bash
python scripts/phase7_pseudoproxy_experiments.py \\
  --snr 1 --sampling-fraction 0.65 --seed 7 \\
  --bootstrap-replicates 100 \\
  --output-dir results/phase7-pseudoproxy-single
\`\`\`

The single-run output includes \`phase7_ppe_experiment.json\` and \`phase7_ppe_cell_metrics.csv\`.

## References

1. Zhu, F. et al. (2023). A pseudoproxy emulation of the PAGES 2k database using a hierarchy of proxy system models. *Scientific Data*, 10, 624. https://doi.org/10.1038/s41597-023-02489-1.
2. The VS-Lite method description and published proxy-system modelling choices are summarized in Zhu et al. (2023), cited above; exact Kyrgyz monthly input fields and thresholds remain uncalibrated in this repository.
3. Chen, F. et al. (2019). A 391-Year Summer Temperature Reconstruction of the Tien Shan. *Journal of Geophysical Research: Atmospheres*, 124, 11850–11862. https://doi.org/10.1029/2019JD030301. NOAA dataset DOI: https://doi.org/10.25921/rveq-yk57.
4. Solomina, O., Maximova, O. & Cook, E. (2014). Picea schrenkiana ring width and density at the upper and lower tree limits in the Tien Shan Mts (Kyrgyz Republic) as a source of paleoclimatic information. *Geography, Environment, Sustainability*, 7(1), 66–79. https://doi.org/10.24057/2071-9388-2014-7-1-66-79.
5. Zhang, T. et al. (2015). Reconstructed precipitation on a centennial timescale from tree rings in the western Tien Shan Mountains, Central Asia. *Quaternary International*, 358, 58–67. https://doi.org/10.1016/j.quaint.2014.10.054.
6. Davi, N. K. et al. (2015). A long-term context (931–2005 C.E.) for rapid warming over Central Asia. *Quaternary Science Reviews*, 121, 89–97. https://doi.org/10.1016/j.quascirev.2015.05.020. NOAA dataset DOI: https://doi.org/10.25921/06zp-ye28.
7. Persistence matters: Estimation of the statistical significance of paleoclimatic reconstruction statistics from autocorrelated time series. *Dendrochronologia* (2012). https://doi.org/10.1016/j.dendro.2011.08.003.
8. Challenges and perspectives for large-scale temperature reconstructions of the past two millennia. *Reviews of Geophysics* (2016). https://doi.org/10.1002/2016RG000521.

---

**Phase 7.3–7.6 implementation status:** code and synthetic tests implemented; the full matrix is reproducible. **Real iCESM/pseudoPAGES2k ingestion, a Kyrgyz VS-Lite run, calibrated total uncertainty, and numerical external reconstruction comparison remain blocked/not completed.**

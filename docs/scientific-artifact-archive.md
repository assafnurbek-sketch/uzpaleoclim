# Scientific results backup
Extend the existing daily main research archive to include the 13 named outputs
from scientific-validation, including chronology, calibration, backtests, ML,
pseudoproxy tests and scientific report. Existing ERA5, station and DEM rules
remain. Only unexpired artifacts generated from main of the same repository are
eligible, including in the branch push test. No fork/PR artifacts, logs or
credentials are copied. The existing GitHub artifact digest and downloaded
Drive byte verification are required. The marker is written only after verification.
Already verified immutable objects are skipped. No original data is deleted.
There is no claim to recover previously expired artifacts. The initial sweep
may run for up to 180 minutes; daily execution resumes after merge.

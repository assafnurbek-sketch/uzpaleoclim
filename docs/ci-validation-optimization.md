# Scientific CI parallelization
Baseline: successful PR 148 full validation took approximately 19 minutes;
655 regression tests took 383 seconds. Measure the new workflow on comparable
hardware and inputs before claiming a speed improvement.

The fast validation, complete unit suite, standalone external-source audit and
scientific computations are independent jobs. All original validation steps
remain mandatory and the phase 3/4/6/7/14–16/17–19/26 dependencies stay together.
The original python-validation check name is retained as a fail-closed aggregate.
A failed or cancelled required job cannot count as success. Any branch-protection
rules should continue to require this aggregate.

Python package download cache keys now include pyproject.toml. Failed jobs can be
rerun separately. Node is provisioned as before; no npm dependency cache is added
without a lockfile. No unchecked scientific data/output cache, path-based skipping,
or weakening of the suite. Parallel runners may increase aggregate runner minutes
while reducing elapsed time; actual timing must be checked in Actions.

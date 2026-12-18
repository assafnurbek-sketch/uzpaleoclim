"""Three exploratory monotonic age-depth methods, never a certified chronology.

The same accepted Gaussian horizon draws are used for each method. Input errors
must be explicitly labeled 1sigma or 2sigma. No extrapolation across a hiatus.
PCHIP and penalized positive rates are sensitivity models, not StalAge/COPRA.
"""
from __future__ import annotations

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.optimize import lsq_linear

METHODS = ("linear", "pchip", "penalized_positive_rates")


def _rate_fit(depth, ages, sigma, penalty):
    # Fit intercept and positive piecewise rates; normalize by observed span.
    dz = np.diff(depth)
    span = ages[-1] - ages[0]
    z = (depth-depth[0])/(depth[-1]-depth[0])
    dz = np.diff(z)
    design = np.column_stack((np.ones(len(z)), np.maximum(0, np.minimum(z[:,None]-z[:-1], dz))))
    weight = 1/np.maximum(sigma/span, 1e-6)
    diff = np.diff(np.eye(len(dz)), axis=0)
    regularization = np.column_stack((np.zeros(len(diff)), diff))
    result = lsq_linear(np.vstack((design*weight[:,None], np.sqrt(penalty)*regularization)),
                        np.r_[(ages-ages[0])/span*weight, np.zeros(len(diff))],
                        bounds=(np.r_[-np.inf, np.full(len(dz), 1e-10)], np.inf))
    if not result.success:
        raise RuntimeError("Penalized growth-rate fit failed")
    return ages[0] + span*(design @ result.x)


def ensemble(horizons, depths, *, uncertainty_sigma, hiatuses=(), draws=500, seed=18, penalty=1.0):
    """Return separate 2.5/50/97.5% quantiles; None outside eligible segments.

    Horizons are (depth_mm, age_BP1950, reported_error_years). Segments with
    fewer than three anchors are not compared. No method is selected as best.
    """
    if uncertainty_sigma not in (1, 2):
        raise ValueError("Explicit 1sigma or 2sigma required")
    if draws < 100 or not np.isfinite(penalty) or penalty <= 0:
        raise ValueError("Invalid draws or sensitivity penalty")
    a = np.asarray(horizons, dtype=float)
    d = np.asarray(depths, dtype=float)
    h = np.asarray(hiatuses, dtype=float)
    if a.ndim != 2 or a.shape[1] != 3 or d.ndim != 1 or h.ndim != 1:
        raise ValueError("Invalid input shape")
    if not all(np.isfinite(v).all() for v in (a,d,h)) or (a[:,2] <= 0).any():
        raise ValueError("Missing or nonpositive uncertainty")
    a = a[np.argsort(a[:,0])]
    if (np.diff(a[:,0]) <= 0).any() or len(set(h)) != len(h):
        raise ValueError("Ambiguous depth coordinates")
    if any(v in a[:,0] for v in h):
        raise ValueError("Hiatus at dated horizon; resolve segment membership")
    rng = np.random.default_rng(seed)
    out = {m: [None]*len(d) for m in METHODS}
    segments = []
    for lo, hi in zip(np.r_[-np.inf,np.sort(h)], np.r_[np.sort(h),np.inf]):
        x = a[(a[:,0]>lo)&(a[:,0]<hi)]
        if len(x) < 3 or (np.diff(x[:,1]) <= 0).any():
            segments.append({"anchors":len(x),"status":"BLOCKED_INSUFFICIENT_OR_INVERTED"})
            continue
        z, age, reported = x.T
        sigma = reported/uncertainty_sigma
        idx = np.flatnonzero((d>=z[0])&(d<=z[-1])&(d>lo)&(d<hi))
        if not len(idx):
            continue
        values = {m:[] for m in METHODS}
        accepted=attempts=0
        while accepted < draws and attempts < draws*100:
            attempts += 1
            sampled = rng.normal(age,sigma)
            if (np.diff(sampled)<=0).any():
                continue
            fitted = _rate_fit(z,sampled,sigma,penalty)
            values["linear"].append(np.interp(d[idx],z,sampled))
            values["pchip"].append(PchipInterpolator(z,sampled,extrapolate=False)(d[idx]))
            values["penalized_positive_rates"].append(np.interp(d[idx],z,fitted))
            accepted+=1
        if accepted != draws:
            segments.append({"anchors":len(x),"status":"BLOCKED_LOW_ACCEPTANCE","accepted":accepted,"attempts":attempts})
            continue
        for m in METHODS:
            q = np.quantile(values[m],[.025,.5,.975],axis=0).T
            for i,v in zip(idx,q):
                out[m][int(i)] = v.tolist()
        segments.append({"anchors":len(x),"status":"EXPLORATORY_NOT_VALIDATED","accepted":accepted,"attempts":attempts})
    return {"status":"EXPLORATORY_NOT_VALIDATED","age_unit":"yr BP1950",
            "uncertainty_sigma":uncertainty_sigma,"penalty":penalty,"estimates":out,"segments":segments}

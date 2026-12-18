"""Independent research estimates in yr BP1950; never rewrite published ages."""
import csv
from pathlib import Path
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.optimize import lsq_linear


def anchors(text):
    """Parse only known NOAA U-Th columns. Preserve explicit hiatus boundaries."""
    header = None
    samples, breaks = [], []
    for line in text.splitlines():
        if line.startswith('# samp_id\t'):
            header = line[2:].split('\t')
            continue
        if not header or not line.startswith('# ') or '\t' not in line:
            continue
        values = line[2:].split('\t')
        if len(values) != len(header):
            continue
        row = dict(zip(header, values))
        if row.get('date_type', '').lower() == 'hiatus':
            breaks.append(float(row['depth_top_mm']))
            continue
        if row.get('date_used', 'yes').lower() != 'yes':
            continue
        if 'age_corr_BP1950' in row:
            # TON uncertainty convention is a sensitivity assumption, not metadata.
            age, err = float(row['age_corr_BP1950']), float(row['age_corr_uncert_yr'])
        elif 'age_corr_kaBP1950' in row:
            age, err = 1000*float(row['age_corr_kaBP1950']), 1000*float(row['age_corr_2s_ka'])
        else:
            raise ValueError('unsupported chronology')
        samples.append((float(row['depth_top_mm']), age, err))
    return sorted(samples), sorted(breaks)


def models(x, y, sigma, q):
    """Linear, monotone Hermite, and positive-rate regularized fit."""
    if np.any(np.diff(x) <= 0) or np.any(np.diff(y) <= 0):
        raise ValueError('duplicate depth or inversion')
    if np.min(q) < x[0] or np.max(q) > x[-1]:
        raise ValueError('extrapolation')
    # Nonnegative age increments, inverse-sigma residuals, penalty on rate changes.
    n = len(x)
    design = np.tril(np.ones((n, n)))
    rates = np.eye(n)[1:]/np.diff(x)[:, None]
    penalty = np.diff(rates, axis=0)*np.median(np.diff(x))/np.median(sigma)
    fit = lsq_linear(np.vstack((design/sigma[:, None], penalty)),
                     np.r_[y/sigma, np.zeros(n-2)], bounds=(np.r_[-np.inf, np.zeros(n-1)], np.inf))
    if not fit.success:
        raise ValueError('fit failed')
    return np.array([np.interp(q, x, y), PchipInterpolator(x, y, extrapolate=False)(q),
                     np.interp(q, x, design @ fit.x)])


def compare(samples, breaks, depths, *, divisor, draws=500, seed=20261218):
    """Use one core and one uncertainty convention per call. Pointwise conditional intervals."""
    rng = np.random.default_rng(seed)
    q = np.unique(np.asarray(depths, float))
    if divisor not in (1, 2) or draws < 100 or not np.isfinite(q).all():
        raise ValueError('invalid input')
    a = np.array(sorted(samples), float)
    if a.ndim != 2 or a.shape[1] != 3 or not np.isfinite(a).all() or np.any(a[:, 2] <= 0):
        raise ValueError('missing or invalid anchors')
    edges = [-np.inf, *sorted(set(breaks)), np.inf]
    result = []
    for lo, hi in zip(edges, edges[1:]):
        sub = a[(a[:, 0] > lo) & (a[:, 0] < hi)]
        record = dict(anchors=len(sub), status='insufficient', estimates=[])
        result.append(record)
        if len(sub) < 3:
            continue
        x, y, err = sub.T
        s = err/divisor
        if np.any(np.diff(x) <= 0) or np.any(np.diff(y) <= 0):
            record['status'] = 'review_inversion_or_duplicate'
            continue
        target = q[(q >= x[0]) & (q <= x[-1])]
        if not len(target):
            record['status'] = 'outside_support'
            continue
        residuals = []
        for i in range(1, len(x)-1):
            keep = np.arange(len(x)) != i
            residuals.append(models(x[keep], y[keep], s[keep], x[i:i+1])[:, 0]-y[i])
        errors = np.array(residuals)
        record.update(held_out=len(errors), mae=np.abs(errors).mean(axis=0).tolist(),
                      rmse=np.sqrt((errors**2).mean(axis=0)).tolist())
        ensemble = [models(x, v, s, target) for v in rng.normal(y, s, (draws, len(y)))
                    if np.all(np.diff(v) > 0)]
        record.update(accepted=len(ensemble), attempted=draws)
        if len(ensemble) < max(100, draws//5):
            record['status'] = 'low_acceptance'
            continue
        bands = np.quantile(ensemble, [.025, .5, .975], axis=0)
        record.update(status='exploratory', depth_mm=target.tolist(),
                      estimates=bands.transpose(1, 2, 0).tolist())
    return result


def read_depths(text):
    lines = [line for line in text.splitlines() if line.strip() and not line.startswith('#')]
    return [float(r['depth_mm']) for r in csv.DictReader(lines, delimiter='\t')
            if r.get('depth_mm') not in ('', 'NA', 'na', None)]


def audit():
    import json
    import hashlib
    output = dict(methods=['linear', 'PCHIP', 'penalized_nonnegative_rates'],
                  units='yr BP1950', quantiles=[.025, .5, .975], cores={})
    for stem in ('tonnelnaya2016ton1iso', 'tonnelnaya2016ton2iso',
                 'kesang2016ks06a-hiso', 'kesang2016ks08-2-hiso'):
        path = Path('data')/(stem+'-noaa.txt')
        text = path.read_text(encoding='utf-8-sig')
        dates, breaks = anchors(text)
        depths = read_depths(text)
        info = dict(sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                    breaks=breaks, dates=dates, unique_depths=len(set(depths)), scenarios={})
        for divisor in ([1, 2] if stem.startswith('ton') else [2]):
            parts = compare(dates, breaks, depths, divisor=divisor)
            info['scenarios'][str(divisor)] = parts
            print(stem, divisor, len(dates), len(set(depths)),
                  [(p['status'], len(p.get('depth_mm', [])), p.get('held_out')) for p in parts])
        output['cores'][stem] = info
    Path('age_review.json').write_text(json.dumps(output, allow_nan=False))


if __name__ == '__main__':
    audit()

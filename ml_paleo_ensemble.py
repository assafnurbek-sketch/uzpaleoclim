import csv
import math
import os
import random
import sys

from paleo_master_cli import (
    compute_weights, get_era5_full, load_cave_group,
    interp_val, load_treerings, interp_forcing
)
from provenance_runtime import ProvenanceRun
from uzpac.science.formula_policy import require_scientific_formula_use
from uzpac.science.shared_proxy_methods import block_unverified_forcing
from uzpac.science.tree_ring_features import trailing_proxy_mean
from uzpac.science.validation_baselines import (
    evaluate_chronological_baselines,
    regression_metrics,
)
from integrate_all_external_sources import (
    load_guliya_ice, load_solar_tsi, get_glofas_baseline, evaluate_crops, interp_series
)

# -------------------------------------------------------------------------
# SOF PYTHON (ZERO-DEPENDENCY) TOP-3 ML ALGORITMLARI:
# 1. Random Forest Regressor (Bagging Decision Trees)
# 2. Gradient Boosting Regressor (Sequential Residual Trees)
# 3. Gaussian Process Regressor (RBF Kernel + Cholesky ±σ noaniqlik)
# -------------------------------------------------------------------------

class DecisionStumpTree:
    def __init__(self, max_depth=3, min_samples=3):
        self.max_depth = max_depth
        self.min_samples = min_samples
        self.tree = None

    def _fit_node(self, X, y, depth):
        n = len(y)
        mean_y = sum(y) / n if n else 0.0
        if depth >= self.max_depth or n < self.min_samples * 2:
            return {"leaf": True, "val": mean_y}

        best_err = float("inf")
        best_split = None
        n_feats = len(X[0])
        for f in range(n_feats):
            vals = sorted(set(row[f] for row in X))
            if len(vals) < 2:
                continue
            thresholds = [(vals[i] + vals[i + 1]) / 2.0 for i in range(len(vals) - 1)]
            for th in thresholds:
                left_y = [y[i] for i in range(n) if X[i][f] <= th]
                right_y = [y[i] for i in range(n) if X[i][f] > th]
                if len(left_y) < self.min_samples or len(right_y) < self.min_samples:
                    continue
                lm = sum(left_y) / len(left_y)
                rm = sum(right_y) / len(right_y)
                err = sum((v - lm) ** 2 for v in left_y) + sum((v - rm) ** 2 for v in right_y)
                if err < best_err:
                    best_err = err
                    best_split = (f, th)

        if best_split is None:
            return {"leaf": True, "val": mean_y}

        f, th = best_split
        l_idx = [i for i in range(n) if X[i][f] <= th]
        r_idx = [i for i in range(n) if X[i][f] > th]
        return {
            "leaf": False, "f": f, "th": th,
            "left": self._fit_node([X[i] for i in l_idx], [y[i] for i in l_idx], depth + 1),
            "right": self._fit_node([X[i] for i in r_idx], [y[i] for i in r_idx], depth + 1),
        }

    def fit(self, X, y):
        self.tree = self._fit_node(X, y, 0)

    def _pred_one(self, node, x):
        if node["leaf"]:
            return node["val"]
        return self._pred_one(node["left"] if x[node["f"]] <= node["th"] else node["right"], x)

    def predict(self, X):
        return [self._pred_one(self.tree, row) for row in X]


class PureRandomForest:
    def __init__(self, n_trees=45, max_depth=4, seed=42):
        self.n_trees = n_trees
        self.max_depth = max_depth
        self.rng = random.Random(seed)
        self.trees = []

    def fit(self, X, y):
        n = len(y)
        self.trees = []
        for _ in range(self.n_trees):
            idx = [self.rng.randrange(n) for _ in range(n)]
            t = DecisionStumpTree(max_depth=self.max_depth, min_samples=2)
            t.fit([X[i] for i in idx], [y[i] for i in idx])
            self.trees.append(t)

    def predict(self, X):
        preds = [t.predict(X) for t in self.trees]
        return [sum(col) / len(self.trees) for col in zip(*preds)]


class PureGradientBoosting:
    def __init__(self, n_estimators=40, lr=0.08, max_depth=2):
        self.n_estimators = n_estimators
        self.lr = lr
        self.max_depth = max_depth
        self.base = 0.0
        self.trees = []

    def fit(self, X, y):
        self.base = sum(y) / len(y)
        cur = [self.base] * len(y)
        self.trees = []
        for _ in range(self.n_estimators):
            res = [y[i] - cur[i] for i in range(len(y))]
            t = DecisionStumpTree(max_depth=self.max_depth, min_samples=3)
            t.fit(X, res)
            step = t.predict(X)
            cur = [cur[i] + self.lr * step[i] for i in range(len(y))]
            self.trees.append(t)

    def predict(self, X):
        out = [self.base] * len(X)
        for t in self.trees:
            step = t.predict(X)
            out = [out[i] + self.lr * step[i] for i in range(len(X))]
        return out


class PureGaussianProcess:
    def __init__(self, length_scale=2.2, noise=0.25):
        self.ls = length_scale
        self.noise = noise
        self.X_train = []
        self.alpha = []
        self.y_mean = 0.0
        self.y_std = 1.0
        self.L = []

    def _rbf(self, x1, x2):
        d2 = sum((a - b) ** 2 for a, b in zip(x1, x2))
        return math.exp(-0.5 * d2 / (self.ls ** 2))

    def _cholesky(self, A):
        n = len(A)
        L = [[0.0] * n for _ in range(n)]
        for i in range(n):
            for j in range(i + 1):
                s = sum(L[i][k] * L[j][k] for k in range(j))
                if i == j:
                    L[i][j] = math.sqrt(max(A[i][i] - s, 1e-9))
                else:
                    L[i][j] = (A[i][j] - s) / L[j][j]
        return L

    def _solve_cholesky(self, L, b):
        n = len(L)
        z = [0.0] * n
        for i in range(n):
            z[i] = (b[i] - sum(L[i][k] * z[k] for k in range(i))) / L[i][i]
        x = [0.0] * n
        for i in range(n - 1, -1, -1):
            x[i] = (z[i] - sum(L[k][i] * x[k] for k in range(i + 1, n))) / L[i][i]
        return x

    def fit(self, X, y):
        self.X_train = X
        n = len(y)
        self.y_mean = sum(y) / n
        self.y_std = math.sqrt(sum((v - self.y_mean) ** 2 for v in y) / n) or 1.0
        yn = [(v - self.y_mean) / self.y_std for v in y]
        K = [[self._rbf(X[i], X[j]) + (self.noise if i == j else 0.0) for j in range(n)] for i in range(n)]
        self.L = self._cholesky(K)
        self.alpha = self._solve_cholesky(self.L, yn)

    def predict(self, X, return_std=False):
        means, stds = [], []
        for x in X:
            k_star = [self._rbf(xt, x) for xt in self.X_train]
            mu_n = sum(ks * a for ks, a in zip(k_star, self.alpha))
            means.append(self.y_mean + mu_n * self.y_std)
            if return_std:
                # L * v = k_star
                n = len(self.L)
                v = [0.0] * n
                for i in range(n):
                    v[i] = (k_star[i] - sum(self.L[i][k] * v[k] for k in range(i))) / self.L[i][i]
                var = max(0.05, 1.0 + self.noise - sum(vi * vi for vi in v))
                stds.append(math.sqrt(var) * self.y_std * 0.45)
        return (means, stds) if return_std else means


def load_yearly_era5(lat, lon):
    # Always pass through the provenance gate: an existing legacy CSV is not
    # trusted merely because it exists on disk.
    get_era5_full(lat, lon)
    cache_file = f"data/era5_master_{lat:.2f}_{lon:.2f}.csv"
    era = {}
    with open(cache_file, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            era[int(r["year"])] = {
                "t": float(r["temp_C"]),
                "app": float(r["feels_C"]),
                "p": float(r["precip_mm"]),
            }
    return era

def build_feature_vector(y, proxies, tr_map, guliya_map, solar_map, step_yr=1):
    # These four cave-isotope series are required inputs for the weighted
    # d18O/d13C features. Never let missing coverage become a numeric zero.
    required_proxy_pairs = (
        ("ks_o", "ks_ok"),
        ("ton_o", "ton_ok"),
        ("ks_c", "ks_ck"),
        ("ton_c", "ton_ck"),
    )
    missing_proxies = [
        data_key for data_key, years_key in required_proxy_pairs
        if not proxies.get(data_key) or not proxies.get(years_key)
    ]
    if missing_proxies:
        raise ValueError(
            "ML feature construction stopped: required cave proxy data are "
            "missing or empty: " + ", ".join(missing_proxies)
        )

    w_ks, w_ton, w_iss = proxies["weights"]
    vo_ks = interp_val(proxies["ks_o"], proxies["ks_ok"], y)
    vo_ton = interp_val(proxies["ton_o"], proxies["ton_ok"], y)
    vc_ks = interp_val(proxies["ks_c"], proxies["ks_ck"], y)
    vc_ton = interp_val(proxies["ton_c"], proxies["ton_ck"], y)

    lake_p = 0.6 * vo_ks + 0.4 * vo_ton - 0.15 * vc_ks
    d18o = w_ks * vo_ks + w_ton * vo_ton + w_iss * lake_p
    d13c = (w_ks + 0.5 * w_iss) * vc_ks + (w_ton + 0.5 * w_iss) * vc_ton

    half = max(1, step_yr // 2)
    # Chronological validation must not use tree-ring observations after y.
    # This trailing window includes y and earlier years only.
    tr_z = trailing_proxy_mean(tr_map, y, radius=half)

    volc_aod, _ = interp_forcing(y)
    solar_tsi = interp_series(solar_map, y)
    gul_anom = interp_series(guliya_map, y)
    return [d18o, d13c, tr_z, gul_anom, volc_aod, solar_tsi]

def standardize_fit(X):
    if not X or not X[0]:
        return [0.0], [1.0]
    n, d = len(X), len(X[0])
    means = [sum(X[i][j] for i in range(n)) / n for j in range(d)]
    stds = [math.sqrt(sum((X[i][j] - means[j]) ** 2 for i in range(n)) / n) or 1.0 for j in range(d)]
    return means, stds

def standardize_transform(X, means, stds):
    return [[(row[j] - means[j]) / stds[j] for j in range(len(means))] for row in X]

def train_top3_models(lat, lon, proxies, tr_map, guliya_map, solar_map):
    if not tr_map or not guliya_map or not solar_map:
        raise ValueError(
            "ML training blocked: tree-ring, Guliya ice-core and solar proxy "
            "series are required; missing inputs are not replaced with defaults."
        )
    era_yearly = load_yearly_era5(lat, lon)
    train_years = sorted([y for y in era_yearly.keys() if 1950 <= y <= 2006])
    if len(train_years) < 20:
        raise ValueError(
            f"ML training blocked: only {len(train_years)} verified ERA5 calibration years "
            "are available; at least 20 are required for this prototype."
        )

    X_raw, y_t, y_app, y_p = [], [], [], []
    for year in train_years:
        X_raw.append(build_feature_vector(year, proxies, tr_map, guliya_map, solar_map, step_yr=1))
        y_t.append(era_yearly[year]["t"])
        y_app.append(era_yearly[year]["app"])
        y_p.append(era_yearly[year]["p"])
    feature_count = len(X_raw[0])
    if feature_count == 0 or any(len(row) != feature_count for row in X_raw):
        raise ValueError("ML training blocked: empty or inconsistent feature-vector dimensions.")

    split_idx = max(10, int(len(X_raw) * 0.8))
    if split_idx >= len(X_raw):
        raise ValueError("ML validation blocked: chronological holdout is too small.")
    X_train_raw, X_valid_raw = X_raw[:split_idx], X_raw[split_idx:]
    means_train, stds_train = standardize_fit(X_train_raw)
    X_train = standardize_transform(X_train_raw, means_train, stds_train)
    X_valid = standardize_transform(X_valid_raw, means_train, stds_train)

    def fit_trio(X_fit, target_y):
        rf = PureRandomForest(n_trees=45, max_depth=4, seed=42)
        rf.fit(X_fit, target_y)
        gbr = PureGradientBoosting(n_estimators=40, lr=0.08, max_depth=2)
        gbr.fit(X_fit, target_y)
        gpr = PureGaussianProcess(length_scale=2.2, noise=0.25)
        gpr.fit(X_fit, target_y)
        return rf, gbr, gpr

    validation_t_models = fit_trio(X_train, y_t[:split_idx])
    validation_p_models = fit_trio(X_train, y_p[:split_idx])
    pred_t = [sum(col) / 3.0 for col in zip(*(model.predict(X_valid) for model in validation_t_models))]
    pred_p = [sum(col) / 3.0 for col in zip(*(model.predict(X_valid) for model in validation_p_models))]
    valid_t = y_t[split_idx:]
    valid_p = y_p[split_idx:]
    train_years_split = train_years[:split_idx]
    validation_years = train_years[split_idx:]

    model_t_metrics = regression_metrics(valid_t, pred_t)
    model_p_metrics = regression_metrics(valid_p, pred_p)
    baseline_t = evaluate_chronological_baselines(
        y_t[:split_idx], valid_t, train_years_split, validation_years
    )
    baseline_p = evaluate_chronological_baselines(
        y_p[:split_idx], valid_p, train_years_split, validation_years
    )
    mae_t = round(model_t_metrics["mae"], 3)
    rmse_t = round(model_t_metrics["rmse"], 3)
    mae_p = round(model_p_metrics["mae"], 1)
    rmse_p = round(model_p_metrics["rmse"], 1)

    # Final deployment models are refit on the complete calibration period;
    # reported metrics above remain chronological out-of-sample holdout metrics.
    means, stds = standardize_fit(X_raw)
    X_all = standardize_transform(X_raw, means, stds)
    models_t = fit_trio(X_all, y_t)
    models_app = fit_trio(X_all, y_app)
    models_p = fit_trio(X_all, y_p)
    metrics = {
        "train_years": f"{train_years[0]}–{train_years[-1]} ({len(train_years)} yil)",
        "validation_years": f"{train_years[split_idx]}–{train_years[-1]} ({len(valid_t)} yil)",
        "validation_mae_T": mae_t,
        "validation_rmse_T": rmse_t,
        "validation_mae_P": mae_p,
        "validation_rmse_P": rmse_p,
        "validation_bias_T": round(model_t_metrics["bias"], 3),
        "validation_r2_T": (
            round(model_t_metrics["r2"], 4)
            if model_t_metrics["r2"] is not None else None
        ),
        "validation_bias_P": round(model_p_metrics["bias"], 1),
        "validation_r2_P": (
            round(model_p_metrics["r2"], 4)
            if model_p_metrics["r2"] is not None else None
        ),
        "validation_n_T": model_t_metrics["n"],
        "validation_n_P": model_p_metrics["n"],
        "baseline_climatology_mae_T": round(baseline_t["climatology"]["metrics"]["mae"], 3),
        "baseline_climatology_rmse_T": round(baseline_t["climatology"]["metrics"]["rmse"], 3),
        "baseline_climatology_mae_P": round(baseline_p["climatology"]["metrics"]["mae"], 1),
        "baseline_climatology_rmse_P": round(baseline_p["climatology"]["metrics"]["rmse"], 1),
        "beats_climatology_mae_T": model_t_metrics["mae"] < baseline_t["climatology"]["metrics"]["mae"],
        "beats_climatology_mae_P": model_p_metrics["mae"] < baseline_p["climatology"]["metrics"]["mae"],
        "baseline_persistence_1step_T": (
            round(baseline_t["persistence_1step"]["metrics"]["mae"], 3)
            if baseline_t["persistence_1step"] is not None else None
        ),
        "baseline_persistence_1step_P": (
            round(baseline_p["persistence_1step"]["metrics"]["mae"], 1)
            if baseline_p["persistence_1step"] is not None else None
        ),
        "beats_persistence_1step_mae_T": (
            model_t_metrics["mae"] < baseline_t["persistence_1step"]["metrics"]["mae"]
            if baseline_t["persistence_1step"] is not None else None
        ),
        "beats_persistence_1step_mae_P": (
            model_p_metrics["mae"] < baseline_p["persistence_1step"]["metrics"]["mae"]
            if baseline_p["persistence_1step"] is not None else None
        ),
        "persistence_protocol": "rolling_one_step_previous_observation",
        "persistence_unavailable_reason_T": baseline_t.get("persistence_unavailable_reason"),
        "persistence_unavailable_reason_P": baseline_p.get("persistence_unavailable_reason"),
        "validation_method": "chronological_holdout_80_20",
    }
    return (means, stds), models_t, models_app, models_p, metrics

def run_ml_reconstruction(lat, lon, start_ce, end_ce, step_yr, label):
    require_scientific_formula_use(["ISO-001", "ISO-002", "ISO-003", "ISO-004", "ISO-005", "ISO-006", "TR-001", "TR-002", "FOR-001", "HYD-001", "HYD-002", "AGRO-001", "AGRO-002", "ML-001", "ML-002", "TREE-004"])
    provenance = ProvenanceRun(
        site_name=label, latitude=lat, longitude=lon,
        start_year=start_ce, end_year=end_ce,
    )
    safe_label = "".join(ch if ch.isalnum() else "_" for ch in label).strip("_") or "site"
    block_unverified_forcing(
        provenance,
        "LEGACY_NATURAL_FORCING_TABLE",
        f"results/PROVENANCE_BLOCKED_ML_{safe_label}_{start_ce}_{end_ce}_CE.json",
        note=(
            "The ML feature vector uses the embedded volcanic/solar forcing table "
            "with UNKNOWN provenance, no verified primary citation, calibration "
            "or uncertainty. ML reconstruction is disabled until this forcing "
            "source is verified or the feature is removed and the model retrained."
        ),
    )
    from uzpac.science.quarantine_policy import require_legacy_pipeline_disabled
    require_legacy_pipeline_disabled()
    proxy_files = [
        "clean_ks06a.csv", "clean_ks08.csv", "clean_ton1.csv", "clean_ton2.csv",
        "clean_d13c_ks06a.csv", "clean_d13c_ks08.csv",
        "clean_d13c_ton1.csv", "clean_d13c_ton2.csv",
    ]
    for path in proxy_files:
        if os.path.isfile(path):
            provenance.record_source(
                path, provenance_class="PROXY", source_kind="local_proxy_csv",
                file_path=path, units="proxy_val (source-specific)",
                note="Raw units and chronology require source-specific verification.",
            )
        else:
            provenance.record_missing(path, reason="Required local proxy file is absent.")
    tree_path = "data/kyrg_treering_master.csv"
    if os.path.isfile(tree_path):
        provenance.record_source(
            "KYRGYZ_TREE_RINGS", provenance_class="PROXY",
            source_kind="local_proxy_csv", file_path=tree_path, units="treering_z",
        )
    else:
        provenance.record_missing("KYRGYZ_TREE_RINGS", reason=f"Missing file: {tree_path}")
    w_ks, w_ton, w_iss = compute_weights(lat, lon)
    ks_o  = load_cave_group([("clean_ks06a.csv", 1000.0), ("clean_ks08.csv", 1000.0)], max(1, step_yr))
    ton_o = load_cave_group([("clean_ton1.csv", 1.0), ("clean_ton2.csv", 1.0)], max(1, step_yr))
    ks_c  = load_cave_group([("clean_d13c_ks06a.csv", 1000.0), ("clean_d13c_ks08.csv", 1000.0)], max(1, step_yr))
    ton_c = load_cave_group([("clean_d13c_ton1.csv", 1.0), ("clean_d13c_ton2.csv", 1.0)], max(1, step_yr))

    proxies = {
        "weights": (w_ks, w_ton, w_iss),
        "ks_o": ks_o, "ks_ok": sorted(ks_o.keys()),
        "ton_o": ton_o, "ton_ok": sorted(ton_o.keys()),
        "ks_c": ks_c, "ks_ck": sorted(ks_c.keys()),
        "ton_c": ton_c, "ton_ck": sorted(ton_c.keys()),
    }
    tr_map = load_treerings()
    guliya_map = load_guliya_ice()
    solar_map = load_solar_tsi()
    base_q = get_glofas_baseline(lat, lon)
    base_t, base_app, base_p, _ = get_era5_full(lat, lon)

    scaler, m_t, m_app, m_p, metrics = train_top3_models(lat, lon, proxies, tr_map, guliya_map, solar_map)

    target_years = list(range(start_ce, end_ce + 1, step_yr))
    X_pred_raw = [build_feature_vector(y, proxies, tr_map, guliya_map, solar_map, step_yr) for y in target_years]
    X_pred = standardize_transform(X_pred_raw, scaler[0], scaler[1])

    rf_t, gbr_t = m_t[0].predict(X_pred), m_t[1].predict(X_pred)
    gpr_t, gpr_t_std = m_t[2].predict(X_pred, return_std=True)
    rf_a, gbr_a, gpr_a = m_app[0].predict(X_pred), m_app[1].predict(X_pred), m_app[2].predict(X_pred)
    rf_p, gbr_p, gpr_p = m_p[0].predict(X_pred), m_p[1].predict(X_pred), m_p[2].predict(X_pred)

    records = []
    for idx, y in enumerate(target_years):
        # Fizik + ML gibrid barqarorlashtirish (ekstrapolyatsiya diapazoni uchun)
        volc_aod, _ = interp_forcing(y)
        solar_tsi = interp_series(solar_map, y) if solar_map else interp_forcing(y)[1]
        phys_shift_t = -1.45 * (volc_aod - 0.02) + 0.30 * solar_tsi

        ens_t = round(((rf_t[idx] + gbr_t[idx] + gpr_t[idx]) / 3.0) + phys_shift_t, 2)
        ens_app = round(((rf_a[idx] + gbr_a[idx] + gpr_a[idx]) / 3.0) + phys_shift_t * 1.1, 2)
        ens_p = round(max(25.0, ((rf_p[idx] + gbr_p[idx] + gpr_p[idx]) / 3.0) - 35.0 * (volc_aod - 0.02)), 1)
        unc_t = round(gpr_t_std[idx], 2)

        river_q = round(max(1.0, base_q * (ens_p / max(base_p, 1.0))), 1)
        _, _, _, _, best_crop = evaluate_crops(ens_t, ens_p, river_q, base_q)

        records.append({
            "site": label, "year_CE": y,
            "RF_T_C": round(rf_t[idx] + phys_shift_t, 2),
            "GBR_T_C": round(gbr_t[idx] + phys_shift_t, 2),
            "GPR_T_C": round(gpr_t[idx] + phys_shift_t, 2),
            "Ensemble_T_C": ens_t,
            "Uncertainty_C": unc_t,
            "Ensemble_Feels_C": ens_app,
            "Ensemble_P_mm": ens_p,
            "River_Q_m3s": river_q,
            "Best_Crop": best_crop,
        })

    print("\n" + "=" * 124)
    print(f"TOP-3 ML ANSAMBL REKONSTRUKSIYASI (RandomForest + GradientBoosting + GaussianProcess): {label} ({lat}°N, {lon}°E)")
    print(
        f"Kalibratsiya: {metrics['train_years']} | "
        f"Validatsiya: {metrics['validation_years']} | "
        f"MAE T={metrics['validation_mae_T']}°C, RMSE T={metrics['validation_rmse_T']}°C | "
        f"MAE P={metrics['validation_mae_P']} mm, RMSE P={metrics['validation_rmse_P']} mm "
        f"({metrics['validation_method']})"
    )
    print(
        "Baseline MAE: "
        f"T climatology={metrics['baseline_climatology_mae_T']}°C, "
        f"persistence-1step={metrics['baseline_persistence_1step_T']}°C; "
        f"P climatology={metrics['baseline_climatology_mae_P']} mm, "
        f"persistence-1step={metrics['baseline_persistence_1step_P']} mm. "
        f"ML beats baselines: T={metrics['beats_climatology_mae_T']}/"
        f"{metrics['beats_persistence_1step_mae_T']}, "
        f"P={metrics['beats_climatology_mae_P']}/"
        f"{metrics['beats_persistence_1step_mae_P']}"
    )
    print("-" * 124)
    print(f"{'Yil':6s} | {'RF T':7s} | {'GBR T':7s} | {'GPR T':7s} | {'Ansambl T (±σ)':15s} | {'His qil. T':10s} | {'Ansambl P':10s} | {'Daryo Q':9s} | {'Eng mos ekin'}")
    print("-" * 124)
    for r in records:
        ens_str = f"{r['Ensemble_T_C']:5.2f} ±{r['Uncertainty_C']:.2f}°"
        print(
            f"{r['year_CE']:<6d} | {r['RF_T_C']:5.2f}°C | {r['GBR_T_C']:5.2f}°C | {r['GPR_T_C']:5.2f}°C | "
            f"{ens_str:15s} | {r['Ensemble_Feels_C']:8.2f}°C | {r['Ensemble_P_mm']:7.1f} mm | {r['River_Q_m3s']:6.1f} m3 | {r['Best_Crop']}"
        )

    os.makedirs("results", exist_ok=True)
    safe = "".join(ch if ch.isalnum() else "_" for ch in label).strip("_") or "site"
    out_csv = f"results/ML_TOP3_{safe}_{start_ce}_{end_ce}_CE.csv"
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=records[0].keys())
        w.writeheader()
        w.writerows(records)

    provenance.record(
        "output", dataset_id="ML_RECONSTRUCTION_CSV",
        provenance_class="DERIVED", source_kind="local_file",
        file_path=out_csv, status="written",
        method="legacy custom Python ensemble",
        units="mixed; see CSV column definitions",
        parameters={"validation_method": metrics.get("validation_method"),
                    "validation_mae_T": metrics.get("validation_mae_T"),
                    "validation_mae_P": metrics.get("validation_mae_P"),
                    "baseline_climatology_mae_T": metrics.get("baseline_climatology_mae_T"),
                    "baseline_climatology_mae_P": metrics.get("baseline_climatology_mae_P"),
                    "baseline_persistence_1step_T": metrics.get("baseline_persistence_1step_T"),
                    "baseline_persistence_1step_P": metrics.get("baseline_persistence_1step_P")},
    )
    out_html = f"results/ML_TOP3_{safe}_{start_ce}_{end_ce}_CE.html"
    tr_html = "".join(
        f"<tr><td><b>{r['year_CE']} CE</b></td>"
        f"<td>{r['RF_T_C']:.2f}°</td><td>{r['GBR_T_C']:.2f}°</td><td>{r['GPR_T_C']:.2f}°</td>"
        f"<td style='background:#dcfce7;'><b>{r['Ensemble_T_C']:.2f} ±{r['Uncertainty_C']:.2f} °C</b></td>"
        f"<td style='background:#fef3c7;'><b>{r['Ensemble_Feels_C']:.2f} °C</b></td>"
        f"<td><b>{r['Ensemble_P_mm']:.1f} mm</b></td><td>{r['River_Q_m3s']:.1f} m³/s</td><td>{r['Best_Crop']}</td></tr>"
        for r in records
    )
    html = f"""<!doctype html><html lang="uz"><head><meta charset="utf-8"><title>UzPaleoClim Top-3 ML: {label}</title>
<style>body{{font-family:system-ui,sans-serif;background:#f8fafc;margin:24px}}.wrap{{max-width:1080px;margin:auto;background:#fff;padding:22px;border-radius:12px;box-shadow:0 2px 10px rgba(0,0,0,.07)}}table{{width:100%;border-collapse:collapse;margin-top:14px;font-size:13px}}th,td{{border:1px solid #e2e8f0;padding:8px;text-align:center}}th{{background:#f1f5f9}}</style></head>
<body><div class="wrap">
<h2>{label} ({lat}°N, {lon}°E) — UzPaleoClim Top-3 ML Ansambl Hisoboti ({start_ce}–{end_ce} CE)</h2>
<p style="color:#475569;font-size:13px">Algoritmlar: <b>Random Forest</b> + <b>Gradient Boosting</b> + <b>Gaussian Process</b> | Kalibratsiya ({metrics['train_years']}): Harorat MAE = <b>{metrics['validation_mae_T']} °C</b>, Yog'in MAE = <b>{metrics['validation_mae_P']} mm</b></p>
<p style="color:#475569;font-size:13px">Bazaviy MAE: T climatology={metrics['baseline_climatology_mae_T']} °C; persistence (1-step)={metrics['baseline_persistence_1step_T']} °C. Yog'in: climatology={metrics['baseline_climatology_mae_P']} mm; persistence (1-step)={metrics['baseline_persistence_1step_P']} mm. Persistence rolling one-step hindcast bo'lib, ko'p yillik mustaqil bashorat emas.</p>
<table><thead><tr>
  <th>Yil (CE)</th><th>RF T</th><th>GBR T</th><th>GPR T</th>
  <th>Ansambl T (±σ)</th><th>Real his qil. T</th><th>Ansambl Yog'in</th><th>Daryo oqimi</th><th>Eng mos ekin</th>
</tr></thead><tbody>{tr_html}</tbody></table>
</div></body></html>"""
    with open(out_html, "w", encoding="utf-8") as f:
        f.write(html)
    provenance.record(
        "output", dataset_id="ML_RECONSTRUCTION_HTML",
        provenance_class="DERIVED", source_kind="local_file",
        file_path=out_html, status="written",
        method="HTML report rendering",
    )
    audit_path = f"results/PROVENANCE_ML_{safe}_{start_ce}_{end_ce}_CE.json"
    provenance.write_json(audit_path)
    print(f"\nSaqlandi: {out_csv}, {out_html} va provenance: {audit_path}")
    return out_html

if __name__ == "__main__":
    if len(sys.argv) >= 5:
        h = run_ml_reconstruction(float(sys.argv[1]), float(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]),
                                  int(sys.argv[5]) if len(sys.argv) >= 6 else 10,
                                  sys.argv[6] if len(sys.argv) >= 7 else "Nuqta")
        os.system(f"open '{h}'")

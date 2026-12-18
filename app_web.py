import csv
import datetime
import html
import io
import json
import logging
import os
import threading
import urllib.error
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from uzpaleoclim import UZB_PRESETS
# Compatibility patch points for tests and external integrations; current UI routes do not call these legacy calculations.
from ml_paleo_ensemble import run_ml_reconstruction  # noqa: F401
from uzpac.api.security import resolve_result_download
from uzpac.api.calculation_readiness import assess_calculation_readiness
from uzpac.api.evidence_analysis import build_data_analysis, build_oasis_comparison, build_ml_readiness, build_speleothem_proxy_evidence, build_regional_proxy_analysis
from uzpac.api.scientific_status import build_scientific_status_report
from uzpac.api.csv_provenance import enrich_site_csv_with_coordinates, send_result_file
from uzpac.api.historical_climate_anomalies import (
    build_historical_climate_anomalies,
    historical_anomalies_csv,
    HistoricalClimateUnavailable,
)
from uzpac.api.weather_forecast import (
    build_weather_forecast,
    WeatherForecastUnavailable,
    WeatherForecastValidationError,
)
from uzpac.api.calibration_validation import build_calibration_validation_report
from uzpac.api.workspace_pdf_reports import (
    MAX_REPORT_BYTES,
    WorkspaceReportError,
    create_workspace_pdf,
    workspace_pdf_path,
)
from uzpac.science.exploratory_execution import run_exploratory_calculation, ExploratoryCalculationBlocked
from uzpac.api.errors import (
    APIError,
    InternalAnalysisError,
    RequestValidationError,
    ScientificInputUnavailable,
    UpstreamDataUnavailable,
    error_payload,
)
from uzpac.science.formula_policy import ScientificFormulaBlocked
from uzpac import __version__
from uzpac.site_registry import (
    load_site_registry,
)
from uzpac.site_registry_editing import (
    MAX_EDITOR_BODY_BYTES,
    RegistryEditError,
    authorize_admin,
    read_registry_for_editor,
    save_site_update,
)
from uzpac.scientific_sources import (
    calculate_fazilman_period,
    load_scientific_source_points,
    scientific_sources_csv,
    scientific_sources_geojson,
    scientific_sources_lipd,
    scientific_sources_netcdf,
)


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
LOGGER = logging.getLogger("uzpac.web")
ANALYSIS_LOCK = threading.Lock()


def classify_analysis_exception(exc):
    """Map known data/coverage/upstream failures to stable API responses."""
    if isinstance(exc, ScientificFormulaBlocked):
        return ScientificInputUnavailable("Scientific verification blocked: " + str(exc))
    if isinstance(exc, APIError):
        return exc
    if isinstance(exc, (urllib.error.URLError, TimeoutError, ConnectionError)):
        return UpstreamDataUnavailable(
            "A required external data service could not be reached. Check the source service and retry."
        )
    if isinstance(exc, (FileNotFoundError, KeyError)):
        return ScientificInputUnavailable(
            "A required local scientific dataset or field is missing or has an invalid structure."
        )

    message = str(exc).strip()
    lowered = message.casefold()
    if any(token in lowered for token in (
        "unknown archaeological site id",
        "invalid comparison period",
        "at least one archaeological site",
    )):
        return RequestValidationError(message[:300])

    if any(token in lowered for token in (
        "blocked",
        "outside proxy coverage",
        "outside the proxy coverage",
        "outside coverage",
        "coverage is insufficient",
        "coverage differs",
        "missing or empty",
        "required proxy",
        "calibration years",
        "no interpolation interval",
        "no usable",
        "source metadata",
        "provenance sidecar",
        "unverified cache",
    )):
        return ScientificInputUnavailable(
            "The requested analysis lacks verified proxy, chronology, calibration or climate-data coverage."
        )

    if any(token in lowered for token in (
        "timed out", "timeout", "http error", "urlopen error",
        "connection refused", "temporary failure", "remote end closed",
    )):
        return UpstreamDataUnavailable(
            "A required external data service failed while retrieving scientific inputs."
        )

    return InternalAnalysisError()


def load_presets_and_options():
    presets = {}
    opts = ['<option value="" selected disabled>-- Hudud yoki yodgorlikni tanlang --</option>']
    if os.path.exists(
        os.path.join(os.path.dirname(__file__), "data", "uzb_archaeological_sites.json")
    ):
        sites, _ = load_site_registry()
        for s in sites:
            k = s["site_id"]
            record = {
                "site_id": k,
                "legacy_master_site_id": s["legacy_master_site_id"],
                "name": s["name"],
                "lat": s["lat"],
                "lon": s["lon"],
                "region_id": s["region_id"],
                "candidate_region_ids": s["candidate_region_ids"],
                "classification_status": s["classification_status"],
                "classification_source": s["geography"]["source"],
                "geography": s["geography"],
                "occupation_chronology": s["occupation_chronology"],
                "country_code": s.get("country_code", "UZ"),
            }
            presets[k] = record
            display_name = str(s["name"]).strip().rstrip("(").strip()
            opts.append(
                f'<option value="{html.escape(k, quote=True)}">{html.escape(display_name)} '
                f'({s["lat"]}°N, {s["lon"]}°E)</option>'
            )
    else:
        for k, v in UZB_PRESETS.items():
            presets[k] = v
            opts.append(
                f'<option value="{html.escape(k, quote=True)}">{html.escape(v["name"])} '
                f'({v["lat"]}°N, {v["lon"]}°E)</option>'
            )
    opts.append('<option value="custom">-- Ixtiyoriy koordinata --</option>')
    return presets, "\n          ".join(opts)


def load_oasis_region_catalog():
    """Expose the national oasis/historical-region registry to the UI filter."""
    path = os.path.join(
        os.path.dirname(__file__), "data", "oasis_geography_registry.json"
    )
    with open(path, "r", encoding="utf-8") as region_file:
        registry = json.load(region_file)
    regions = []
    for item in registry.get("regions", []):
        if not isinstance(item, dict) or not item.get("id"):
            continue
        regions.append({
            "id": item["id"],
            "name": {
                "uz": item.get("name_uz") or item["id"],
                "en": item.get("name_en") or item["id"],
            },
            "site_registry_legacy_ids": item.get("site_registry_legacy_ids", []),
        })
    return {"regions": regions}


HTML_PAGE = """<!doctype html>
<html lang="uz">
<head>
<meta charset="utf-8">
<title>UzPaC — Paleoclimate &amp; Agroecology Research Workspace</title>
<link rel="stylesheet" href="/uzpac_workspace.css?v=2.0.0">
<style>
  body { font-family: system-ui, -apple-system, sans-serif; background: #f1f5f9; color: #0f172a; margin: 0; padding: 20px; }
  .container { max-width: 1240px; margin: auto; }
  .header { background: linear-gradient(135deg, #0f172a, #1e3a8a); color: #fff; padding: 20px 26px; border-radius: 14px; margin-bottom: 16px; }
  .header h1 { margin: 0 0 6px 0; font-size: 21px; }
  .header p { margin: 0; color: #cbd5e1; font-size: 13px; }
  .card { background: #fff; border-radius: 12px; padding: 18px 20px; box-shadow: 0 2px 10px rgba(15,23,42,.06); margin-bottom: 16px; }
  .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 220px), 1fr)); gap: 11px; align-items: end; }
  .grid > div { min-width: 0; }
  .calendar-period-field { min-width: 0; }
  .calendar-year-controls { display: flex; align-items: center; gap: 8px; min-width: 0; }
  .calendar-year-controls input { flex: 1 1 0; min-width: 8rem; width: auto; }
  .calendar-year-controls select { flex: 0 0 76px; width: 76px; }
  label { display: block; font-size: 12px; font-weight: 600; color: #475569; margin-bottom: 4px; }
  select, input, textarea { width: 100%; padding: 8px 10px; border: 1px solid #cbd5e1; border-radius: 8px; font-size: 13px; box-sizing: border-box; font-family: inherit; }
  button { background: #1d4ed8; color: #fff; border: none; padding: 10px 14px; border-radius: 8px; font-weight: 600; cursor: pointer; font-size: 13px; width: 100%; }
  button:hover { background: #1e40af; }
  .btn-sec { text-decoration: none; color: #fff; padding: 7px 12px; border-radius: 7px; font-size: 12px; font-weight: 600; display: inline-block; margin-left: 6px; }
  .kpi-row { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 12px; margin: 14px 0; }
  .kpi { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 12px 14px; }
  .kpi .k-lbl { font-size: 11.5px; color: #64748b; font-weight: 600; }
  .kpi .k-val { font-size: 18px; font-weight: 700; color: #0f172a; margin-top: 3px; }
  .charts { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin: 14px 0; }
  @media (max-width: 980px) { .charts { grid-template-columns: 1fr; } }
  .chart-box { border: 1px solid #e2e8f0; border-radius: 10px; padding: 11px; background: #fcfcfd; }
  .chart-title { font-size: 12.5px; font-weight: 700; margin-bottom: 6px; color: #1e293b; }
  .tabs { display: flex; gap: 8px; margin: 14px 0 10px 0; border-bottom: 2px solid #e2e8f0; padding-bottom: 8px; flex-wrap: wrap; }
  .tab-btn { width: auto; background: #e2e8f0; color: #334155; padding: 7px 14px; border-radius: 7px; font-size: 12.5px; }
  .tab-btn.active { background: #0f172a; color: #fff; }
  table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
  th, td { border: 1px solid #e2e8f0; padding: 7px 8px; text-align: center; }
  th { background: #f8fafc; color: #334155; }
  #welcomeView { max-width: 1120px; margin: 28px auto; }
  .hero { background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 55%, #0f766e 100%); color: #fff; padding: 44px 38px; border-radius: 18px; box-shadow: 0 12px 30px rgba(15,23,42,.15); }
  .hero-badge { display: inline-block; background: rgba(255,255,255,.15); border: 1px solid rgba(255,255,255,.25); padding: 5px 12px; border-radius: 20px; font-size: 12px; font-weight: 600; margin-bottom: 14px; }
  .hero h1 { margin: 0 0 14px 0; font-size: 30px; line-height: 1.25; }
  .hero p { margin: 0 0 26px 0; font-size: 15px; line-height: 1.6; color: #e2e8f0; max-width: 1280px; }
  .hero-btn { width: auto; background: #f59e0b; color: #0f172a; font-size: 15px; font-weight: 700; padding: 13px 26px; border-radius: 10px; box-shadow: 0 4px 14px rgba(245,158,11,.35); }
  .hero-btn:hover { background: #fbbf24; }
  .feat-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 16px; margin-top: 22px; }
  .feat-card { background: #fff; border: 1px solid #e2e8f0; border-radius: 14px; padding: 20px; box-shadow: 0 2px 8px rgba(15,23,42,.04); }
  .feat-card h4 { margin: 0 0 8px 0; font-size: 15px; color: #0f172a; }
  .feat-card p { margin: 0; font-size: 13px; color: #475569; line-height: 1.5; }
  .back-btn { width: auto; background: rgba(255,255,255,.16); border: 1px solid rgba(255,255,255,.3); color: #fff; padding: 7px 14px; border-radius: 8px; font-size: 12.5px; }
  .back-btn:hover { background: rgba(255,255,255,.26); }
  .src-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(310px, 1fr)); gap: 14px; }
  .src-item { background: #f8fafc; border: 1px solid #e2e8f0; border-left: 4px solid #1d4ed8; border-radius: 10px; padding: 14px 16px; }
  .src-tag { display: inline-block; font-size: 11px; font-weight: 700; color: #1e40af; background: #dbeafe; padding: 2px 8px; border-radius: 6px; margin-bottom: 6px; }
  .src-item h5 { margin: 0 0 5px 0; font-size: 14px; color: #0f172a; }
  .src-item p { margin: 0; font-size: 12.5px; color: #475569; line-height: 1.5; }

  .ack-box { width: 100%; box-sizing: border-box; margin-top: 20px; background: #fff; border: 1px solid #e2e8f0; border-radius: 14px; padding: 20px 24px; box-shadow: 0 2px 8px rgba(15,23,42,.04); }
  .ack-head { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; margin-bottom: 16px; }
  .ack-head h4 { margin: 0; font-size: 16px; color: #0f172a; }
  .ack-head span { font-size: 12.5px; color: #64748b; }
  .ack-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 14px; width: 100%; box-sizing: border-box; align-items: stretch; }
  .ack-card { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 16px 12px; text-align: center; text-decoration: none; color: #0f172a; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 10px; min-height: 96px; transition: transform .12s, box-shadow .12s, border-color .12s; }
  .ack-card:hover { transform: translateY(-2px); box-shadow: 0 5px 14px rgba(15,23,42,.07); border-color: #93c5fd; }
  .ack-name { font-size: 12.5px; font-weight: 600; color: #334155; line-height: 1.35; }


/* === UZPALEO LEFT SIDEBAR LAYOUT === */
#uzpSidebarToggle {
  position: fixed;
  top: 14px;
  left: 14px;
  z-index: 1400;
  width: 44px;
  height: 44px;
  border-radius: 10px;
  background: #eceff3;
  border: 1px solid #e2e6ec;
  display: inline-flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 5px;
  cursor: pointer;
  padding: 0;
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
  transition: background 0.15s ease;
}
#uzpSidebarToggle:hover {
  background: #e2e6ec;
}
#uzpSidebarToggle span {
  display: block;
  width: 20px;
  height: 2.5px;
  background: #33373d;
  border-radius: 2px;
}
#uzpSidebarBackdrop {
  display: none;
  position: fixed;
  inset: 0;
  background: rgba(15, 23, 42, 0.28);
  z-index: 1350;
}
#uzpSidebarBackdrop.open {
  display: block;
}
#uzpSidebar {
  position: fixed;
  top: 0;
  left: 0;
  bottom: 0;
  width: 275px;
  background: #ffffff;
  color: #0f172a;
  border-right: 1px solid #e2e8f0;
  padding: 68px 16px 18px 16px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  z-index: 1380;
  box-sizing: border-box;
  box-shadow: 4px 0 24px rgba(15, 23, 42, 0.08);
  transform: translateX(-105%);
  transition: transform 0.22s ease;
  font-family: system-ui, -apple-system, sans-serif;
  overflow-y: auto;
}
#uzpSidebar.open {
  transform: translateX(0);
}
#uzpSidebar .sb-brand {
  font-size: 18px;
  font-weight: 700;
  color: #0f172a;
}
#uzpSidebar .sb-sub {
  font-size: 12px;
  color: #64748b;
  margin-top: 2px;
}
#uzpSidebar .sb-lang {
  display: flex;
  gap: 6px;
  margin-top: 14px;
  background: #f1f5f9;
  padding: 4px;
  border-radius: 9px;
}
#uzpSidebar .sb-lang button {
  flex: 1;
  border: none;
  border-radius: 7px;
  padding: 6px 8px;
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
  background: transparent;
  color: #475569;
}
#uzpSidebar .sb-lang button.active {
  background: #0f172a;
  color: #ffffff;
}
#uzpSidebar .sb-section-label {
  font-size: 11px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: #94a3b8;
  margin: 16px 0 6px 8px;
}
#uzpSidebar .sb-nav {
  display: flex;
  flex-direction: column;
  gap: 3px;
}
#uzpSidebar .sb-link {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 9px 11px;
  border-radius: 9px;
  color: #334155;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  border: none;
  background: transparent;
  text-align: left;
  width: 100%;
}
#uzpSidebar .sb-link:hover,
#uzpSidebar .sb-link.active {
  background: #f1f5f9;
  color: #0f172a;
  font-weight: 600;
}
#uzpInfoDrawerCard {
  position: fixed;
  top: 68px;
  left: 290px;
  width: min(440px, calc(100vw - 310px));
  max-height: calc(100vh - 96px);
  overflow-y: auto;
  background: #ffffff;
  color: #0f172a;
  border: 1px solid #cbd5e1;
  border-radius: 14px;
  padding: 18px 20px;
  box-shadow: 0 16px 40px rgba(15, 23, 42, 0.16);
  z-index: 1390;
  display: none;
  font-family: system-ui, -apple-system, sans-serif;
}
#uzpInfoDrawerCard.open {
  display: block;
}
@media (max-width: 1280px) {
  #uzpInfoDrawerCard {
    left: 14px;
    right: 14px;
    width: auto;
    top: 68px;
  }
}
#uzpInfoDrawerCard h4 {
  margin: 0 0 8px 0;
  font-size: 16px;
  color: #0f172a;
}
#uzpInfoDrawerCard ul {
  margin: 8px 0 0 0;
  padding-left: 18px;
  font-size: 13px;
  line-height: 1.55;
  color: #334155;
}
#uzpInfoDrawerCard .sb-close-btn {
  float: right;
  border: 1px solid #e2e8f0;
  background: #f8fafc;
  color: #334155;
  border-radius: 7px;
  padding: 3px 9px;
  font-size: 12px;
  cursor: pointer;
}
#uzpSidebar .sb-footer {
  border-top: 1px solid #e2e8f0;
  padding-top: 12px;
  margin-top: 14px;
  font-size: 11.5px;
  color: #64748b;
  line-height: 1.5;
}
/* === END UZPALEO LEFT SIDEBAR LAYOUT === */


/* UzPaC unified scientific workspace design — 2026 */
:root{
 --uzp-ink:#142b3a;--uzp-ink-soft:#385365;--uzp-muted:#647987;
 --uzp-teal:#087f83;--uzp-teal-dark:#06666b;--uzp-gold:#c18a32;
 --uzp-bg:#f3f6f7;--uzp-surface:#ffffff;--uzp-line:#dce5e8;
 --uzp-soft:#edf4f4;--uzp-shadow:0 8px 26px rgba(20,43,58,.07);
 --uzp-radius:16px;
}
html{scroll-behavior:smooth;scroll-padding-top:24px}
body{
 font-family:Inter,ui-sans-serif,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif!important;
 color:var(--uzp-ink)!important;background:var(--uzp-bg)!important;
 background-image:none!important;margin:0!important;padding:24px!important;
 font-size:15px;line-height:1.55;-webkit-font-smoothing:antialiased
}
#welcomeView,#analysisView,#sourcesView,#sourceSingleView{
 width:min(100%,1480px)!important;max-width:1480px!important;margin:0 auto!important;
}
#welcomeView{display:flex;flex-direction:column;gap:32px;padding:18px 12px 48px!important}
#analysisView{padding:20px 12px 56px!important}
.hero{
 position:relative;overflow:hidden;isolation:isolate;
 background:linear-gradient(120deg,#102d3b 0%,#15545a 58%,#087f83 100%)!important;
 border:1px solid rgba(255,255,255,.12);border-radius:24px!important;
 padding:clamp(30px,5vw,62px)!important;
 box-shadow:0 18px 44px rgba(13,49,61,.17)!important;
}
.hero:after{
 content:"";position:absolute;z-index:-1;width:420px;height:420px;right:-110px;top:-180px;
 border:1px solid rgba(255,255,255,.12);border-radius:50%;
 box-shadow:0 0 0 42px rgba(255,255,255,.035),0 0 0 88px rgba(255,255,255,.025)
}
.hero h1{max-width:900px!important;font-size:clamp(28px,4vw,43px)!important;line-height:1.13!important;letter-spacing:-.035em!important}
.hero p{max-width:900px!important;font-size:16px!important;line-height:1.75!important;color:#d9e8e9!important}
.hero-badge{background:rgba(255,255,255,.11)!important;border:1px solid rgba(255,255,255,.24)!important;letter-spacing:.04em}
.hero-btn{background:#e8b75f!important;color:#172d37!important;box-shadow:0 6px 18px rgba(8,24,31,.18)!important}
.hero-btn:hover{background:#f2c879!important;transform:translateY(-1px)}
.feat-grid{gap:16px!important;margin-top:20px!important}
.feat-card,.card,.ack-box,.src-item,.chart-box,.kpi{
 background:var(--uzp-surface)!important;border:1px solid var(--uzp-line)!important;
 border-radius:var(--uzp-radius)!important;box-shadow:var(--uzp-shadow)!important;
}
.feat-card{padding:22px!important;transition:transform .18s ease,border-color .18s ease,box-shadow .18s ease}
.feat-card:hover{transform:translateY(-2px);border-color:#b5d2d3!important;box-shadow:0 12px 30px rgba(20,43,58,.1)!important}
.feat-card h4{font-size:15px!important;line-height:1.4;color:var(--uzp-ink)!important}
.feat-card p{font-size:14px!important;line-height:1.65;color:var(--uzp-ink-soft)!important}
.card{padding:clamp(18px,2.4vw,28px)!important;margin:0 0 18px!important}
.header{background:linear-gradient(120deg,#102d3b,#15545a)!important;border-radius:18px!important;padding:24px 28px!important;box-shadow:var(--uzp-shadow)}
.header h1{font-size:clamp(21px,2.4vw,29px)!important;letter-spacing:-.02em}
h1,h2,h3,h4,h5{color:var(--uzp-ink);line-height:1.3}
h2{font-size:clamp(19px,2vw,24px)!important;letter-spacing:-.02em}
h3{font-size:18px}
p{line-height:1.65}
label{font-size:13px!important;font-weight:650!important;color:#405967!important;margin-bottom:7px!important}
select,input,textarea{
 min-height:44px!important;padding:10px 12px!important;border:1px solid #c8d7dc!important;
 border-radius:10px!important;background:#fff!important;color:var(--uzp-ink)!important;
 font:inherit!important;font-size:14px!important;box-shadow:inset 0 1px 2px rgba(20,43,58,.025);
}
textarea{min-height:110px!important;resize:vertical}
select:focus,input:focus,textarea:focus{
 outline:3px solid rgba(8,127,131,.15)!important;border-color:var(--uzp-teal)!important
}
button{
 min-height:42px;border-radius:10px!important;font-family:inherit!important;font-size:14px!important;
 font-weight:650!important;transition:background .16s ease,border-color .16s ease,transform .16s ease,box-shadow .16s ease;
}
button:focus-visible,a:focus-visible{outline:3px solid rgba(8,127,131,.42)!important;outline-offset:3px}
button:hover{filter:brightness(1.035)}
button:active{transform:translateY(1px)}
.grid{gap:16px!important}
.calendar-period-field{padding:2px 0}
.calendar-year-controls{gap:9px!important}
.calendar-year-controls input{min-width:8rem!important}
.kpi-row{gap:14px!important;margin:18px 0!important}
.kpi{padding:16px 18px!important;background:linear-gradient(180deg,#fff,#f8fbfb)!important}
.kpi .k-lbl{font-size:12px!important;letter-spacing:.025em;text-transform:uppercase}
.kpi .k-val{font-size:clamp(20px,2.2vw,26px)!important;color:var(--uzp-teal-dark)!important}
.charts{gap:16px!important}
.chart-box{padding:16px!important;background:#fff!important}
.chart-title{font-size:14px!important;color:var(--uzp-ink)!important}
.tabs{gap:8px!important;border-bottom:1px solid var(--uzp-line)!important}
.tab-btn{border:1px solid var(--uzp-line)!important;background:#f2f6f7!important;color:#3c5664!important}
.tab-btn.active{background:var(--uzp-ink)!important;color:#fff!important;border-color:var(--uzp-ink)!important}
table{font-size:13px!important;border-collapse:separate!important;border-spacing:0!important}
th,td{padding:10px 12px!important;border:0!important;border-bottom:1px solid #e3eaed!important;text-align:left!important;vertical-align:top}
th{background:#eef4f5!important;color:#294654!important;font-size:12px!important;font-weight:750!important;letter-spacing:.02em}
tr:last-child td{border-bottom:0!important}
tbody tr:hover td{background:#f8fbfb}
.src-grid{gap:16px!important}
.src-item{padding:18px!important;border-left:3px solid var(--uzp-teal)!important}
.src-tag{background:#e5f3f2!important;color:#086b70!important}
.ack-box{padding:22px!important}
.ack-card{border:1px solid var(--uzp-line)!important;border-radius:12px!important;background:#f8fbfb!important}
#uzpSidebarToggle{
 top:16px!important;left:16px!important;width:46px!important;height:46px!important;
 border-radius:13px!important;background:#fff!important;border:1px solid var(--uzp-line)!important;
 box-shadow:0 6px 18px rgba(20,43,58,.12)!important
}
#uzpSidebarToggle span{background:#1b4653!important}
#uzpSidebar{
 width:304px!important;background:#102d3b!important;color:#eaf3f3!important;
 border:0!important;padding:76px 18px 20px!important;box-shadow:12px 0 40px rgba(8,28,38,.22)!important
}
#uzpSidebar .sb-brand{font-size:23px!important;letter-spacing:-.04em;color:#fff!important}
#uzpSidebar .sb-sub{font-size:12px!important;color:#b5cccf!important}
#uzpSidebar .sb-section-label{color:#8eafb4!important;font-size:10px!important;letter-spacing:.12em!important;margin-top:22px!important}
#uzpSidebar .sb-link{
 color:#d5e4e5!important;border:1px solid transparent!important;padding:11px 12px!important;
 border-radius:10px!important;font-size:13px!important
}
#uzpSidebar .sb-link:hover,#uzpSidebar .sb-link.active{
 background:rgba(255,255,255,.10)!important;border-color:rgba(255,255,255,.10)!important;color:#fff!important
}
#uzpSidebar .sb-lang{background:rgba(255,255,255,.09)!important}
#uzpSidebar .sb-lang button{color:#d5e4e5!important}
#uzpSidebar .sb-lang button.active{background:#e8b75f!important;color:#18323c!important}
#uzpSidebar .sb-footer{border-color:rgba(255,255,255,.16)!important;color:#b5cccf!important}
#uzpInfoDrawerCard{border:1px solid var(--uzp-line)!important;border-radius:16px!important;box-shadow:0 20px 55px rgba(8,28,38,.2)!important}
#uzpInfoDrawerCard ul{line-height:1.7!important}
#uzpSidebarBackdrop.open{background:rgba(7,25,34,.48)!important;backdrop-filter:blur(2px)}
#btnLangUz,#btnLangEn{
 min-height:34px!important;border-radius:18px!important;font-size:12px!important;
 box-shadow:none!important
}
#analysisView [id$="Status"],#analysisView [role="status"]{line-height:1.55}
#uzpaleoclim-leaflet-map{border:1px solid var(--uzp-line)!important;border-radius:14px!important;overflow:hidden}
#scientificStatusAuditCard table{min-width:720px}
#outputArea{scroll-margin-top:20px}
@media(max-width:980px){
 body{padding:12px!important}
 #welcomeView,#analysisView{padding:12px 4px 36px!important}
 .hero{padding:30px 24px!important;border-radius:18px!important}
 .charts{grid-template-columns:1fr!important}
 .feat-grid{grid-template-columns:repeat(auto-fit,minmax(220px,1fr))!important}
 #uzpInfoDrawerCard{left:12px!important;right:12px!important;width:auto!important}
}
@media(max-width:640px){
 body{padding:8px!important;font-size:14px}
 #welcomeView,#analysisView{padding:8px 2px 28px!important}
 .hero{padding:26px 19px!important;border-radius:16px!important}
 .hero h1{font-size:27px!important}
 .hero p{font-size:14px!important}
 .hero-btn{width:100%!important}
 .feat-grid,.src-grid{grid-template-columns:1fr!important}
 .card{padding:16px!important;border-radius:13px!important}
 .grid{grid-template-columns:1fr!important}
 .kpi-row{grid-template-columns:repeat(2,minmax(0,1fr))!important}
 .kpi{padding:12px!important}
 .kpi .k-val{font-size:19px!important}
 table{display:block!important;max-width:100%;overflow-x:auto!important;white-space:nowrap}
 #uzpSidebar{width:min(88vw,320px)!important}
 #btnLangUz,#btnLangEn{min-width:34px!important;padding:4px 8px!important}
}
@media(prefers-reduced-motion:reduce){
 *,*::before,*::after{scroll-behavior:auto!important;transition:none!important;animation:none!important}
}


/* UI polish: global navigation, compact report accordions and readable diagnostic columns. */
.uzp-global-navbar{position:sticky;top:0;z-index:1000;display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:nowrap;min-width:0;margin:-20px -20px 20px;padding:10px 20px 10px 68px;background:#0f172a;color:#f8fafc;border-bottom:1px solid #334155;box-shadow:0 4px 14px rgba(15,23,42,.16)}
.uzp-global-brand{display:flex;align-items:baseline;gap:9px;flex:0 0 auto;color:#fff;text-decoration:none;font-size:19px;font-weight:800;white-space:nowrap}
.uzp-global-brand small{font-size:10px;font-weight:500;color:#cbd5e1}
.uzp-global-links{display:flex;align-items:center;gap:14px;flex:1 1 auto;min-width:0;flex-wrap:nowrap;overflow-x:auto;scrollbar-width:thin}
.uzp-global-links button,.uzp-global-languages button{flex:0 0 auto;width:auto!important;background:transparent;color:#e2e8f0;border:1px solid transparent;padding:7px 9px;border-radius:7px;font-size:11.5px;font-weight:650;white-space:nowrap}
.uzp-global-links button:hover{background:#1e293b;border-color:#475569}
.uzp-global-languages{display:flex;flex:0 0 auto;gap:3px;padding:3px;border:1px solid #475569;border-radius:18px}
.uzp-global-languages button{min-width:36px;padding:5px 9px;border-radius:14px}
.uzp-global-languages button[aria-pressed="true"]{background:#f59e0b;color:#0f172a}
.report-accordion{margin:10px 0;border:1px solid #dbe3ec;border-radius:9px;background:#fff;overflow:hidden}
.report-accordion>summary{cursor:pointer;padding:11px 13px;background:#f8fafc;font-weight:700;color:#1e293b}
.report-accordion[open]>summary{border-bottom:1px solid #e2e8f0}
.data-inventory-scroll,.formula-diagnostics-scroll{max-width:100%;overflow-x:auto;padding:8px}
.formula-diagnostics-table{width:100%;min-width:760px;table-layout:auto}
.formula-diagnostics-table th,.formula-diagnostics-table td{padding:8px 10px;vertical-align:top}
.formula-diagnostics-table th[data-field="id"],.formula-diagnostics-table td[data-field="id"]{width:78px;min-width:78px;white-space:nowrap;word-break:keep-all;overflow-wrap:normal}
.formula-diagnostics-table th[data-field="permission"],.formula-diagnostics-table td[data-field="permission"]{width:150px;min-width:150px;white-space:nowrap;word-break:keep-all;overflow-wrap:normal}
@media(max-width:900px){.uzp-global-navbar{align-items:center;gap:10px}.uzp-global-brand small{display:none}.uzp-global-links{gap:12px}}
@media(max-width:560px){.uzp-global-navbar{margin:-12px -12px 14px;padding:9px 10px 9px 68px;gap:7px}.uzp-global-brand{font-size:16px}.uzp-global-links{gap:10px}.uzp-global-links button{font-size:10.5px;padding:6px 7px}.uzp-global-languages{gap:1px;padding:2px}.uzp-global-languages button{min-width:29px;padding:4px 6px}}

/* Frontend-only layout and drawer stacking corrections. */
#uzpSidebarToggle{z-index:10000!important}
#uzpSidebarBackdrop{z-index:9990!important}
#uzpSidebar{top:0!important;z-index:9995!important;padding-top:72px!important}
.uzp-global-navbar{z-index:1000!important}
.uzp-global-links,.uzp-global-links button,.uzp-global-brand{white-space:nowrap}
.uzp-global-links{gap:14px!important}
#welcomeView{display:flex;flex-direction:column;gap:32px!important}
#welcomeView .hero-badge{margin-bottom:22px!important}
#welcomeView .hero h1{margin-bottom:20px!important}
#welcomeView .hero p{margin-bottom:0!important}
.uzp-home-sources-action{display:flex;align-items:center;flex-wrap:wrap;gap:14px!important;margin:0!important}
.uzp-home-sources-action button{margin:0!important}
#welcomeView>div[style*="background:#fffbeb"]{margin:0!important}
#welcomeView .feat-grid{gap:20px!important;margin:0!important}
#welcomeView>.card{margin:0!important}
#welcomeView>div[style*="margin-top:18px"]{margin-top:0!important}
#welcomeView .ack-box{width:100%}
.uzp-beta-badge{display:inline-flex;align-items:center;justify-content:center;padding:4px 10px;border-radius:999px;background:#fff1cf;border:1px solid #f4d28a;color:#86520b;font-size:10px;font-weight:800;letter-spacing:.09em;line-height:1.2}
.uzp-module-page-header{scroll-margin-top:84px}
.uzp-module-page-actions{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.uzp-module-home-button{background:#fff!important;color:#163b49!important;border:1px solid rgba(255,255,255,.55)!important}
@media(max-width:640px){#welcomeView{gap:26px!important}.uzp-home-sources-action{align-items:stretch}.uzp-home-sources-action button{flex:1 1 100%}.uzp-module-page-actions{width:100%}}
</style>
<script id="uzpGlobalFmtScore">
window.uzpFmtScore = function(v) {
  if (v === null || v === undefined || v === "") return "";
  var n = parseFloat(String(v).replace(",", "."));
  return Number.isFinite(n) ? n.toFixed(1) : String(v);
};
</script>
<script id="uzpScientificTypography">
(function(){
  function normalizeScientificText(value){
    return String(value)
      .replace(/\\b8180\\b/g,"δ¹⁸O")
      .replace(/\\b813C\\b/gi,"δ¹³C")
      .replace(/%%/g,"‰")
      .replace(/☒be/gi,"BETA")
      .replace(/\\b20(?=\\s*(?:sigma|σ|uncertainty|confidence|interval|CI)\\b)/gi,"2σ")
      .replace(/\\$([^$\\n]+)\\$/g,"$1");
  }
  function visit(root){
    if(!root)return;
    if(root.nodeType===3){const next=normalizeScientificText(root.nodeValue||"");if(next!==root.nodeValue)root.nodeValue=next;return;}
    if(root.nodeType!==1 || /^(SCRIPT|STYLE|TEXTAREA|INPUT|SELECT|OPTION)$/.test(root.tagName))return;
    for(let child=root.firstChild;child;child=child.nextSibling)visit(child);
  }
  function start(){
    visit(document.body);
    if(!window.MutationObserver)return;
    const observer=new MutationObserver(records=>records.forEach(record=>{
      if(record.type==="characterData")visit(record.target);
      else record.addedNodes.forEach(visit);
    }));
    observer.observe(document.body,{subtree:true,childList:true,characterData:true});
  }
  if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",start,{once:true});else start();
})();
</script>
<script id="uzpOpenAnalysisBootstrap">
window.openAnalysis = function openAnalysis() {
  var welcome = document.getElementById("welcomeView");
  var sources = document.getElementById("sourcesView");
  var single = document.getElementById("sourceSingleView");
  var analysis = document.getElementById("analysisView");
  if (welcome) welcome.style.display = "none";
  if (sources) sources.style.display = "none";
  if (single) single.style.display = "none";
  if (analysis) analysis.style.display = "block";
  try { window.scrollTo({ top: 0, behavior: "smooth" }); } catch (e) {}
  if (!window.__uzpacAnalysisInitialized) {
    window.__uzpacAnalysisInitialized = true;
    if (typeof window.renderCompareChips === "function") window.renderCompareChips();
    if (typeof window.loadFeedback === "function") window.loadFeedback();
    var output = document.getElementById("outputArea");
    if (output) output.style.display = "none";
  }
};
</script>
</head>
<body>

<button type="button" id="uzpSidebarToggle" aria-label="Menu" onclick="uzpToggleSidebar()">
  <span></span>
  <span></span>
  <span></span>
</button>
<div id="uzpSidebarBackdrop" onclick="uzpCloseAllSidebars()"></div>
<aside id="uzpSidebar" aria-label="Primary Navigation">
  <div>
    <div class="sb-brand">UzPaC</div>
    <div class="sb-sub">Paleoclimate &amp; Agroecology</div>
    <div class="sb-lang">
      <button type="button" id="sbLangUz" onclick="uzpSwitchLang('uz')">UZ</button>
      <button type="button" id="sbLangEn" onclick="uzpSwitchLang('en')">EN</button>
    </div>

    <div class="sb-section-label">Ma'lumot va Metodika</div>
    <nav class="sb-nav">
      <button type="button" class="sb-link" onclick="uzpNavTo('sources')">🌐 <span>Ochiq Manbalar</span></button>
      <button type="button" class="sb-link" onclick="uzpOpenInfoPanel('methodology')">🔬 <span>Metodologiya</span></button>
      <button type="button" class="sb-link" onclick="uzpOpenInfoPanel('siteinfo')">ℹ️ <span>Sayt haqida / About</span></button>
    </nav>
    <div class="sb-section-label">Tadqiqot ish joyi / Research workspace</div>
    <nav class="sb-nav" aria-label="Research workspace">
      <button type="button" class="sb-link" onclick="uzpNavTo('top')">⌂ <span>Bosh sahifa / Home</span></button>
      <button type="button" class="sb-link" onclick="uzpNavTo('analysis')">◈ <span>Hisoblash / Analysis</span></button>
      <button type="button" class="sb-link" onclick="uzpNavTo('map')">⌖ <span>Yodgorliklar xaritasi / Site map</span></button>
      <button type="button" class="sb-link" onclick="uzpNavTo('proxies')">◉ <span>Proksi dalillari / Proxy evidence</span></button>
      <button type="button" class="sb-link" onclick="uzpNavTo('compare')">⇄ <span>Vohalararo tahlil / Oasis comparison</span></button>
      <button type="button" class="sb-link" onclick="uzpNavTo('audit')">✓ <span>Ilmiy audit / Scientific audit</span></button>
      <button type="button" class="sb-link" onclick="uzpNavTo('export')">⇩ <span>Hisobot va eksport / Reports</span></button>
      <button type="button" class="sb-link" onclick="window.location.href='/archaeomind'">▤ <span>ArchaeoMind · Beta</span></button>
      <button type="button" class="sb-link" onclick="window.location.href='/site-registry-editor'">📝 <span>Yodgorlik ma’lumotlarini tahrirlash / Edit site records</span></button>
    </nav>
  </div>
  <div class="sb-footer">
    <div><strong>220</strong> Arxeologik obyekt / Archaeological sites</div>
    <div>Paleoclimate • Archaeology • Evidence provenance</div>
  </div>
</aside>

<div id="uzpInfoDrawerCard" role="dialog" aria-live="polite">
  <button type="button" class="sb-close-btn" onclick="uzpCloseInfoPanel()">✕</button>
  <div id="uzpInfoDrawerBody"></div>
</div>

<script>
(function () {
function uzpFmtScore(v) {
  var n = parseFloat(v);
  return Number.isFinite(n) ? n.toFixed(1) : String(v ?? "");
}

function initUzpSidebarAndInfo() {
  const INFO_CONTENT = {
    uz: {
      sources: {
        title: "🌐 Ochiq Ilmiy Manbalar (Open Data Sources)",
        items: [
          "<strong>1. NOAA Paleoclimate Arxivlari:</strong> Markaziy Osiyo g'or speleotemlari, Tyan-Shan daraxt halqalari, Guliya muz o'zagi hamda quyosh/vulqon faolligi; tahlil qamrovi tanlangan davr va manba mavjudligiga bog'liq.",
          "<strong>2. Copernicus ERA5-Land:</strong> Qish, Bahor, Yoz va Kuz fasllari bo'yicha T_min, T_o'rt, T_max hamda issiq/sovuq to'lqin ekstremumlari.",
          "<strong>3. GloFAS &amp; ISRIC SoilGrids 2.0:</strong> Daryo oqimi sarfi (m³/s) va SoilGrids zamonaviy tuproq xususiyatlari model prognozlari (SOC, loy/qum, pH); qadimgi tuproq kuzatuvi yoki bonitet balli emas.",
          "<strong>4. FAO EcoCrop:</strong> Ekin mosligi bo‘yicha hisoblar alohida metodik tekshiruv talab qiladi; SoilGrids boniteti qadimgi tuproq sifatida ishlatilmaydi.",
          "<strong>5. PRIMAP-hist v2.8 (GHG):</strong> Inson tomonidan chiqarilayotgan issiqxona gazlari (CO₂, CH₄, N₂O) emissiyasi va iqlimiy siljishlar tahlili.",
          "<strong>6. OpenStreetMap &amp; Wikidata:</strong> O'zbekiston hududidagi 220 ta arxeologik yodgorlik koordinatalari va voha pasportlari."
        ]
      },
      methodology: {
        title: "🔬 Ilmiy Metodologiya (Methodology)",
        items: [
          "<strong>Top-3 ML Ansambli (RF • GBR • GPR):</strong> Random Forest, Gradient Boosting va Gaussian Process modellari birgalikda o'rtacha harorat va ±σ model dispersiyasini hisoblaydi.",
          "<strong>4 Fasl va Agroekologik Sintez:</strong> Yillik va fasliy ekstremumlar, yog'ingarchilik, daryo oqimi hamda ekin mosligi ballari o'zaro bog'langan holda baholanadi.",
          "<strong>Anomaliya va AI Tahlil:</strong> Harorat, namlik, daryo sarfi va model tafovutidagi keskin og'ishlar ajratilib, OpenAlex va Google Scholar adabiyotlari bilan bog'lanadi.",
          "<strong>Validatsiya va Kelajak Yo'nalishi:</strong> 1880–2020 meteorologik kuzatuvlar bilan hindcasting (RMSE, MAE, R²) hamda arxeologik qazishma faktlari (Ground Truth) asosida 3 tomonlama tekshiruv."
        ]
      },
      siteinfo: {
        title: "ℹ️ UzPaC Haqida (Site Info)",
        items: [
          "<strong>Platforma:</strong> UzPaC — O'zbekiston arxeologik yodgorliklari uchun yagona paleoiqlim, 4 fasl va agroekologiya tahlil tizimi.",
          "<strong>Muallif:</strong> Jamshidjon Kholdorov (Arxeometriya, Paleoiqlim, Agroekologiya, Bioarxeologiya va Geoarxeologiya yo'nalishi).",
          "<strong>4 Ustunli Ilmiy Maqsad:</strong> Paleoiqlim/Agroekologiya asosini Arxeobotanika (don, gulchang, fitolit), Arxeozoologiya (fauna va izotoplar) hamda Geoarxeologiya (paleo-o'zanlar, litologiya, seysmik yoriqlar) bilan birlashtirish.",
          "<strong>Iqtibos (How to Cite):</strong> Kholdorov, J. (2026). <em>UzPaC: Paleoclimate &amp; Agroecology Platform for Uzbekistan Archaeological Sites</em> (220 Sites Dataset &amp; Multi-Proxy ML Ensemble)."
        ]
      }
    },
    en: {
      sources: {
        title: "🌐 Open Scientific Data Sources",
        items: [
          "<strong>1. NOAA Paleoclimate Archives:</strong> Central Asian cave speleothems, Tien Shan tree rings, Guliya ice core, and solar/volcanic forcing; coverage depends on the selected period and available source records.",
          "<strong>2. Copernicus ERA5-Land:</strong> Winter, Spring, Summer, and Autumn T_min, T_mean, T_max, and heatwave/cold-spell extremes.",
          "<strong>3. GloFAS &amp; ISRIC SoilGrids 2.0:</strong> River discharge (m³/s) and modelled modern-soil properties (SOC, clay/sand, pH); not a validated fertility score across oases and basins.",
          "<strong>4. FAO EcoCrop:</strong> Crop suitability modeling for Wheat, Barley, Millet, Rice, and Cotton under reconstructed climate regimes.",
          "<strong>5. PRIMAP-hist v2.8 (GHG):</strong> Anthropogenic greenhouse gas emissions (CO₂, CH₄, N₂O) for modern and scenario climate attribution.",
          "<strong>6. OpenStreetMap &amp; Wikidata:</strong> Georeferenced coordinates and oasis metadata for 220 archaeological sites in Uzbekistan."
        ]
      },
      methodology: {
        title: "🔬 Scientific Methodology",
        items: [
          "<strong>Top-3 ML Ensemble (RF • GBR • GPR):</strong> Random Forest, Gradient Boosting, and Gaussian Process models compute mean temperature and ±σ ensemble spread.",
          "<strong>4-Season &amp; Agroecological Synthesis:</strong> Annual and seasonal extremes, precipitation, river discharge, and crop suitability scores are evaluated jointly.",
          "<strong>Anomaly Detection &amp; AI Literature Bot:</strong> Multi-factor climate/hydrological outliers are identified and linked with OpenAlex and Google Scholar literature.",
          "<strong>Validation Roadmap:</strong> 1880–2020 instrumental hindcasting (RMSE, MAE, R²) and 3-way Trio validation against excavated archaeological Ground Truth."
        ]
      },
      siteinfo: {
        title: "ℹ️ About UzPaC (Site Info)",
        items: [
          "<strong>Platform:</strong> UzPaC — Integrated paleoclimate, 4-season, and agroecology platform for Uzbekistan archaeological sites.",
          "<strong>Author:</strong> Jamshidjon Kholdorov (Archaeometry, Paleoclimate, Agroecology, Bioarchaeology &amp; Geoarchaeology).",
          "<strong>4-Pillar Synthesis Vision:</strong> Integrating Paleoclimate/Agroecology with Archaeobotany (macroremains, pollen, phytoliths), Archaeozoology (fauna &amp; isotopes), and Geoarchaeology (paleochannels, lithology, active faults).",
          "<strong>How to Cite:</strong> Kholdorov, J. (2026). <em>UzPaC: Paleoclimate &amp; Agroecology Platform for Uzbekistan Archaeological Sites</em> (220 Sites Dataset &amp; Multi-Proxy ML Ensemble)."
        ]
      }
    }
  };

  let activeInfoKey = null;

  window.uzpToggleSidebar = function() {
    const sb = document.getElementById("uzpSidebar");
    const bd = document.getElementById("uzpSidebarBackdrop");
    if (!sb) return;
    const isOpen = sb.classList.toggle("open");
    if (bd) bd.classList.toggle("open", isOpen);
    if (!isOpen) window.uzpCloseInfoPanel();
  };

  window.uzpCloseInfoPanel = function() {
    activeInfoKey = null;
    const card = document.getElementById("uzpInfoDrawerCard");
    if (card) card.classList.remove("open");
  };

  window.uzpCloseAllSidebars = function() {
    const sb = document.getElementById("uzpSidebar");
    const bd = document.getElementById("uzpSidebarBackdrop");
    if (sb) sb.classList.remove("open");
    if (bd) bd.classList.remove("open");
    window.uzpCloseInfoPanel();
  };

  window.uzpOpenInfoPanel = function(key) {
    if (key === "sources" && typeof window.openSourcesView === "function") { window.openSourcesView(); return; }
    activeInfoKey = key;
    const lang = (typeof currentLang !== "undefined" && currentLang === "en") ? "en" : "uz";
    const data = (INFO_CONTENT[lang] && INFO_CONTENT[lang][key]) ? INFO_CONTENT[lang][key] : INFO_CONTENT.uz[key];
    const card = document.getElementById("uzpInfoDrawerCard");
    const body = document.getElementById("uzpInfoDrawerBody");
    if (!card || !body || !data) return;
    body.innerHTML = "<h4>" + data.title + "</h4><ul>" + data.items.map(i => "<li>" + i + "</li>").join("") + "</ul>";
    card.classList.add("open");
  };

  function syncSbLangButtons() {
    const lang = (typeof currentLang !== "undefined" && currentLang) ? currentLang : "uz";
    const uzBtn = document.getElementById("sbLangUz");
    const enBtn = document.getElementById("sbLangEn");
    if (uzBtn) uzBtn.classList.toggle("active", lang === "uz");
    if (enBtn) enBtn.classList.toggle("active", lang === "en");
    if (activeInfoKey) window.uzpOpenInfoPanel(activeInfoKey);
  }

  window.uzpSwitchLang = function(lang) {
    if (typeof setLang === "function") setLang(lang);
    setTimeout(syncSbLangButtons, 40);
  };

  function ensureWorkspaceModuleHeader(root, section) {
    const labels = {
      analysis: ["Yodgorlik tahlili", "Archaeological site analysis", "Tanlangan yodgorlik, davr, xarita va unga tegishli tahlil natijalari.", "Selected site, period, map and related analysis results.", "site-analysis"],
      map: ["Yodgorliklar xaritasi", "Archaeological site map", "Yodgorliklar joylashuvi va mavjud geografik ma’lumotlar.", "Site locations and available geographic information.", "site-map"],
      proxies: ["Proksi dalillari", "Proxy evidence", "Proksi arxivlari, xronologiya va manba kuzatuvlari.", "Proxy archives, chronology and source observations.", "proxy-evidence"],
      compare: ["Vohalararo tahlil", "Oasis comparison", "Tanlangan davr bo‘yicha hududiy dalillar va taqqoslash tayyorligi.", "Regional evidence and comparison readiness for the selected period.", "oasis-comparison"],
      audit: ["Ilmiy audit", "Scientific audit", "Datasetlar, formulalar, validatsiya va ilmiy cheklovlar.", "Datasets, formulas, validation and scientific limitations.", "scientific-audit"],
      export: ["Hisobotlar", "Reports", "Mavjud tahlil natijalari va eksportlar.", "Available analysis results and exports.", "reports"]
    };
    const meta = labels[section];
    if (!meta) return null;
    let header = root.querySelector("#uzpModulePageHeader");
    if (!header) {
      header = document.createElement("section");
      header.id = "uzpModulePageHeader";
      header.className = "uzp-module-page-header";
      header.setAttribute("aria-label", "Analysis workspace");
      const copy = document.createElement("div");
      copy.className = "uzp-module-page-copy";
      const title = document.createElement("h1");
      title.id = "uzpModulePageTitle";
      const description = document.createElement("p");
      description.id = "uzpModulePageDescription";
      copy.append(title, description);
      const actions = document.createElement("div");
      actions.className = "uzp-module-page-actions";
      const homeButton = document.createElement("button");
      homeButton.type = "button";
      homeButton.className = "back-btn uzp-module-home-button";
      homeButton.addEventListener("click", function () { if (typeof window.showWelcome === "function") window.showWelcome(); });
      const button = document.createElement("button");
      button.type = "button";
      button.id = "uzpModulePdfButton";
      button.className = "uzp-module-pdf-button";
      button.addEventListener("click", function () {
        if (typeof window.uzpExportCurrentModulePdf === "function") {
          window.uzpExportCurrentModulePdf(header.dataset.module, button);
        }
      });
      const status = document.createElement("span");
      status.id = "uzpModulePdfStatus";
      status.setAttribute("role", "status");
      status.setAttribute("aria-live", "polite");
      actions.append(homeButton, button, status);
      header.append(copy, actions);
      root.insertBefore(header, root.firstChild);
    }
    header.dataset.module = meta[4];
    header.querySelector("#uzpModulePageTitle").textContent = currentLang === "en" ? meta[1] : meta[0];
    header.querySelector("#uzpModulePageDescription").textContent = currentLang === "en" ? meta[3] : meta[2];
    const homeButton = header.querySelector(".uzp-module-home-button");
    homeButton.textContent = currentLang === "en" ? "← Back to Home" : "← Bosh sahifaga qaytish";
    const button = header.querySelector("#uzpModulePdfButton");
    button.textContent = currentLang === "en" ? "Create PDF report" : "PDF hisobot yaratish";
    button.disabled = false;
    button.dataset.reportId = "";
    button.dataset.downloadUrl = "";
    header.querySelector("#uzpModulePdfStatus").textContent = "";
    header.classList.remove("uzp-route-hidden");
    return header;
  }

  window.uzpNavTo = function(section) {
    window.uzpCloseAllSidebars();
    if (section === "compare" && typeof window.syncOasisPeriodFromMain === "function") window.syncOasisPeriodFromMain();
    if (section === "sources") { if (typeof window.openSourcesView === "function") window.openSourcesView(); return; }
    if (section === "top") {
      const header = document.getElementById("uzpModulePageHeader");
      if (header) header.style.display = "none";
      window.scrollTo({ top: 0, behavior: "smooth" });
      return;
    }
    if (typeof window.openAnalysis === "function") {
      const analysisRoot = document.getElementById("analysisView");
      if (analysisRoot && analysisRoot.style.display === "none") { window.__uzpacModuleRouting = true; try { window.openAnalysis(); } finally { window.__uzpacModuleRouting = false; } }
    }
    const analysisRoot = document.getElementById("analysisView");
    if (!analysisRoot) return;
    const selectors = {
      analysis: ["#runBtn", "#uzpaleoclim-map-card", "#analysisErrorBox", "#calculationReadinessPanel", "#outputArea", "#historicalClimateCard", "#anomalyDetectorCard", "#aiArticleBotCard"],
      map: ["#uzpaleoclim-map-card"],
      proxies: ["#speleothemProxyExportControls", "#speleothemProxySummary", "#exploratoryControls"],
      anomalies: ["#anomalyDetectorCard", "#aiArticleBotCard"],
      compare: ["#cmpRegionFilter", "#compareResultArea", "#regionalProxyCalcBtn", "#regionalProxyCalcArea"],
      audit: ["#scientificStatusAuditCard"],
      export: ["#allResultsExportCard"]
    };
    const header = ensureWorkspaceModuleHeader(analysisRoot, section);
    if (!header) return;
    header.style.display = "flex";
    const keep = new Set([header]);
    const keepBranch = node => { while (node && node !== analysisRoot) { keep.add(node); node = node.parentElement; } };
    const keepTree = node => { if (!node) return; keep.add(node); node.querySelectorAll("*").forEach(child => keep.add(child)); };
    keepTree(header);
    let matched = 0;
    (selectors[section] || []).forEach(selector => {
      const target = analysisRoot.querySelector(selector);
      if (!target) return;
      matched++;
      const panel = selector === "#uzpaleoclim-map-card" ? target : (target.closest(".card") || target);
      keepBranch(panel);
      keepTree(panel);
    });
    if (section === "analysis") {
      const runButton = analysisRoot.querySelector("#runBtn");
      const sharedContextPanel = runButton ? runButton.closest(".card") : null;
      keepBranch(sharedContextPanel);
      keepTree(sharedContextPanel);
    }
    analysisRoot.querySelectorAll("*").forEach(el => {
      if (el.tagName === "SCRIPT" || el.tagName === "STYLE") return;
      el.classList.toggle("uzp-route-hidden", !keep.has(el));
    });
    let empty = analysisRoot.querySelector("#uzpModuleEmptyNotice");
    if (!empty) {
      empty = document.createElement("p");
      empty.id = "uzpModuleEmptyNotice";
      empty.className = "uzp-module-empty";
      header.after(empty);
    }
    empty.classList.remove("uzp-route-hidden");
    empty.style.display = matched ? "none" : "block";
    empty.textContent = currentLang === "en"
      ? "This workspace has no available panel in the current application version."
      : "Ushbu ish oynasi uchun hozirgi dastur versiyasida tegishli panel topilmadi.";
    header.classList.remove("uzp-route-hidden");
    header.scrollIntoView({ behavior: "smooth", block: "start" });
    if (section === "map" || section === "analysis") {
      setTimeout(() => window.dispatchEvent(new Event("resize")), 120);
    }
  };

  window.addEventListener("DOMContentLoaded", syncSbLangButtons);
  setTimeout(syncSbLangButtons, 150);
}

initUzpSidebarAndInfo();
})();
</script>

<header class="uzp-global-navbar" role="banner">
  <a class="uzp-global-brand" href="/" aria-label="UzPaC home">UzPaC <small>Evidence-led paleoclimate research</small></a>
  <nav class="uzp-global-links" aria-label="Main navigation">
    <button type="button" data-nav-uz="Bosh sahifa" data-nav-en="Home" onclick="showWelcome()">Bosh sahifa</button>
    <button type="button" data-nav-uz="Nuqta tahlili" data-nav-en="Site analysis" onclick="uzpNavTo('analysis')">Nuqta tahlili</button>
    <button type="button" data-nav-uz="Vohalar" data-nav-en="Oases" onclick="uzpNavTo('compare')">Vohalar</button>
    <button type="button" data-nav-uz="Manbalar" data-nav-en="Sources" onclick="uzpNavTo('sources')">Manbalar</button>
    <button type="button" data-nav-uz="Audit" data-nav-en="Audit" onclick="uzpNavTo('audit')">Audit</button>
    <button type="button" data-nav-uz="Hisobot" data-nav-en="Reports" onclick="uzpNavTo('export')">Hisobot</button>
    <button type="button" onclick="window.location.href='/archaeomind'">ArchaeoMind · Beta</button>
  </nav>
  <div class="uzp-global-languages" aria-label="Language">
    <button type="button" id="btnLangUz" onclick="setLang('uz')">UZ</button>
    <button type="button" id="btnLangEn" onclick="setLang('en')">EN</button>
  </div>
</header>

<div id="welcomeView">


  <div class="hero">
    <div class="hero-badge" data-t="badge">O‘zbekiston Arxeologiyasi va Paleoiqlim Tadqiqotlari Uchun</div>
    <h1 data-t="hero_title">UzPaC — O‘zbekiston Yodgorliklari Uchun Paleoiqlim va Agroekologiya Platformasi</h1>
    <p data-t="hero_desc">UzPaC O‘zbekiston arxeologik yodgorliklari bo‘yicha paleoiqlim dalillarini yig‘ish, manbalar va xronologiyani tekshirish hamda tanlangan davrga mos ma’lumotlarni tahlil qilish uchun ilmiy platformadir. Hozirgi bosqichda u ma’lumotlar qamrovi, proksi dalillari va metodlar tayyorligini baholaydi; mustaqil validatsiyadan o‘tgan qadimgi harorat va yog‘in rekonstruksiyasi hali taqdim etilmaydi.</p>

  </div>
  <div class="uzp-home-sources-action">
    <button type="button" class="uzp-home-primary" onclick="if(window.uzpNavTo){window.uzpNavTo('analysis')}else{openAnalysis()}" data-t="btn_site_analysis">Nuqta tahlili →</button>
    <button type="button" class="uzp-home-primary" onclick="if(window.uzpNavTo){window.uzpNavTo('compare')}else{openAnalysis()}" data-t="btn_oasis_analysis">Voha tahlili →</button>
    <button type="button" onclick="openSourcesView()" data-t="btn_sources">Ochiq ma’lumot manbalari →</button>
    <button type="button" onclick="window.location.href='/archaeomind'">ArchaeoMind · Beta →</button>
  </div>

  <div style="background:#fffbeb; border:1px solid #fde68a; border-left:5px solid #f59e0b; border-radius:10px; padding:12px 16px; margin-bottom:16px; font-size:13px; color:#78350f; display:flex; align-items:center; gap:10px;">
    <span style="font-size:18px;">🎓</span>
    <div><b data-t="notice_lbl">O‘quv-Amaliyot Loyihasi Eslatmasi:</b> <span data-t="notice_txt">Ushbu veb-platforma arxeometriya, paleoiqlim va agroekologiya yo‘nalishidagi o‘quv-amaliyot (ilmiy-tadqiqot mashg‘uloti) doirasida ishlab chiqilgan bo‘lib, ma’lumotlar bazasini yanada boyitish uchun taklif va mulohazalar ochiq.</span></div>
  </div>

  <div class="feat-grid">
    <div class="feat-card">
      <h4 data-t="f1_t">1. Multi-Proxy &amp; Top-3 ML Ansambl</h4>
      <p data-t="f1_d">Random Forest, Gradient Boosting va Gaussian Process algoritmlari asosida o‘rtacha havo harorati (±σ aniqlik bilan) va real his qilinadigan haroratni hisoblaydi.</p>
    </div>
    <div class="feat-card">
      <h4 data-t="f2_t">2. 4 Fasl Extremum Rekonstruksiyasi</h4>
      <p data-t="f2_d">ERA5-Land bazasi asosida Qish, Bahor, Yoz va Kuz fasllari uchun minimal (T_min), o‘rtacha va maksimal (T_max) harorat hamda issiq/sovuq to‘lqinlarni modellashtiradi.</p>
    </div>
    <div class="feat-card">
      <h4 data-t="f3_t">3. Self-Healing Tuproq &amp; Daryo Havzasi</h4>
      <p data-t="f3_d">ISRIC SoilGrids 2.0 zamonaviy tuproq xususiyatlarining model prognozi (SOC, loy/qum, pH); bonitet emas va GloFAS daryo suv sarfi (m³/s) hamda FAO EcoCrop bo‘yicha bug‘doy, arpa, tariq va paxta mosligini baholaydi.</p>
    </div>
    <div class="feat-card">
      <h4 data-t="f4_t">4. Ochiq Yodgorliklar Bazasi &amp; Qiyoslash</h4>
      <p data-t="f4_d">OpenStreetMap va Wikidata’dan yuklangan O‘zbekiston yodgorliklari ro‘yxatidan bir nechta vohani tanlab, barcha iqlimiy va agroekologik ko‘rsatkichlarni yonma-yon solishtiradi.</p>
    </div>
  </div>

  <div class="card" style="margin-top:22px;">
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:8px;">
      <h3 style="margin:0; font-size:17px; color:#0f172a;" data-t="wfb_title">Komment va Izohlar (Ma’lumotlarni Boyitish Bo‘yicha Takliflar)</h3>
      <span class="uzp-beta-badge" aria-label="Beta">BETA</span>
    </div>
    <p style="margin:0 0 12px 0; font-size:13px; color:#475569;" data-t="wfb_desc">Ushbu o‘quv-amaliyot loyihasi bo‘yicha fikrlaringiz, yangi yodgorlik koordinatalari yoki ma’lumotlarni boyitish bo‘yicha komment yozib qoldiring:</p>
    <div style="display:grid; grid-template-columns: 1fr 1fr; gap:10px; margin-bottom:10px;">
      <div>
        <label data-t="lbl_author">Ismingiz / Lavozimingiz</label>
        <input id="wFbAuthor" placeholder="Ismingizni kiriting...">
      </div>
      <div>
        <label data-t="lbl_wcat">Mavzu / Yo‘nalish</label>
        <select id="wFbCategory">
          <option value="Umumiy komment / Fikr" data-t="cat_w1">Umumiy komment va baholash</option>
          <option value="Yangi yodgorlik qo‘shish" data-t="cat_w2">Yangi arxeologik yodgorlik qo‘shish</option>
          <option value="Paleoiqlim va Proksi ma’lumotlar" data-t="cat_w3">Paleoiqlim va arxeobotanik ma’lumotlar</option>
          <option value="Texnik va ilmiy taklif" data-t="cat_w4">Texnik va ilmiy taklif</option>
        </select>
      </div>
    </div>
    <div style="margin-bottom:10px;">
      <label data-t="lbl_wtext">Komment / Izoh matni</label>
      <textarea id="wFbText" rows="3" placeholder="Kommentingizni shu yerga yozing..."></textarea>
    </div>
    <button type="button" onclick="submitWelcomeFeedback()" id="wFbBtn" style="width:auto; background:#0f766e; padding:10px 20px;" data-t="btn_wfb">Komment Qoldirish</button>
    <div id="wFbList" style="margin-top:16px; display:flex; flex-direction:column; gap:10px;"></div>
  </div>

  <div style="margin-top:18px; padding:14px 18px; background:#fff; border:1px solid #e2e8f0; border-radius:12px; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; font-size:12.5px; color:#475569;">
      <div class="ack-box">
    <div class="ack-head">
      <h4 data-t="ack_title">Ma’lumot Manbalari Tashkilotlari (Acknowledgments)</h4>
      <span data-t="ack_sub">Ochiq ilmiy ma’lumotlar uchun minnatdorchilik</span>
    </div>
    <div class="ack-grid">
      <a class="ack-card" href="https://www.ncei.noaa.gov/products/paleoclimatology" target="_blank" rel="noopener noreferrer">
        <svg width="36" height="36" viewBox="0 0 36 36" fill="none"><circle cx="18" cy="18" r="16" fill="#0f4c81"/><path d="M5 20c5-7 13-7 26 0" stroke="#38bdf8" stroke-width="2.5" fill="none"/><path d="M7 24c6-5 15-5 22 0" stroke="#ffffff" stroke-width="2" fill="none"/></svg>
        <span class="ack-name">NOAA Paleoclimate</span>
      </a>
      <a class="ack-card" href="https://cds.climate.copernicus.eu/" target="_blank" rel="noopener noreferrer">
        <svg width="36" height="36" viewBox="0 0 36 36" fill="none"><circle cx="18" cy="18" r="16" fill="#1e3a8a"/><circle cx="18" cy="18" r="8" stroke="#fbbf24" stroke-width="2.5" fill="none"/><circle cx="26" cy="11" r="3.2" fill="#38bdf8"/></svg>
        <span class="ack-name">Copernicus ERA5 / GloFAS</span>
      </a>
      <a class="ack-card" href="https://soilgrids.org/" target="_blank" rel="noopener noreferrer">
        <svg width="36" height="36" viewBox="0 0 36 36" fill="none"><rect x="4" y="6" width="28" height="7" rx="3" fill="#78350f"/><rect x="4" y="15" width="28" height="7" rx="3" fill="#b45309"/><rect x="4" y="24" width="28" height="6" rx="3" fill="#15803d"/></svg>
        <span class="ack-name">ISRIC SoilGrids</span>
      </a>
      <a class="ack-card" href="https://www.fao.org/" target="_blank" rel="noopener noreferrer">
        <svg width="36" height="36" viewBox="0 0 36 36" fill="none"><circle cx="18" cy="18" r="16" fill="#0284c7"/><path d="M18 9v18M12 15l6-4 6 4M13 21l5 4 5-4" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>
        <span class="ack-name">FAO EcoCrop</span>
      </a>
      <a class="ack-card" href="https://www.openstreetmap.org/" target="_blank" rel="noopener noreferrer">
        <svg width="36" height="36" viewBox="0 0 36 36" fill="none"><rect x="4" y="4" width="28" height="28" rx="7" fill="#ecfdf5" stroke="#10b981" stroke-width="2"/><path d="M10 26L16 12l5 8 5-10" stroke="#047857" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
        <span class="ack-name">OpenStreetMap</span>
      </a>
      <a class="ack-card" href="https://www.wikidata.org/" target="_blank" rel="noopener noreferrer">
        <svg width="36" height="36" viewBox="0 0 36 36" fill="none"><rect x="5" y="7" width="3" height="22" fill="#dc2626"/><rect x="10" y="7" width="1.5" height="22" fill="#16a34a"/><rect x="13.5" y="7" width="3.5" height="22" fill="#16a34a"/><rect x="19" y="7" width="1.5" height="22" fill="#2563eb"/><rect x="22.5" y="7" width="2.5" height="22" fill="#dc2626"/><rect x="27" y="7" width="4" height="22" fill="#16a34a"/></svg>
        <span class="ack-name">Wikidata</span>
      </a>
    </div>
  </div>
  </div>

<div>
      <b style="color:#0f172a;" data-t="auth_lbl">Muallif / Tadqiqotchi:</b> <span style="color:#1e293b; font-weight:600;">Jamshidjon Kholdorov</span>
      <span style="margin:0 8px; color:#cbd5e1;">•</span>
      <span data-t="auth_role">Arxeometriya, Paleoiqlim va Agroekologiya (O‘quv-Amaliyot Loyihasi)</span>
    </div>
    <div style="font-size:12px; color:#64748b;" data-t="auth_note">UzPaC • Ochiq Ilmiy va O‘quv-Amaliyot Platformasi</div>
  </div>
</div>

<div id="sourcesView" style="display:none; max-width:1160px; margin:28px auto;">
  <div class="header" style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;">
    <div>
      <h1 data-t="src_page_t">Foydalanilgan Ochiq Ilmiy Ma’lumot Manbalari (Open Data Sources)</h1>
      <p data-t="src_page_d">Har bir manba kartochkasini bosing — batafsil ilmiy tavsif va rasmiy bazaga to‘g‘ridan-to‘g‘ri havola (Direct Link) ochiladi</p>
    </div>
    <div style="display:flex; gap:10px;">
      <button class="back-btn" onclick="showWelcome()" data-t="btn_home">← Bosh sahifa</button>
      <button class="hero-btn" style="padding:8px 16px; font-size:13px;" onclick="openAnalysis()" data-t="btn_to_an">Tahlil Platformasi →</button>
    </div>
  </div>
  <div class="card">
    <div class="src-grid" id="interactiveSrcGrid"></div>
  </div>
</div>

<div id="sourceSingleView" style="display:none; max-width:1040px; margin:28px auto;">
  <div class="header" style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;">
    <div>
      <span id="ssTag" style="display:inline-block; background:rgba(255,255,255,.18); padding:4px 10px; border-radius:12px; font-size:12px; font-weight:600; margin-bottom:6px;"></span>
      <h1 id="ssTitle" style="margin:0; font-size:22px;"></h1>
    </div>
    <div style="display:flex; gap:10px;">
      <button class="back-btn" onclick="openSourcesView()" data-t="btn_back_src">← Barcha manbalarga qaytish</button>
      <button class="hero-btn" style="padding:8px 16px; font-size:13px;" onclick="openAnalysis()" data-t="btn_to_an">Tahlil Platformasi →</button>
    </div>
  </div>
  <div class="card" style="padding:26px 28px;">
    <h3 style="margin:0 0 10px 0; font-size:16px; color:#0f172a;" data-t="ss_meth_t">Ilmiy Tavsif va Metodologiya</h3>
    <p id="ssDesc" style="margin:0 0 18px 0; font-size:14.5px; color:#334155; line-height:1.7;"></p>
    <div style="background:#f8fafc; border:1px solid #e2e8f0; border-left:5px solid #1d4ed8; border-radius:10px; padding:16px 18px; margin-bottom:20px;" id="ssRoleBox">
      <div style="font-size:12.5px; font-weight:700; color:#475569; margin-bottom:4px;" data-t="ss_role_t">UZPALEOCLIM TIZIMIDAGI VAZIFASI VA QO‘LLANILISHI</div>
      <div id="ssRole" style="font-size:14px; color:#0f172a; line-height:1.6;"></div>
    </div>
    <h3 style="margin:0 0 10px 0; font-size:15.5px; color:#0f172a;" data-t="ss_links_t">Rasmiy Ilmiy Arxiv va To‘g‘ridan-to‘g‘ri Havolalar (Direct Links)</h3>
    <div id="ssLinks" style="display:flex; flex-wrap:wrap; gap:12px;"></div>
  </div>
</div>

<div class="container" id="analysisView" style="display:none;">
  <div style="background:#fffbeb; border:1px solid #fde68a; border-left:5px solid #f59e0b; border-radius:10px; padding:12px 16px; margin-bottom:16px; font-size:13px; color:#78350f; display:flex; align-items:center; gap:10px;">
    <span style="font-size:18px;">🎓</span>
    <div><b data-t="notice_lbl">O‘quv-Amaliyot Loyihasi Eslatmasi:</b> <span data-t="notice_txt">Ushbu veb-platforma arxeometriya, paleoiqlim va agroekologiya yo‘nalishidagi o‘quv-amaliyot (ilmiy-tadqiqot mashg‘uloti) doirasida ishlab chiqilgan bo‘lib, ma’lumotlar bazasini yanada boyitish uchun taklif va mulohazalar ochiq.</span></div>
  </div>

  <div class="header" style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;">
    <div>
      <h1 data-t="an_title">UzPaC — Yagona Paleoiqlim, 4 Fasl va Agroekologiya Platformasi</h1>
      <p data-t="an_sub">Multi-Proxy (Speleotem + Tyan-Shan daraxt halqalari + Guliya muz o'zagi + Quyosh/Vulqon) • Top-3 ML Ansambl • ERA5-Land 4 Fasl • SoilGrids modelled soil properties &amp; GloFAS</p>
    </div>
    <button class="back-btn" onclick="showWelcome()" data-t="btn_welcome">← Tanishuv sahifasi</button>
  </div>

  <div class="card">
    <div class="grid">
      <div>
        <label data-t="lbl_preset">O'zbekiston yodgorligi (Preset)</label>
        <select id="preset" onchange="applyPreset()">
          __OPTIONS_HTML__
        </select>
      </div>
      <div>
        <label data-t="lbl_name">Joy nomi</label>
        <input id="siteName" value="" placeholder="Tanlangan obyekt nomi">
      </div>
      <div>
        <label data-t="lbl_lat">Kenglik (Lat °N)</label>
        <input id="lat" type="number" step="0.01" value="" placeholder="Kenglik">
      </div>
      <div>
        <label data-t="lbl_lon">Uzunlik (Lon °E)</label>
        <input id="lon" type="number" step="0.01" value="" placeholder="Uzunlik">
      </div>
      <div class="calendar-period-field">
        <label data-t="lbl_start" for="start">Boshlanish yili</label>
        <div class="calendar-year-controls">
          <input id="start" type="number" min="1" max="200001" step="1" required placeholder="Yil" aria-label="Boshlanish yili">
          <select id="startEra" aria-label="Start era"><option value="BCE">BCE</option><option value="CE" selected>CE</option></select>
        </div>
      </div>
      <div class="calendar-period-field">
        <label data-t="lbl_end" for="end">Tugash yili</label>
        <div class="calendar-year-controls">
          <input id="end" type="number" min="1" max="200001" step="1" required placeholder="Yil" aria-label="Tugash yili">
          <select id="endEra" aria-label="End era"><option value="BCE">BCE</option><option value="CE" selected>CE</option></select>
        </div>
      </div>
      <div style="grid-column:1 / -1;font-size:11px;color:#64748b;" data-t="calendar_period_hint">BCE va CE alohida tanlanadi. 1 BCE dan keyin 1 CE keladi; 0-yil mavjud emas.</div>
      <div>
        <label data-t="lbl_step">Qadam (yil)</label>
        <input id="step" type="number" value="10" min="1">
      </div>
      <div>
        <button onclick="runAll()" id="runBtn" data-t="btn_run">Barchasini Hisoblash</button>

<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
      </div>
    </div>
    <details id="uzpaleoclim-map-details" open style="margin:18px 0 0;background:#ffffff;border:1px solid #e2e8f0;border-radius:14px;box-shadow:0 4px 18px rgba(15,23,42,0.07);overflow:hidden;">
      <summary style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;padding:14px 18px;cursor:pointer;list-style-position:inside;font-weight:700;color:#0f172a;background:#f8fafc;">
        <span data-t="map_title">Yodgorliklar xaritasi</span>
        <span data-t="map_toggle_hint" style="font-size:12px;font-weight:500;color:#64748b;">Yashirish yoki ko‘rsatish</span>
      </summary>
      <div id="uzpaleoclim-map-card" style="width:100%;box-sizing:border-box;padding:16px 18px;font-family:system-ui,-apple-system,sans-serif;">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px;">
          <span id="map-count-badge" style="font-size:11px;background:#e0f2fe;color:#0369a1;padding:3px 8px;border-radius:999px;font-weight:600;">Yuklanmoqda...</span>
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
            <span id="map-selected-label" style="font-size:12px;color:#334155;font-weight:600;">Markerni bosing</span>
            <button type="button" id="map-fit-all-btn" style="width:auto;padding:5px 11px;border-radius:8px;border:1px solid #cbd5e1;background:#f8fafc;color:#0f172a;font-size:12px;font-weight:600;cursor:pointer;">Barchasini ko‘rish</button>
          </div>
        </div>
        <div id="uzpaleoclim-leaflet-map" style="display:block;height:430px;width:100%;min-height:430px;border-radius:10px;border:1px solid #cbd5e1;background:#e2e8f0;position:relative;z-index:1;"></div>
      </div>
    </details>
<script>
(function() {
  let mapInstance = null;
  let allBounds = null;

  function syncMapSize() {
    if (!mapInstance) return;
    mapInstance.invalidateSize({ pan: false, debounceMoveend: true });
  }
  window.uzpInvalidateMainMap = syncMapSize;

  function fillFormFromSite(s) {
    const nameEl = document.getElementById("siteName");
    const latEl = document.getElementById("lat");
    const lonEl = document.getElementById("lon");
    if (nameEl) nameEl.value = s.name;
    if (latEl) latEl.value = s.lat;
    if (lonEl) lonEl.value = s.lon;
    const lbl = document.getElementById("map-selected-label");
    if (lbl) lbl.textContent = s.name + " (" + s.lat + ", " + s.lon + ")";
  }

  function initInteractiveMap() {
    const el = document.getElementById("uzpaleoclim-leaflet-map");
    if (!el || typeof L === "undefined") return;

    if (!mapInstance) {
      const osm = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 18,
        attribution: "&copy; OpenStreetMap"
      });
      const carto = L.tileLayer("https://a.basemaps.cartocdn.com/light_all/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: "&copy; CARTO"
      });
      const sat = L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", {
        maxZoom: 18,
        attribution: "&copy; Esri"
      });

      mapInstance = L.map("uzpaleoclim-leaflet-map", {
        center: [40.5, 67.5],
        zoom: 5,
        layers: [osm]
      });

      L.control.layers({
        "OpenStreetMap": osm,
        "Yengil xarita (CARTO)": carto,
        "Sun'iy yo'ldosh": sat
      }).addTo(mapInstance);

      const group = L.featureGroup().addTo(mapInstance);
      const markerMap = {};
      const popupSafe = value => String(value ?? "").replace(/[&<>"]/g, c =>
        ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"})[c]
      );

      fetch("/api/site_registry")
        .then(r => r.json())
        .then(data => {
          const validSites = (data.sites || []).filter(s => {
            const lat = Number(s.lat);
            const lon = Number(s.lon);
            return !Number.isNaN(lat) && !Number.isNaN(lon) &&
                   lat >= 34.0 && lat <= 48.0 && lon >= 54.0 && lon <= 82.0;
          }).map(s => ({
            ...s,
            lat: Number(s.lat),
            lon: Number(s.lon)
          }));

          const badge = document.getElementById("map-count-badge");
          if (badge) badge.textContent = validSites.length + " ta yodgorlik";

          validSites.forEach(s => {
            // Legacy S1/S2/S3 fields had no traceable scientific definition or provenance.
            // Keep archaeological-site markers neutral until a validated anomaly layer is supplied.
            const color = "#2563eb";
            const marker = L.circleMarker([s.lat, s.lon], {
              radius: 5.5,
              fillColor: color,
              color: "#ffffff",
              weight: 1.3,
              opacity: 1,
              fillOpacity: 0.9
            });
            const anomHtml = "<div style='margin-top:4px;font-size:11px;color:#92400e;'>Legacy S1/S2/S3 anomaliya qatlamlari ilmiy manbasi va formulasi tasdiqlanmagani uchun o‘chirilgan.</div>";
            const geographyStatus = popupSafe(s.geography?.status || "unassigned");
            const candidateLabels = (s.geography?.candidate_regions || [])
              .map(r => regionLabel(r.region_id) + " (" + r.level + "; " +
                (currentLang === "en" ? "candidate only" : "faqat nomzod") + ")")
              .join(", ");
            const citation = popupSafe(s.geography?.source?.reference || "No verifiable citation");
            marker.bindPopup(
              "<div style='min-width:180px;font-family:system-ui,sans-serif;'>" +
              "<div style='font-weight:700;font-size:13px;color:#0f172a;'>" + popupSafe(s.name) + "</div>" +
              "<div style='font-size:11px;color:#64748b;'>ID: " + popupSafe(s.site_id) + " (legacy " +
                popupSafe(s.legacy_master_site_id) + ")</div>" +
              "<div style='font-size:12px;color:#475569;margin-top:2px;'>Lat: <b>" + s.lat + "</b>, Lon: <b>" + s.lon + "</b></div>" +
              "<div style='font-size:11px;color:#475569;margin-top:3px;'>Region status: " + geographyStatus + "</div>" +
              "<div style='font-size:11px;color:#475569;margin-top:3px;'>Candidates: " + popupSafe(candidateLabels || "none") + "</div>" +
              "<div style='font-size:11px;color:#64748b;margin-top:3px;'>Source: " + citation + "</div>" +
              "<div style='font-size:11px;color:#64748b;margin-top:3px;'>Occupation chronology: " +
                (s.occupation_chronology?.status || "unresolved") + "</div>" +
              anomHtml +
              "</div>"
            );
            marker.on("click", () => fillFormFromSite(s));
            marker.addTo(group);
            markerMap[s.site_id] = marker;
            if (!markerMap[s.name]) markerMap[s.name] = marker;
          });

          if (validSites.length > 0) {
            allBounds = group.getBounds().pad(0.08);
            // Keep the initial view at Central Asia scale; fit all site markers only on request.
            mapInstance.setView([40.5, 67.5], 5);
            syncMapSize();
          }

          const fitBtn = document.getElementById("map-fit-all-btn");
          if (fitBtn && allBounds) {
            fitBtn.onclick = () => {
              syncMapSize();
              mapInstance.fitBounds(allBounds);
            };
          }

          const presetEl = document.getElementById("presetSelect") || document.querySelector("select");
          if (presetEl) {
            presetEl.addEventListener("change", () => {
              const chosen = (presetEl.options[presetEl.selectedIndex]?.text || "").split("(")[0].trim();
              const m = markerMap[presetEl.value] || markerMap[chosen];
              if (m) {
                syncMapSize();
                mapInstance.setView(m.getLatLng(), 10);
                m.openPopup();
              }
            });
          }
        })
        .catch(err => {
          const badge = document.getElementById("map-count-badge");
          if (badge) badge.textContent = "Yuklashda xato";
          console.error(err);
        });
    }

    [100, 350, 800, 1500].forEach(ms => setTimeout(syncMapSize, ms));
  }

  const mapDetails = document.getElementById("uzpaleoclim-map-details");
  if (mapDetails) {
    mapDetails.addEventListener("toggle", () => {
      if (mapDetails.open) [80, 250, 600].forEach(ms => setTimeout(syncMapSize, ms));
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initInteractiveMap);
  } else {
    initInteractiveMap();
  }
  window.addEventListener("load", initInteractiveMap);
  window.addEventListener("resize", syncMapSize);
  document.addEventListener("scroll", syncMapSize, { passive: true });
})();
</script>
  </div>

  <section id="historicalClimateCard" class="card" style="border:1px solid #99b4d8;">
    <h3 style="margin:0 0 6px;color:#0f172a;">Tarixiy iqlim va anomaliyalar — ERA5</h3>
    <p style="margin:0 0 12px;color:#64748b;font-size:12.5px;">1950-yildan mavjud reanalysis ma'lumotlari. Stansiya kuzatuvi yoki qadimgi paleoiqlim rekonstruksiyasi emas. Bazaviy davr har bir kalendar oy uchun alohida hisoblanadi.</p>
    <div class="historical-year-grid" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px;">
      <label>Yil boshidan <input id="histStartYear" type="number" min="1950" max="2026" value="1950"></label>
      <label>Yil oxirigacha <input id="histEndYear" type="number" min="1950" max="2026" value="2025"></label>
      <label>Bazaviy davr boshi <input id="histBaselineStart" type="number" min="1950" max="2026" value="1991"></label>
      <label>Bazaviy davr oxiri <input id="histBaselineEnd" type="number" min="1950" max="2026" value="2020"></label>
      <button type="button" id="historicalClimateRun" onclick="runHistoricalClimateAnomalies()">Tarixiy anomaliyalarni hisoblash</button>
    </div>
    <div id="historicalClimateStatus" role="status" style="margin-top:10px;font-size:12.5px;color:#475569;"></div>
    <div id="historicalClimateSummary" style="margin-top:12px;"></div>
    <div id="historicalClimateMap" style="height:260px;margin-top:12px;border:1px solid #e2e8f0;border-radius:10px;"></div>
    <div id="historicalClimateChart" style="margin-top:14px;overflow-x:auto;"></div>
    <div id="historicalClimateSeasonal" style="margin-top:14px;overflow-x:auto;"></div>
    <div id="historicalClimateMonthly" style="margin-top:14px;overflow-x:auto;"></div>
    <div id="historicalClimateTable" style="margin-top:14px;overflow-x:auto;"></div>
    <div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px;">
      <button type="button" id="historicalClimateCsv" disabled style="width:auto;background:#0f766e;" onclick="downloadHistoricalClimateCsv()">CSV eksport</button>
    </div>
    <p style="margin:10px 0 0;color:#64748b;font-size:11px;">SPI/SPEI bu versiyada hisoblanmaydi. G‘or proksilari va daraxt halqalari instrumental qatorga faqat alohida kalibrlash hamda mustaqil validatsiyadan so‘ng bog‘lanadi.</p>
  </section>
  <script>
  let historicalClimateLastQuery = null;
  let historicalClimateMap = null;
  function friendlyServiceError(error, english) {
    const message = String(error && (error.message || error) || "");
    if (/HTTP\s*(502|503|504)|502|503|504|Open-Meteo|Failed to fetch|NetworkError|Load failed|timed? out|ECONN/i.test(message)) {
      return english
        ? "The data service is temporarily unavailable. Please try again later."
        : "Ma’lumot xizmati vaqtincha ishlamayapti. Birozdan so‘ng qayta urinib ko‘ring.";
    }
    return message || (english ? "The request could not be completed." : "So‘rovni bajarib bo‘lmadi.");
  }
  async function runHistoricalClimateAnomalies() {
    const status = document.getElementById("historicalClimateStatus");
    const button = document.getElementById("historicalClimateRun");
    const lat = document.getElementById("lat")?.value;
    const lon = document.getElementById("lon")?.value;
    const name = document.getElementById("siteName")?.value || "Tanlangan yodgorlik";
    if (!lat || !lon) { status.textContent = "Avval xarita yoki ro‘yxatdan yodgorlikni tanlang."; return; }
    const readYear = (id, label) => {
      const raw = document.getElementById(id)?.value?.trim() || "";
      const year = Number(raw);
      if (!raw || !Number.isSafeInteger(year)) throw new Error(label + " butun kalendar yili bo‘lishi kerak.");
      return year;
    };
    let startYear, endYear, baselineStart, baselineEnd;
    try {
      startYear = readYear("histStartYear", "Boshlanish yili");
      endYear = readYear("histEndYear", "Tugash yili");
      baselineStart = readYear("histBaselineStart", "Bazaviy davr boshi");
      baselineEnd = readYear("histBaselineEnd", "Bazaviy davr oxiri");
      const currentYear = new Date().getFullYear();
      if (startYear < 1950 || endYear < 1950 || baselineStart < 1950 || baselineEnd < 1950) {
        throw new Error("ERA5 reanalysis qatori 1950-yildan boshlanadi. 1950-yilgacha bo‘lgan davr uchun bu bo‘lim hisoblamaydi; qadimgi proksi dalillari alohida ko‘rsatiladi va °C/mm ga aylantirilmaydi.");
      }
      if ([startYear, endYear, baselineStart, baselineEnd].some(year => year > currentYear)) {
        throw new Error("Yil joriy kalendar yilidan katta bo‘lishi mumkin emas.");
      }
      if (startYear > endYear || baselineStart > baselineEnd || baselineStart < startYear || baselineEnd > endYear) {
        throw new Error("Bazaviy davr tanlangan ERA5 davri ichida to‘liq joylashishi va yil oralig‘i to‘g‘ri bo‘lishi kerak.");
      }
      if (endYear - startYear > 100) throw new Error("Bir so‘rovda ko‘pi bilan 101 yillik ERA5 qatori olinadi.");
    } catch (error) {
      status.textContent = "Hisoblash bajarilmadi: " + friendlyServiceError(error, false);
      button.disabled = false;
      return;
    }
    const query = new URLSearchParams({
      latitude: lat, longitude: lon, location_name: name,
      start_year: String(startYear), end_year: String(endYear),
      baseline_start: String(baselineStart), baseline_end: String(baselineEnd)
    });
    button.disabled = true; status.textContent = "ERA5 tarixiy qatori olinmoqda va tekshirilmoqda...";
    try {
      const response = await fetch("/api/historical_climate_anomalies?" + query.toString(), {cache:"no-store"});
      const data = await response.json();
      if (!response.ok) throw new Error(data.message || data.error || ("HTTP " + response.status));
      historicalClimateLastQuery = query;
      const annual = data.annual || [];
      const esc = value => String(value ?? "—").replace(/[&<>"']/g, ch => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[ch]);
      const fmt = value => Number.isFinite(value) ? value.toFixed(2) : "—";
      document.getElementById("historicalClimateSummary").innerHTML =
        "<b>" + esc(data.location.name) + "</b> · " + esc(data.source.model) +
        " · " + esc(data.requested_period.start_year) + "–" + esc(data.requested_period.end_year) +
        " · bazaviy davr " + esc(data.baseline_period.start_year) + "–" + esc(data.baseline_period.end_year) +
        "<div style='font-size:11px;color:#64748b;margin-top:4px;'>" + esc(data.status) +
        " · To‘liq kunlik yozuvlar: " + esc(data.daily_complete_records) +
        " · Manba: Copernicus ERA5 / Open-Meteo Historical API</div>";
      const maxAbs = Math.max(1, ...annual.map(r => Math.abs(r.temperature_anomaly_c || 0)));
      const width = Math.max(680, annual.length * 8);
      const points = annual.map((r,i) => {
        const x = 35 + i * (width - 70) / Math.max(1, annual.length - 1);
        const y = 105 - (r.temperature_anomaly_c / maxAbs) * 80;
        return x.toFixed(1) + "," + y.toFixed(1);
      }).join(" ");
      document.getElementById("historicalClimateChart").innerHTML =
        "<div style='font-weight:700;font-size:13px;margin-bottom:6px;'>Yillik harorat anomaliyasi (°C)</div>" +
        "<svg viewBox='0 0 " + width + " 130' role='img' aria-label='Yillik harorat anomaliyasi grafigi' style='width:100%;min-width:680px;height:170px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;'>" +
        "<line x1='25' y1='105' x2='" + (width-20) + "' y2='105' stroke='#64748b' stroke-dasharray='4 4'/>" +
        "<polyline fill='none' stroke='#2563eb' stroke-width='2' points='" + points + "'/>" +
        "<text x='8' y='16' font-size='10' fill='#475569'>+" + fmt(maxAbs) + "</text><text x='8' y='124' font-size='10' fill='#475569'>−" + fmt(maxAbs) + "</text></svg>";
      const rows = annual.map(r => "<tr><td>"+esc(r.year)+"</td><td>"+fmt(r.temperature_mean_c)+"</td><td>"+fmt(r.temperature_anomaly_c)+"</td><td>"+fmt(r.precipitation_sum_mm)+"</td><td>"+fmt(r.precipitation_anomaly_mm)+"</td><td>"+fmt(r.precipitation_anomaly_percent)+"</td></tr>").join("");
      const seasonalRows = (data.seasonal || []).map(r => "<tr><td>"+esc(r.season_year)+"</td><td>"+esc(r.season)+"</td><td>"+fmt(r.temperature_anomaly_c)+"</td><td>"+fmt(r.precipitation_anomaly_mm)+"</td><td>"+fmt(r.precipitation_anomaly_percent)+"</td></tr>").join("");
      document.getElementById("historicalClimateSeasonal").innerHTML =
        "<b style='font-size:13px;'>Mavsumiy anomaliyalar</b><table style='min-width:560px;width:100%;border-collapse:collapse;font-size:12px;'><thead><tr>" +
        ["Yil","Fasl","T anomaliya °C","Yog‘in anomaliya mm","Yog‘in anomaliya %"].map(x=>"<th style='padding:7px;border:1px solid #dbe3ee;background:#eff6ff;'>"+x+"</th>").join("") +
        "</tr></thead><tbody>"+seasonalRows+"</tbody></table>";
      const monthlyRows = (data.monthly || []).slice(-36).map(r => "<tr><td>"+esc(r.year)+"</td><td>"+esc(r.month)+"</td><td>"+fmt(r.temperature_anomaly_c)+"</td><td>"+fmt(r.precipitation_anomaly_mm)+"</td></tr>").join("");
      document.getElementById("historicalClimateMonthly").innerHTML =
        "<b style='font-size:13px;'>Oylik anomaliyalar (oxirgi 36 oy)</b><table style='min-width:430px;width:100%;border-collapse:collapse;font-size:12px;'><thead><tr>" +
        ["Yil","Oy","T anomaliya °C","Yog‘in anomaliya mm"].map(x=>"<th style='padding:7px;border:1px solid #dbe3ee;background:#eff6ff;'>"+x+"</th>").join("") +
        "</tr></thead><tbody>"+monthlyRows+"</tbody></table>";
      document.getElementById("historicalClimateTable").innerHTML =
        "<table style='min-width:760px;width:100%;border-collapse:collapse;font-size:12px;'><thead><tr>" +
        ["Yil","T o‘rtacha °C","T anomaliya °C","Yog‘in mm","Yog‘in anomaliya mm","Yog‘in anomaliya %"].map(x=>"<th style='padding:7px;border:1px solid #dbe3ee;background:#eff6ff;'>"+x+"</th>").join("") +
        "</tr></thead><tbody>"+rows+"</tbody></table>";
      document.getElementById("historicalClimateCsv").disabled = annual.length === 0;
      status.textContent = "Hisoblash tugadi. Oylik qatorlar: " + data.monthly.length + "; to‘liq yillik qatorlar: " + annual.length + ". SPI/SPEI va paleoiqlim transferi bloklangan.";
      if (typeof L !== "undefined") {
        if (historicalClimateMap) historicalClimateMap.remove();
        historicalClimateMap = L.map("historicalClimateMap").setView([data.location.latitude,data.location.longitude],7);
        L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",{maxZoom:18,attribution:"© OpenStreetMap"}).addTo(historicalClimateMap);
        L.circleMarker([data.location.latitude,data.location.longitude],{radius:8,color:"#1d4ed8",fillOpacity:.75}).addTo(historicalClimateMap)
          .bindPopup(esc(data.location.name)+"<br>ERA5-Land grid point").openPopup();
        setTimeout(()=>historicalClimateMap.invalidateSize(),150);
      }
    } catch (error) {
      status.textContent = "Hisoblash bajarilmadi: " + (error.message || String(error));
      document.getElementById("historicalClimateCsv").disabled = true;
    } finally { button.disabled = false; }
  }
  function downloadHistoricalClimateCsv() {
    if (!historicalClimateLastQuery) return;
    window.location.href = "/api/historical_climate_anomalies.csv?" + historicalClimateLastQuery.toString();
  }
  </script>
  <div id="analysisErrorBox" role="alert" style="display:none; margin:14px 0; background:#fff7ed; border:1px solid #fdba74; border-left:4px solid #ea580c; border-radius:10px; padding:12px 14px; color:#9a3412; font-size:13px;"></div>
  <div id="calculationReadinessPanel" class="card" style="display:none; margin:14px 0; white-space:pre-wrap; overflow-wrap:anywhere;"></div>
  <div id="speleothemProxyExportControls" class="card" style="margin:14px 0;">
    <h3 style="margin-top:0;">G‘or izotop proksilari / Speleothem isotope proxies</h3>
    <p style="font-size:12px;color:#64748b;">Mustaqil tavsifiy tahlil: har bir g‘or yadrosi va δ¹⁸O / δ¹³C qatori alohida ko‘rsatiladi. Faqat yuqorida tanlangan davr ichidagi manba kuzatuvlari olinadi. Qiymatlar harorat yoki yog‘in mm ga aylantirilmaydi; instrumental transfer-kalibrlash alohida bosqich.</p>
    <p style="font-size:12px;color:#64748b;margin:12px 0;">Bu bo‘lim yuqoridagi asosiy tahlil oynasida tanlangan boshlanish va tugash yillaridan foydalanadi. Alohida yoki yashirin davr qo‘llanmaydi.</p>
    <div style="display:flex;gap:8px;flex-wrap:wrap;">
      <button type="button" id="speleothemAnalyzeBtn" onclick="analyzeSpeleothemProxyEvidence()">Proksi qatorlarini tahlil qilish</button>
      <button type="button" id="speleothemProxyExportBtn" onclick="downloadSpeleothemProxyEvidence()">CSV yuklab olish</button>
    </div>
    <div id="speleothemProxySummary" aria-live="polite" style="font-size:12px;margin-top:12px;overflow-x:auto;">Tahlil yuklanmoqda…</div>
    <div id="speleothemProxyExportStatus" style="font-size:12px;color:#64748b;margin-top:8px;"></div>
  </div>
  <div id="exploratoryControls" class="card" style="margin:14px 0;">
    <h3 style="margin-top:0;">Exploratory hisoblash / EXPLORATORY ONLY</h3>
    <p style="font-size:12px;color:#64748b;">Faqat formula registrida ALLOW_LABELLED ruxsati va runtime allowlist mavjud bo‘lsa bajariladi. Manba metama’lumotlari foydalanuvchi tomonidan deklaratsiya qilinadi, mustaqil tekshirilmaydi.</p>
    <div class="grid">
      <div><label for="exploratoryFormulaId">Formula ID</label><input id="exploratoryFormulaId" value="ISO-006"></div>
      <div><label for="exploratoryOptIn">Explicit opt-in</label><label style="display:flex;gap:8px;align-items:center;"><input id="exploratoryOptIn" type="checkbox" style="width:auto;"> EXPLORATORY deb belgilashga roziman</label></div>
    </div>
    <label for="exploratoryRequestJson">Inputs, parameters va source_metadata (JSON)</label>
    <textarea id="exploratoryRequestJson" rows="7" style="width:100%;font-family:monospace;font-size:12px;" placeholder='{"inputs":{},"parameters":{},"source_metadata":{"source_id":"...","source_reference":"DOI or URL","source_version":"...","retrieval_date_utc":"YYYY-MM-DD","units":"...","temporal_support":"...","spatial_support":"..."}}'></textarea>
    <button type="button" onclick="runExploratoryCalculation()" style="margin-top:8px;">Eksperimental hisoblashni bajarish</button>
  </div>
  <div id="outputArea" style="display:none;">
    <div class="card">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px;">
        <h3 id="resTitle" style="margin:0; font-size:16px;"></h3>
        <div id="downloadLinks"></div>
      </div>
      <div class="kpi-row" id="kpiRow"></div>
      <div class="charts">
        <div class="chart-box">
          <div class="chart-title" data-t="ch1_t">1. Havo T (°C) va Real his qilinadigan T (°C)</div>
          <svg id="tempChart" viewBox="0 0 420 185" width="100%"></svg>
        </div>
        <div class="chart-box">
          <div class="chart-title" data-t="ch2_t">2. Yog'ingarchilik (mm) va Daryo oqimi (m³/s)</div>
          <svg id="precipChart" viewBox="0 0 420 185" width="100%"></svg>
        </div>
        <div class="chart-box">
          <div class="chart-title" data-t="ch3_t">3. Fasllar: Yoz Max (°C) va Qish Min (°C)</div>
          <svg id="seasonChart" viewBox="0 0 420 185" width="100%"></svg>
        </div>
      </div>
      <div class="tabs">
        <button class="tab-btn active" id="btnTab1" onclick="switchTab(1)" data-t="tab1">Top-3 ML Ansambl va Agroekologiya</button>
        <button class="tab-btn" id="btnTab2" onclick="switchTab(2)" data-t="tab2">4 Fasl: T_min / T_o'rt / T_max</button>
        <button class="tab-btn" id="btnTab3" onclick="switchTab(3)" data-t="tab3">Ikkala jadvalni birga ko'rish</button>
      </div>
      <div id="tab1Wrap" style="overflow-x:auto;">
        <table>
          <thead>
            <tr>
              <th data-t="th_yr">Yil (CE)</th><th>RF T</th><th>GBR T</th><th>GPR T</th>
              <th data-t="th_ens">Ansambl T (±σ)</th><th data-t="th_feels">Real his qil. T</th>
              <th data-t="th_p">Yog'in (mm)</th><th data-t="th_q">Daryo Q</th><th data-t="th_crop">Eng mos ekin</th>
            </tr>
          </thead>
          <tbody id="mlTable"></tbody>
        </table>
      </div>
      <div id="tab2Wrap" style="overflow-x:auto; display:none; margin-top:14px;">
        <table>
          <thead>
            <tr>
              <th data-t="th_yr">Yil (CE)</th>
              <th data-t="th_w">Qish (Min / O'rt / Max)</th>
              <th data-t="th_sp">Bahor (Min / O'rt / Max)</th>
              <th data-t="th_su">Yoz (Min / O'rt / Max)</th>
              <th data-t="th_au">Kuz (Min / O'rt / Max)</th>
            </tr>
          </thead>
          <tbody id="seasonTable"></tbody>
        </table>
      </div>
    </div>
  </div>

    <div class="card" id="anomalyDetectorCard" style="border-top:4px solid #dc2626;">
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:8px;">
      <h3 style="margin:0; font-size:16px; color:#0f172a;" data-t="anom_title">Alohida Iqlimiy va Gidrologik Anomaliyalar (Anomaly Detection)</h3>
      <span style="font-size:12px; background:#fee2e2; color:#991b1b; padding:3px 10px; border-radius:12px; font-weight:600;" data-t="anom_badge">Extremes &amp; Outliers</span>
    </div>
    <p style="margin:0 0 12px 0; font-size:12.5px; color:#475569;" data-t="anom_desc">
      Tanlangan yillar oralig‘ida kutilmagan sovuq qish, anomal issiq yoz, yog‘in yoki daryo oqimining keskin og‘ishi hamda ML noaniqligi yuqori bo‘lgan yillarni avtomatik ajratib ko‘rsatadi:
    </p>
    <div class="uzp-anomaly-actions">
      <button type="button" onclick="runAnomalyDetectionNow()" data-t="anom_run">Anomaliyalarni aniqlash</button>
      <span id="anomalyRunStatus" role="status" aria-live="polite"></span>
    </div>
    <div id="anomalyListBox" style="display:grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap:10px;">
      <div style="font-size:12.5px; color:#64748b; font-style:italic;" data-t="anom_wait">Tahlil bajarilgach anomaliyalar avtomatik aniqlanadi.</div>
    </div>
  </div>

  <div class="card" id="aiArticleBotCard" style="border-top:4px solid #1d4ed8;">
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:8px;">
      <h3 style="margin:0; font-size:16px; color:#0f172a;">Mahalliy avtomatik tahlil va ilmiy maqolalar</h3>
      <span style="font-size:12px; background:#dbeafe; color:#1e40af; padding:3px 10px; border-radius:12px; font-weight:600;">Local statistics + OpenAlex search</span>
    </div>
    <p style="margin:0 0 12px 0; font-size:12.5px; color:#475569;">
      Tanlangan natijalar bo‘yicha mahalliy, deterministik statistik sharh va ilmiy adabiyot qidiruvi. Bu bo‘lim hozircha generativ LLM emas; pullik AI API ishlatilmaydi.
    </p>
    <div style="display:grid; grid-template-columns: 2fr 1fr auto; gap:10px; align-items:end; margin-bottom:12px;">
      <div>
        <label>Savol yoki qo‘shimcha kalit so‘z (ixtiyoriy)</label>
        <input id="botQueryInput" placeholder="Masalan: ceramics, irrigation, pollen, Fergana, Sogd...">
      </div>
      <div>
        <label>Mavzu yo‘nalishi</label>
        <select id="botTopicSelect">
          <option value="archaeology paleoclimate">Arxeologiya va Paleoiqlim</option>
          <option value="archaeobotany agriculture irrigation">Arxeobotanika, Dehqonchilik va Sug‘orish</option>
          <option value="geoarchaeology paleohydrology">Geoarxeologiya va Gidrologiya</option>
        </select>
      </div>
      <div>
        <button type="button" onclick="runFreeAiBot()" id="botRunBtn" style="width:auto; background:#1d4ed8; padding:10px 18px;">Tahlil va Maqolalar</button>
      </div>
    </div>
    <div id="botOutputBox" style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:10px; padding:14px 16px; font-size:13px; color:#1e293b; line-height:1.6;">
      <em>Tahlil natijasi chiqqach, ushbu tugmani bosing yoki avtomatik tahlil va maqolalar ro‘yxatini ko‘ring.</em>
    </div>
  </div>

<div class="card" id="scientificStatusAuditCard" style="border-top:4px solid #0f766e;">
    <h3 style="margin:0 0 6px;font-size:16px;">Ilmiy holat auditi — datasetlar, formulalar va hisoblashlar</h3>
    <p style="margin:0 0 12px;color:#475569;font-size:12.5px;">Barcha reyestr yozuvlarini ochiq ko‘rsatadi. Hisoblash diagnostikasi bloklanmaydi; ilmiy jihatdan tasdiqlanmagan natijalar alohida belgilanadi. Bu panel paleoiqlim rekonstruksiyasiga avtomatik ruxsat bermaydi.</p>
    <button type="button" id="scientificStatusAuditBtn" onclick="runScientificStatusAudit()" style="width:auto;background:#0f766e;">Ilmiy holatni tekshirish</button>
    <div id="scientificStatusAuditArea" style="display:none;margin-top:12px;">
      <p id="scientificStatusAuditSummary" role="status" style="font-size:13px;font-weight:600;"></p>
      <details><summary><b>Datasetlar — manba, sifat, davr va hududiy bog‘liqlik</b></summary><div id="scientificDatasetAuditTable" style="overflow-x:auto;margin-top:8px;"></div></details>
      <details><summary><b>48 ta formula — ilmiy maqom va cheklovlar</b></summary><div id="scientificFormulaAuditTable" style="overflow-x:auto;margin-top:8px;"></div></details>
      <details><summary><b>Runtime implementatsiyalar</b></summary><div id="scientificRuntimeAuditTable" style="overflow-x:auto;margin-top:8px;"></div></details>
      <details><summary><b>ML training matrix</b></summary><pre id="scientificMLAudit" style="white-space:pre-wrap;overflow-wrap:anywhere;"></pre></details>
      <details><summary><b>Bayesian / xronologik noaniqlik</b></summary><pre id="scientificBayesianAudit" style="white-space:pre-wrap;overflow-wrap:anywhere;"></pre></details>
      <details><summary><b>Fayl darajasidagi to‘liq audit</b></summary><div id="scientificFileAuditTable" style="overflow-x:auto;margin-top:8px;"></div></details>
      <details><summary><b>Manba guruhlari va Phase-1 audit tafsilotlari</b></summary><pre id="scientificPhase1AuditDetails" style="white-space:pre-wrap;overflow-wrap:anywhere;"></pre></details>
      <p id="scientificAuditInterpretation" style="font-size:12px;color:#64748b;line-height:1.5;"></p>
    </div>
  </div>

<div class="card">
    <h3 style="margin:0 0 6px 0; font-size:16px;" data-t="cmp_t">Vohalararo Qiyosiy Tahlil (Barcha yodgorliklar ro'yxati va barcha aspektlar bo'yicha)</h3>
    <p style="margin:0 0 12px 0; font-size:12.5px; color:#475569;" data-t="cmp_d">Milliy geografik reyestrdagi barcha voha, vodiy va tarixiy hududlar bo‘yicha manbalar, yodgorlik nomzodlari, proksi qamrovi, gidrologiya va vaqt oralig‘i dalillarini ko‘rsatadi. Farg‘ona va Choch–Iloq alohida misollar, yagona yoki majburiy tanlov emas. Tasdiqlanmagan chegaralar taxmin qilinmaydi.</p>
    <p role="note" style="margin:0 0 10px;color:#64748b;font-size:12px;">Taqqoslash uchun davrni shu yerda belgilang. Tanlangan BCE/CE oralig‘i asosiy tahlil davri bilan sinxronlanadi.</p>
    <div class="oasis-period-selector" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:10px;align-items:end;margin:0 0 14px;padding:12px 14px;border:1px solid #bfdbfe;border-radius:10px;background:#eff6ff;">
      <div><label for="cmpClimateStart">Davr boshlanishi / Period start</label><div class="calendar-year-controls"><input id="cmpClimateStart" type="number" min="1" step="1" placeholder="Yil / Year" onchange="syncOasisPeriodToMain()"><select id="cmpClimateStartEra" aria-label="Start era" onchange="syncOasisPeriodToMain()"><option value="BCE">BCE</option><option value="CE">CE</option></select></div></div>
      <div><label for="cmpClimateEnd">Davr tugashi / Period end</label><div class="calendar-year-controls"><input id="cmpClimateEnd" type="number" min="1" step="1" placeholder="Yil / Year" onchange="syncOasisPeriodToMain()"><select id="cmpClimateEndEra" aria-label="End era" onchange="syncOasisPeriodToMain()"><option value="BCE">BCE</option><option value="CE">CE</option></select></div></div>
      <div><small id="cmpClimatePeriodStatus" role="status" style="display:block;color:#1e40af;font-size:12px;">Davr asosiy hisoblash bilan sinxronlanadi / Synced with site analysis period.</small></div>
    </div>
    <div style="display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:10px; align-items:end; margin-bottom:12px;">
      <div>
        <label data-t="lbl_cmpregion">Vohani yoki tarixiy hududni tanlang</label>
        <select id="cmpRegionFilter" aria-label="Filter sites by region" onchange="renderCompareSiteOptions()"></select>
      </div>
      <div>
        <label data-t="lbl_regionmode">Hudud dalili</label>
        <select id="cmpRegionMode" onchange="renderCompareSiteOptions()">
          <option value="candidate" data-t="region_candidate">Nomzod (tasdiq emas)</option>
          <option value="confirmed" data-t="region_confirmed">Faqat tasdiqlangan</option>
        </select>
      </div>
      <div>
        <label data-t="lbl_cmpsel">Yodgorlikni tanlang (To'liq ro'yxat)</label>
        <select id="cmpSiteSelect" onchange="renderSiteClassificationDetails()">__OPTIONS_HTML__</select>
      </div>
      <div><button type="button" onclick="addSiteToCompare()" style="background:#334155;" data-t="btn_add">+ Ro'yxatga qo'shish</button></div>
      <div><button type="button" onclick="runCompare()" id="cmpBtn" style="background:#0f766e;" data-t="btn_cmp">Tanlanganlarni Solishtirish</button></div>
    </div>
    <div class="site-classification-card" style="margin:0 0 12px;padding:10px 12px;border:1px solid #e2e8f0;border-radius:9px;background:#f8fafc;">
      <p id="siteClassificationDetails" style="margin:0;color:#475569;font-size:12px;"></p>
    </div>
    <div style="display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:10px; align-items:end; margin:10px 0;">
      <div>
        <label for="cmpOccupationConvention" data-t="lbl_occ_convention">Occupation date convention (separate from climate CE range)</label>
        <select id="cmpOccupationConvention" onchange="renderCompareSiteOptions()">
          <option value="">—</option>
          <option value="BCE">BCE</option>
          <option value="CE">CE</option>
          <option value="cal_yr_BP">cal yr BP (1950 reference)</option>
        </select>
      </div>
      <div>
        <label for="cmpOccupationStart" data-t="lbl_occ_start">Occupation interval start (older)</label>
        <input id="cmpOccupationStart" type="number" step="any" oninput="renderCompareSiteOptions()">
      </div>
      <div>
        <label for="cmpOccupationEnd" data-t="lbl_occ_end">Occupation interval end (younger)</label>
        <input id="cmpOccupationEnd" type="number" step="any" oninput="renderCompareSiteOptions()">
      </div>
    </div>
    <p id="cmpFilterStatus" role="status" style="margin:0 0 8px;color:#92400e;font-size:12px;"></p>
    <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:8px 0;">
      <button type="button" id="regionalProxyCalcBtn" onclick="runRegionalProxyCalculation()" style="width:auto;background:#1d4ed8;">Tanlangan hudud proksilarini hisoblash</button>
      <span style="font-size:12px;color:#64748b;">Har bir arxiv va izotop alohida hisoblanadi; tasdiqlanmagan hududiy bog‘lanishlar kompozitga qo‘shilmaydi.</span>
    </div>
    <div id="regionalProxyCalcArea" style="display:none;margin:12px 0;padding:14px;border:1px solid #bfdbfe;border-radius:10px;background:#eff6ff;">
      <b>Hududiy proksi hisoblash natijasi</b>
      <pre id="regionalProxyCalcOutput" style="white-space:pre-wrap;overflow-wrap:anywhere;font:12px/1.5 ui-monospace,monospace;"></pre>
      <div id="regionalProxyTable" style="overflow-x:auto;margin-top:12px;"></div>
      <div id="regionalProxyCharts" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px;margin-top:12px;"></div>
    </div>
    <p style="font-size:12px;color:#64748b;margin:0 0 8px;">Hudud ro‘yxati milliy geografik reyestrdan olinadi. Yodgorliklar faqat manbada tasdiqlangan bo‘lsa biriktiriladi; koordinata bo‘yicha moslik nomzod bo‘lib qoladi. Yetarli dalil bo‘lmasa sonli voha reytingi chiqarilmaydi.</p>
    <div id="oasisEvidenceResultArea" style="display:none;margin:12px 0;padding:14px;border:1px solid #cbd5e1;border-radius:10px;background:#f8fafc;">
      <b>Tanlangan hududlar: tarixiy-geografik va arxeologik dalillar qiyosi</b>
      <div id="oasisEvidenceOutput" style="white-space:normal;overflow-wrap:anywhere;font:13px/1.55 system-ui,sans-serif;"></div>
    </div>
    <div id="selectedChips" style="display:flex; flex-wrap:wrap; gap:8px; margin-bottom:12px;"></div>
    <div id="compareResultArea" style="display:none; margin-top:16px; border-top:1px solid #e2e8f0; padding-top:14px;">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:12px;">
        <b id="cmpTitle" style="font-size:15px;"></b>
        <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
          <label style="margin:0;" data-t="lbl_m1">1-Grafik aspekti:</label>
          <select id="metricLeft" onchange="redrawCompareCharts()" style="width:auto;">
            <option value="T" data-t="m_t">O'rtacha Havo Harorati (°C)</option>
            <option value="Feels" data-t="m_feels">Real his qilinadigan T (°C)</option>
            <option value="YozMax" data-t="m_ymax">Yozgi Maksimal T (°C)</option>
            <option value="QishMin" data-t="m_wmin">Qishki Minimal T (°C)</option>
            <option value="BahorMean" data-t="m_sp">Bahorgi O'rtacha T (°C)</option>
            <option value="KuzMean" data-t="m_au">Kuzgi O'rtacha T (°C)</option>
          </select>
          <label style="margin:0;" data-t="lbl_m2">2-Grafik aspekti:</label>
          <select id="metricRight" onchange="redrawCompareCharts()" style="width:auto;">
            <option value="P" data-t="m_p">Yillik Yog'ingarchilik (mm)</option>
            <option value="Q" data-t="m_q">Daryo Suv Sarfi (m³/s)</option>
            <option value="YozMax" data-t="m_ymax">Yozgi Maksimal T (°C)</option>
            <option value="QishMin" data-t="m_wmin">Qishki Minimal T (°C)</option>
          </select>
          <span id="cmpDownloads"></span>
        </div>
      </div>
      <div style="display:grid; grid-template-columns:1fr 1fr; gap:14px; margin-bottom:14px;">
        <div class="chart-box"><div class="chart-title" id="cmpLeftTitle">1-Aspekt</div><svg id="cmpTempSvg" viewBox="0 0 460 195" width="100%"></svg></div>
        <div class="chart-box"><div class="chart-title" id="cmpRightTitle">2-Aspekt</div><svg id="cmpPrecipSvg" viewBox="0 0 460 195" width="100%"></svg></div>
      </div>
      <div style="overflow-x:auto;">
        <table>
          <thead>
            <tr>
              <th data-t="ct_site">Yodgorlik</th><th data-t="ct_soil">SoilGrids model prognozi</th><th data-t="ct_t">O'rtacha Havo T</th>
              <th data-t="ct_feels">His qilinadigan T</th><th data-t="ct_w">Qish (Min / O'rt)</th><th data-t="ct_sp">Bahor O'rt</th>
              <th data-t="ct_su">Yoz (O'rt / Max)</th><th data-t="ct_au">Kuz O'rt</th><th data-t="ct_p">Yillik Yog'in</th>
              <th data-t="ct_q">Daryo Oqimi</th><th data-t="ct_crop">Dominant Ekin</th>
            </tr>
          </thead>
          <tbody id="cmpTableBody"></tbody>
        </table>
      </div>
    </div>
  </div>

    <div class="card" id="allResultsExportCard" style="border-top:4px solid #7c3aed;">
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:8px;">
      <h3 style="margin:0; font-size:16px; color:#0f172a;" data-t="exp_title">Barcha Erishilgan Natijalarni Eksport Qilish (All Results Export)</h3>
      <span style="font-size:12px; background:#ede9fe; color:#5b21b6; padding:3px 10px; border-radius:12px; font-weight:600;" data-t="exp_badge">CSV • HTML • JSON</span>
    </div>
    <p style="margin:0 0 12px 0; font-size:12.5px; color:#475569;" data-t="exp_desc">
      Joriy sessiyada hisoblangan ML ansambl, 4 fasl ekstremumlari, vohalararo qiyosiy tahlil, anomaliyalar va bot tahlili natijalarini yuklab oling:
    </p>
    <div id="exportStatusSummary" style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:8px; padding:10px 12px; font-size:12.5px; color:#334155; margin-bottom:12px;">
      <em>Hozircha yuklangan natijalar holati tekshirilmoqda...</em>
    </div>
    <div id="allExportButtons" style="display:flex; flex-wrap:wrap; gap:10px; align-items:center;">
      <button type="button" onclick="exportAllResultsPdf()" style="width:auto; background:#be123c; padding:9px 16px;" data-t="btn_exp_pdf">PDF Qilib Eksport Qilish</button>
      <button type="button" onclick="downloadFullSessionJson()" style="width:auto; background:#7c3aed; padding:9px 16px;" data-t="btn_exp_json">Barcha Natijalarni JSON Qilib Yuklash</button>
      <button type="button" onclick="refreshExportPanel()" style="width:auto; background:#334155; padding:9px 14px;" data-t="btn_exp_ref">Holatni Yangilash</button>
      <a class="btn-sec" style="background:#0f766e;" href="/api/scientific_sources.csv">Scientific CSV</a>
      <a class="btn-sec" style="background:#0369a1;" href="/api/scientific_sources.geojson">GeoJSON</a>
      <a class="btn-sec" style="background:#6d28d9;" href="/api/scientific_sources.lipd.json">LiPD JSON</a>
      <a class="btn-sec" style="background:#475569;" href="/api/scientific_sources.netcdf">NetCDF</a>
      <span id="exportFileLinks" style="display:flex; flex-wrap:wrap; gap:8px;"></span>
    </div>
  </div>

<div class="card">
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:8px;">
      <h3 style="margin:0; font-size:16px;" data-t="fb_title">Ma’lumotlarni Boyitish Bo‘yicha Takliflar va Izohlar</h3>
      <span style="font-size:12px; background:#fef3c7; color:#92400e; padding:3px 10px; border-radius:12px; font-weight:600;" data-t="fb_badge">O‘quv-Amaliyot Hamkorligi</span>
    </div>
    <p style="margin:0 0 12px 0; font-size:13px; color:#475569;" data-t="fb_desc">Yangi arxeologik yodgorlik koordinatalari, mahalliy tuproq/gidrologiya ma’lumotlari yoki platformani takomillashtirish bo‘yicha takliflaringizni qoldiring:</p>
    <div style="display:grid; grid-template-columns: 1fr 1fr; gap:10px; margin-bottom:10px;">
      <div>
        <label data-t="lbl_author">Ismingiz / Lavozimingiz</label>
        <input id="fbAuthor" placeholder="Masalan: Tadqiqotchi / Talaba">
      </div>
      <div>
        <label data-t="lbl_cat">Taklif yo‘nalishi</label>
        <select id="fbCategory">
          <option value="Yangi yodgorlik qo‘shish" data-t="cat_1">Yangi arxeologik yodgorlik koordinatasi</option>
          <option value="Paleoiqlim va Proksi ma’lumotlar" data-t="cat_2">Paleoiqlim / Daraxt halqalari / Palinologiya</option>
          <option value="Tuproq va Daryo havzasi" data-t="cat_3">SoilGrids model prognozi va Suv resurslari</option>
          <option value="Interfeys va Tahlil metodikasi" data-t="cat_4">Interfeys va Tahlil metodikasi bo‘yicha taklif</option>
        </select>
      </div>
    </div>
    <div style="margin-bottom:10px;">
      <label data-t="lbl_text">Taklif yoki izoh matni</label>
      <textarea id="fbText" rows="3" placeholder="Ma’lumotlarni boyitish bo‘yicha fikr va takliflaringizni shu yerga yozing..."></textarea>
    </div>
    <button type="button" onclick="submitFeedback()" id="fbBtn" style="width:auto; background:#1d4ed8; padding:9px 18px;" data-t="btn_save_fb">Taklifni Saqlash</button>
    <div id="fbList" style="margin-top:16px; display:flex; flex-direction:column; gap:10px;"></div>
  </div>
</div>

<script>
const PRESETS = __PRESETS_JSON__;
const REGION_CATALOG = __REGIONS_JSON__;
let currentLang = localStorage.getItem("uzpaleoclim_lang") || "uz";

const I18N = {
  uz: {
    anom_badge: "Ekstremal Qiymatlar va Chetlanishlar",
    anom_title: "Alohida Iqlimiy va Gidrologik Anomaliyalar (Anomaly Detection)",
    anom_desc: "Tanlangan tahlil qatorida sovuq/issiq ekstremumlar, yog‘in/daryo oqimi og‘ishlari va model tarqalishi bo‘yicha statistik belgilarni ko‘rsatadi. Bu exploratory signal: sababni aniqlamaydi va mustaqil validatsiya o‘rnini bosmaydi.",
    anom_wait: "Tahlil bajarilgach anomaliyalar avtomatik aniqlanadi.",
    anom_run: "Anomaliyalarni aniqlash",
    exp_badge: "CSV • HTML • JSON",
    exp_title: "Barcha Erishilgan Natijalarni Eksport Qilish (All Results Export)",
    exp_desc: "Joriy sessiyada hisoblangan ML ansambl, 4 fasl ekstremumlari, vohalararo qiyosiy tahlil, anomaliyalar va bot tahlili natijalarini yuklab oling:",
    btn_exp_json: "Barcha Natijalarni JSON Qilib Yuklash",
    btn_exp_pdf: "PDF Qilib Eksport Qilish",
    btn_exp_ref: "Holatni Yangilash",
    notice_lbl: "O‘quv-Amaliyot Loyihasi Eslatmasi:",
    notice_txt: "Ushbu veb-platforma arxeometriya, paleoiqlim va agroekologiya yo‘nalishidagi o‘quv-amaliyot (ilmiy-tadqiqot mashg‘uloti) doirasida ishlab chiqilgan bo‘lib, ma’lumotlar bazasini yanada boyitish uchun taklif va mulohazalar ochiq.",
    badge: "O‘zbekiston Arxeologiyasi va Paleoiqlim Tadqiqotlari Uchun",
    hero_title: "UzPaC — O‘zbekiston Yodgorliklari Uchun Paleoiqlim va Agroekologiya Platformasi",
    hero_desc: "UzPaC O‘zbekiston arxeologik yodgorliklari bo‘yicha paleoiqlim dalillarini yig‘ish, manbalar va xronologiyani tekshirish hamda tanlangan davrga mos ma’lumotlarni tahlil qilish uchun ilmiy platformadir. Hozirgi bosqichda u ma’lumotlar qamrovi, proksi dalillari va metodlar tayyorligini baholaydi; mustaqil validatsiyadan o‘tgan qadimgi harorat va yog‘in rekonstruksiyasi hali taqdim etilmaydi.",
    btn_launch: "Tahlil Platformasiga O‘tish →",
    btn_site_analysis: "Nuqta tahlili →",
    btn_oasis_analysis: "Voha tahlili →",
    btn_sources: "Ochiq Ma’lumot Manbalari (10 ta) →",
    f1_t: "1. Multi-Proxy & Top-3 ML Ansambl",
    f1_d: "Random Forest, Gradient Boosting va Gaussian Process algoritmlari asosida o‘rtacha havo harorati (±σ aniqlik bilan) va real his qilinadigan haroratni hisoblaydi.",
    f2_t: "2. 4 Fasl Extremum Rekonstruksiyasi",
    f2_d: "ERA5-Land bazasi asosida Qish, Bahor, Yoz va Kuz fasllari uchun minimal (T_min), o‘rtacha va maksimal (T_max) harorat hamda issiq/sovuq to‘lqinlarni modellashtiradi.",
    f3_t: "3. Self-Healing Tuproq & Daryo Havzasi",
    f3_d: "ISRIC SoilGrids 2.0 zamonaviy tuproq xususiyatlarining model prognozi (SOC, loy/qum, pH); bonitet emas va GloFAS daryo suv sarfi (m³/s) hamda FAO EcoCrop bo‘yicha bug‘doy, arpa, tariq va paxta mosligini baholaydi.",
    f4_t: "4. Ochiq Yodgorliklar Bazasi & Qiyoslash",
    f4_d: "OpenStreetMap va Wikidata’dan yuklangan O‘zbekiston yodgorliklari ro‘yxatidan bir nechta vohani tanlab, barcha iqlimiy va agroekologik ko‘rsatkichlarni yonma-yon solishtiradi.",
    wfb_title: "Komment va Izohlar (Ma’lumotlarni Boyitish Bo‘yicha Takliflar)",
    wfb_badge: "BETA",
    wfb_desc: "Ushbu o‘quv-amaliyot loyihasi bo‘yicha fikrlaringiz, yangi yodgorlik koordinatalari yoki ma’lumotlarni boyitish bo‘yicha komment yozib qoldiring:",
    lbl_author: "Ismingiz / Lavozimingiz",
    lbl_wcat: "Mavzu / Yo‘nalish",
    cat_w1: "Umumiy komment va baholash",
    cat_w2: "Yangi arxeologik yodgorlik qo‘shish",
    cat_w3: "Paleoiqlim va arxeobotanik ma’lumotlar",
    cat_w4: "Texnik va ilmiy taklif",
    lbl_wtext: "Komment / Izoh matni",
    btn_wfb: "Komment Qoldirish",
    empty_fb: "Hozircha kommentlar yozilmagan. Birinchi bo‘lib fikr qoldiring!",
    src_page_t: "Foydalanilgan Ochiq Ilmiy Ma’lumot Manbalari (Open Data Sources)",
    src_page_d: "Har bir manba kartochkasini bosing — batafsil ilmiy tavsif va rasmiy bazaga to‘g‘ridan-to‘g‘ri havola (Direct Link) ochiladi",
    btn_home: "← Bosh sahifa",
    btn_to_an: "Tahlil Platformasi →",
    btn_back_src: "← Barcha manbalarga qaytish",
    ss_meth_t: "Ilmiy Tavsif va Metodologiya",
    ss_role_t: "UZPALEOCLIM TIZIMIDAGI VAZIFASI VA QO‘LLANILISHI",
    ss_links_t: "Rasmiy Ilmiy Arxiv va To‘g‘ridan-to‘g‘ri Havolalar (Direct Links)",
    card_link_lbl: "Batafsil va Link →",
    an_title: "UzPaC — Yagona Paleoiqlim, 4 Fasl va Agroekologiya Platformasi",
    an_sub: "Multi-Proxy (Speleotem + Tyan-Shan daraxt halqalari + Guliya muz o'zagi + Quyosh/Vulqon) • Top-3 ML Ansambl • ERA5-Land 4 Fasl • Self-Healing SoilGrids & GloFAS",
    btn_welcome: "← Bosh sahifaga qaytish",
    lbl_preset: "O'zbekiston yodgorligi (Preset)",
    lbl_name: "Joy nomi",
    lbl_lat: "Kenglik (Lat °N)",
    lbl_lon: "Uzunlik (Lon °E)",
    lbl_start: "Boshlanish yili",
    lbl_end: "Tugash yili",
    lbl_start_era: "Davr",
    lbl_end_era: "Davr",
    calendar_period_hint: "BCE va CE alohida tanlanadi. 1 BCE dan keyin 1 CE keladi; 0-yil mavjud emas.",
    lbl_step: "Qadam (yil)",
    btn_run: "Barchasini Hisoblash",
    map_title: "Yodgorliklar xaritasi",
    map_toggle_hint: "Yashirish yoki ko‘rsatish",
    weather_title: "7 kunlik ob-havo prognozi",
    weather_desc: "Tanlangan yodgorlik yoki O‘zbekiston koordinatasi uchun joriy ob-havo va 7 kunlik prognoz. Bu paleoiqlim rekonstruksiyasi emas.",
    weather_btn: "Ob-havo prognozini olish",
    weather_loading: "Prognoz yuklanmoqda…",
    weather_current: "Hozirgi ob-havo",
    weather_daily: "Kunlik prognoz",
    weather_date: "Sana",
    weather_condition: "Holat",
    weather_min: "Min °C",
    weather_max: "Max °C",
    weather_rain: "Yog‘in mm",
    weather_rain_prob: "Yog‘in ehtimoli %",
    weather_wind: "Shamol km/soat",
    weather_note: "Manba: Open-Meteo. Prognoz avtomatik yangilanadi; mahalliy rasmiy ogohlantirishlar o‘rnini bosmaydi.",
    ch1_t: "1. Havo T (°C) va Real his qilinadigan T (°C)",
    ch2_t: "2. Yog'ingarchilik (mm) va Daryo oqimi (m³/s)",
    ch3_t: "3. Fasllar: Yoz Max (°C) va Qish Min (°C)",
    tab1: "Top-3 ML Ansambl va Agroekologiya",
    tab2: "4 Fasl: T_min / T_o'rt / T_max",
    tab3: "Ikkala jadvalni birga ko'rish",
    th_yr: "Yil (CE)", th_ens: "Ansambl T (±σ)", th_feels: "Real his qil. T", th_p: "Yog'in (mm)", th_q: "Daryo Q", th_crop: "Eng mos ekin",
    th_w: "Qish (Min / O'rt / Max)", th_sp: "Bahor (Min / O'rt / Max)", th_su: "Yoz (Min / O'rt / Max)", th_au: "Kuz (Min / O'rt / Max)",
    cmp_t: "Vohalararo Qiyosiy Tahlil (Barcha yodgorliklar ro'yxati va barcha aspektlar bo'yicha)",
    cmp_d: "Milliy geografik reyestrdagi barcha voha, vodiy va tarixiy hududlar bo‘yicha manbalar, yodgorlik nomzodlari, proksi qamrovi va vaqt oralig‘i dalillarini ko‘rsatadi. Tasdiqlanmagan chegaralar taxmin qilinmaydi.",
    lbl_cmpregion: "Vohani yoki tarixiy hududni tanlang",
    lbl_regionmode: "Hudud dalili",
    region_candidate: "Nomzod (tasdiq emas)",
    region_confirmed: "Faqat tasdiqlangan",
    lbl_occ_convention: "Mashg‘ulot sanasi (iqlim CE oralig‘idan alohida)",
    lbl_occ_start: "Mashg‘ulot oralig‘i boshlanishi (qadimgi)",
    lbl_occ_end: "Mashg‘ulot oralig‘i tugashi (so‘nggi)",
    lbl_cmpsel: "Yodgorliklar katalogi (voha mansubligi hali tasdiqlanmagan)",
    btn_add: "+ Nomzod yodgorlikni tanlash",
    btn_cmp: "Hududiy dalillarni ko‘rish",
    lbl_m1: "1-Grafik aspekti:", lbl_m2: "2-Grafik aspekti:",
    m_t: "O'rtacha Havo Harorati (°C)", m_feels: "Real his qilinadigan T (°C)", m_ymax: "Yozgi Maksimal T (°C)",
    m_wmin: "Qishki Minimal T (°C)", m_sp: "Bahorgi O'rtacha T (°C)", m_au: "Kuzgi O'rtacha T (°C)",
    m_p: "Yillik Yog'ingarchilik (mm)", m_q: "Daryo Suv Sarfi (m³/s)",
    ct_site: "Yodgorlik", ct_soil: "SoilGrids model prognozi", ct_t: "O'rtacha Havo T", ct_feels: "His qilinadigan T",
    ct_w: "Qish (Min / O'rt)", ct_sp: "Bahor O'rt", ct_su: "Yoz (O'rt / Max)", ct_au: "Kuz O'rt",
    ct_p: "Yillik Yog'in", ct_q: "Daryo Oqimi", ct_crop: "Dominant Ekin",
    fb_title: "Ma’lumotlarni Boyitish Bo‘yicha Takliflar va Izohlar",
    fb_badge: "O‘quv-Amaliyot Hamkorligi",
    fb_desc: "Yangi arxeologik yodgorlik koordinatalari, mahalliy tuproq/gidrologiya ma’lumotlari yoki platformani takomillashtirish bo‘yicha takliflaringizni qoldiring:",
    lbl_cat: "Taklif yo‘nalishi",
    cat_1: "Yangi arxeologik yodgorlik koordinatasi",
    cat_2: "Paleoiqlim / Daraxt halqalari / Palinologiya",
    cat_3: "SoilGrids model prognozi va Suv resurslari",
    cat_4: "Interfeys va Tahlil metodikasi bo‘yicha taklif",
    lbl_text: "Taklif yoki izoh matni",
    btn_save_fb: "Taklifni Saqlash",
    ph_author: "Ismingizni kiriting...",
    ph_wtext: "Kommentingizni shu yerga yozing...",
    ph_fbauthor: "Masalan: Tadqiqotchi / Talaba",
    ph_fbtext: "Ma’lumotlarni boyitish bo‘yicha fikr va takliflaringizni shu yerga yozing...",
    auth_lbl: "Muallif / Tadqiqotchi:",
    auth_role: "Arxeometriya, Paleoiqlim va Agroekologiya (O‘quv-Amaliyot Loyihasi)",
    auth_note: "UzPaC • Ochiq Ilmiy va O‘quv-Amaliyot Platformasi",
    ack_title: "Ma’lumot Manbalari Tashkilotlari (Acknowledgments)",
    ack_sub: "Ochiq ilmiy ma’lumotlar uchun minnatdorchilik"
  },
  en: {
    anom_badge: "Extremes & Outliers",
    anom_title: "Distinct Climatic & Hydrological Anomalies",
    anom_desc: "Shows statistical flags for cold/heat extremes, precipitation or river-flow deviations, and model spread in the selected analysis series. These are exploratory signals: they do not establish causes or replace independent validation.",
    anom_wait: "Anomalies are detected automatically once the analysis is complete.",
    anom_run: "Run anomaly detection",
    exp_badge: "CSV • HTML • JSON",
    exp_title: "Export All Results",
    exp_desc: "Download the ML ensemble, 4-season extremes, cross-site comparison, anomalies and bot analysis results computed in the current session:",
    btn_exp_json: "Export All Results as JSON",
    btn_exp_pdf: "Export as PDF",
    btn_exp_ref: "Refresh Status",
    notice_lbl: "Educational & Research Practice Notice:",
    notice_txt: "This web platform was developed as an educational and research practice project in archaeometry, paleoclimate, and agroecology; suggestions to enrich the database are welcome.",
    badge: "For Uzbekistan Archaeology & Paleoclimate Research",
    hero_title: "UzPaC — Paleoclimate & Agroecology Platform for Uzbekistan Sites",
    hero_desc: "UzPaC is a research platform for organizing paleoclimate evidence from archaeological sites in Uzbekistan, checking sources and chronology, and analyzing data relevant to user-selected periods. At its current stage it assesses data coverage, proxy evidence, and method readiness; independently validated past temperature and precipitation reconstructions are not yet provided.",
    btn_launch: "Launch Analysis Platform →",
    btn_site_analysis: "Site analysis →",
    btn_oasis_analysis: "Oasis analysis →",
    btn_sources: "Open Data Sources (10) →",
    f1_t: "1. Multi-Proxy & Top-3 ML Ensemble",
    f1_d: "Computes mean air temperature (with ±σ uncertainty) and apparent feels-like temperature using Random Forest, Gradient Boosting, and Gaussian Process models.",
    f2_t: "2. 4-Season Extremes Reconstruction",
    f2_d: "Models minimum (T_min), mean, and maximum (T_max) temperatures along with heatwaves and cold spells across Winter, Spring, Summer, and Autumn based on ERA5-Land.",
    f3_t: "3. Self-Healing Soil & River Basin",
    f3_d: "Evaluates ISRIC SoilGrids 2.0 modelled modern-soil properties (SOC, clay/sand, pH); not a validated fertility score, GloFAS river discharge (m³/s), and FAO EcoCrop suitability for wheat, barley, millet, and cotton.",
    f4_t: "4. Open Sites Database & Multi-Site Comparison",
    f4_d: "Selects multiple oases from Uzbekistan's archaeological sites loaded via OpenStreetMap and Wikidata to compare all climatic and agro-ecological metrics side by side.",
    wfb_title: "Comments & Suggestions (Enriching Dataset & Methodology)",
    wfb_badge: "BETA",
    wfb_desc: "Leave your feedback on this educational practice project, new archaeological site coordinates, or suggestions to enrich the dataset:",
    lbl_author: "Your Name / Affiliation",
    lbl_wcat: "Topic / Category",
    cat_w1: "General Comment & Review",
    cat_w2: "Add New Archaeological Site",
    cat_w3: "Paleoclimate & Archaeobotanical Data",
    cat_w4: "Technical & Scientific Suggestion",
    lbl_wtext: "Comment / Suggestion Text",
    btn_wfb: "Post Comment",
    empty_fb: "No comments posted yet. Be the first to leave feedback!",
    src_page_t: "Open Scientific Data Sources Used in UzPaC",
    src_page_d: "Click any source card to open a dedicated page with detailed scientific methodology and direct links to official repositories",
    btn_home: "← Home",
    btn_to_an: "Analysis Platform →",
    btn_back_src: "← Back to All Sources",
    ss_meth_t: "Scientific Description & Methodology",
    ss_role_t: "ROLE & APPLICATION IN UZPALEOCLIM",
    ss_links_t: "Official Scientific Archives & Direct Links",
    card_link_lbl: "Details & Direct Link →",
    an_title: "UzPaC — Unified Paleoclimate, 4-Season & Agroecology Platform",
    an_sub: "Multi-Proxy (Speleothems + Tien Shan Tree Rings + Guliya Ice Core + Solar/Volcanic) • Top-3 ML Ensemble • ERA5-Land 4 Seasons • Self-Healing SoilGrids & GloFAS",
    btn_welcome: "← Back to Home",
    lbl_preset: "Uzbekistan Archaeological Site (Preset)",
    lbl_name: "Site Name",
    lbl_lat: "Latitude (Lat °N)",
    lbl_lon: "Longitude (Lon °E)",
    lbl_start: "Start year",
    lbl_end: "End year",
    lbl_start_era: "Era",
    lbl_end_era: "Era",
    calendar_period_hint: "Choose BCE or CE separately. 1 BCE is followed by 1 CE; there is no year zero.",
    lbl_step: "Step (years)",
    btn_run: "Run Full Analysis",
    map_title: "Archaeological Sites Map",
    map_toggle_hint: "Collapse or expand",
    weather_title: "7-day weather forecast",
    weather_desc: "Current conditions and a 7-day forecast for the selected archaeological site or Uzbekistan coordinate. This is not a paleoclimate reconstruction.",
    weather_btn: "Get weather forecast",
    weather_loading: "Loading forecast…",
    weather_current: "Current weather",
    weather_daily: "Daily forecast",
    weather_date: "Date",
    weather_condition: "Conditions",
    weather_min: "Min °C",
    weather_max: "Max °C",
    weather_rain: "Precip. mm",
    weather_rain_prob: "Precip. chance %",
    weather_wind: "Wind km/h",
    weather_note: "Source: Open-Meteo. Forecasts update automatically and do not replace official local warnings.",
    ch1_t: "1. Air Temp (°C) & Apparent Feels-Like Temp (°C)",
    ch2_t: "2. Precipitation (mm) & River Discharge (m³/s)",
    ch3_t: "3. Seasons: Summer Max (°C) & Winter Min (°C)",
    tab1: "Top-3 ML Ensemble & Agroecology",
    tab2: "4 Seasons: T_min / T_mean / T_max",
    tab3: "View Both Tables Together",
    th_yr: "Year (CE)", th_ens: "Ensemble T (±σ)", th_feels: "Feels-Like T", th_p: "Precip (mm)", th_q: "River Q", th_crop: "Best Crop",
    th_w: "Winter (Min / Mean / Max)", th_sp: "Spring (Min / Mean / Max)", th_su: "Summer (Min / Mean / Max)", th_au: "Autumn (Min / Mean / Max)",
    cmp_t: "Cross-Oasis Comparative Analysis (All Sites & All Climate/Agro Aspects)",
    cmp_d: "The climate analysis CE range comes from the top panel. Archaeological occupation is filtered separately and only documented phases are eligible.",
    lbl_cmpregion: "Select oasis or historical region",
    lbl_regionmode: "Geographic evidence",
    region_candidate: "Candidate screening (not confirmed)",
    region_confirmed: "Confirmed membership only",
    lbl_occ_convention: "Occupation date convention (separate from climate CE range)",
    lbl_occ_start: "Occupation interval start (older)",
    lbl_occ_end: "Occupation interval end (younger)",
    lbl_cmpsel: "Select Archaeological Site (Full List)",
    btn_add: "+ Add to List",
    btn_cmp: "Compare Selected Sites",
    lbl_m1: "Chart 1 Metric:", lbl_m2: "Chart 2 Metric:",
    m_t: "Mean Air Temperature (°C)", m_feels: "Apparent Feels-Like T (°C)", m_ymax: "Summer Maximum T (°C)",
    m_wmin: "Winter Minimum T (°C)", m_sp: "Spring Mean T (°C)", m_au: "Autumn Mean T (°C)",
    m_p: "Annual Precipitation (mm)", m_q: "River Discharge (m³/s)",
    ct_site: "Site", ct_soil: "SoilGrids model prediction", ct_t: "Mean Air T", ct_feels: "Feels-Like T",
    ct_w: "Winter (Min / Mean)", ct_sp: "Spring Mean", ct_su: "Summer (Mean / Max)", ct_au: "Autumn Mean",
    ct_p: "Annual Precip", ct_q: "River Discharge", ct_crop: "Dominant Crop",
    fb_title: "Suggestions & Comments for Enriching Data",
    fb_badge: "Academic Practice Collaboration",
    fb_desc: "Submit new archaeological site coordinates, local soil/hydrology data, or methodological suggestions:",
    lbl_cat: "Suggestion Category",
    cat_1: "New Archaeological Site Coordinates",
    cat_2: "Paleoclimate / Tree Rings / Palynology",
    cat_3: "SoilGrids model prediction & Water Resources",
    cat_4: "Interface & Analytical Methodology Suggestion",
    lbl_text: "Suggestion or Comment Text",
    btn_save_fb: "Save Suggestion",
    ph_author: "Enter your name...",
    ph_wtext: "Write your comment or suggestion here...",
    ph_fbauthor: "e.g., Researcher / Student",
    ph_fbtext: "Write your suggestions to enrich the dataset here...",
    auth_lbl: "Author / Researcher:",
    auth_role: "Archaeometry, Paleoclimate & Agroecology (Educational Practice)",
    auth_note: "UzPaC • Open-Source Research & Educational Practice",
    ack_title: "Data Provider Organizations (Acknowledgments)",
    ack_sub: "Gratitude for open scientific datasets"
  }
};

const OPEN_SOURCES_DATA = [
  {
    color: "#1d4ed8",
    uz: {
      tag: "Paleo-Proksi • NOAA NCEI",
      title: "1. Markaziy Osiyo G‘or Speleotemlari (δ¹⁸O va δ¹³C)",
      short: "Kesang va Tonnelnaya g‘orlarining manbaga mos δ¹⁸O/δ¹³C qatorlarini ko‘rsatadi; ular bevosita harorat yoki yog‘in o‘lchovi emas.",
      desc: "Stalagmit δ¹⁸O va δ¹³C qiymatlari arxivga xos izotop proksilaridir. NOAA bilan qiymat mosligi manbani tasdiqlaydi, ammo to‘liq xronologik noaniqlik propagatsiyasi va zamonaviy kalibrlash hali tugallanmagan.",
      role: "Faqat yadro va izotop kesimida tavsifiy tahlil; kalibrlangan mm yoki °C rekonstruksiyasi bloklangan."
    },
    en: {
      tag: "Paleo-Proxy • NOAA NCEI",
      title: "1. Central Asian Cave Speleothems (δ¹⁸O & δ¹³C)",
      short: "Displays source-matched δ18O/δ13C cave proxy series; these are not direct temperature or precipitation measurements.",
      desc: "Speleothem isotope values are archive-specific proxies. Exact NOAA value matches do not complete age-model uncertainty propagation or modern instrumental calibration.",
      role: "Descriptive core/isotope diagnostics only; calibrated mm or °C reconstruction remains blocked."
    },
    links: [
      { label: "NOAA Speleothem Archive ↗", url: "https://www.ncei.noaa.gov/products/paleoclimatology/speleothem" },
      { label: "Kesang Cave δ¹⁸O Dataset ↗", url: "https://www.ncei.noaa.gov/access/paleo-search/study/13163" }
    ]
  },
  {
    color: "#059669",
    uz: {
      tag: "Dendroxronologiya • ITRDB",
      title: "2. Tyan-Shan va Pomir Daraxt Halqalari",
      short: "14 ta NOAA raw RWL fayli va mavjud master qatori diagnostika uchun saqlanadi; crossdating, detrending, EPS/Rbar va sayt metama’lumotlari to‘liq tekshirilmagan.",
      desc: "Mavjud master qator to‘liq davr Z-score va oddiy o‘rtacha asosida tuzilgan; u standartlashtirilgan, mustaqil validatsiyalangan iqlim rekonstruksiyasi emas.",
      role: "Faqat xom halqa qatorlari va xronologiya sifatini tekshirish; harorat/yog‘in transferi bloklangan."
    },
    en: {
      tag: "Dendrochronology • ITRDB",
      title: "2. Tien Shan & Pamir Tree-Ring Chronologies",
      short: "Retains NOAA raw RWL files and the existing master series for diagnostics; crossdating, detrending, EPS/Rbar and site metadata remain under review.",
      desc: "The current composite uses full-record Z-scores and simple means; it is not a validated climate reconstruction.",
      role: "Raw chronology diagnostics only; temperature/precipitation transfer remains blocked."
    },
    links: [
      { label: "ITRDB / NOAA Tree-Ring Database ↗", url: "https://www.ncei.noaa.gov/products/paleoclimatology/tree-ring" },
      { label: "PAGES 2k Central Asia Portal ↗", url: "https://www.ncei.noaa.gov/access/paleo-search/" }
    ]
  },
  {
    color: "#0284c7",
    uz: {
      tag: "Glatsiologiya • NOAA Ice Core",
      title: "3. Guliya Muz O‘zagi (Guliya Ice Core)",
      short: "Yuqori tog‘ muzliklaridagi kislorod izotoplari (δ¹⁸O) va aerozol qatlamlari yordamida uzoq davrli mintaqaviy sovish va isish bosqichlarini kalibrlaydi.",
      desc: "Guliya muzlik gumbazidan (6200 m) olingan muz o‘zagi kislorod izotoplari (δ¹⁸O) va chang qatlamlari Markaziy Osiyo baland tog‘ atmosferasidagi termik o‘zgarishlarni aks ettiradi.",
      role: "Uzoq davrli harorat trendlarini me’yorlashtirish uchun xizmat qiladi."
    },
    en: {
      tag: "Glaciology • NOAA Ice Core",
      title: "3. Guliya Ice Core (Western Kunlun / Tibet)",
      short: "Calibrates long-term regional cooling and warming epochs via high-altitude glacial δ¹⁸O isotopes and dust layers.",
      desc: "Extracted at 6,200 m elevation on the Guliya ice cap, this ice core provides high-altitude atmospheric δ¹⁸O and aerosol records reflecting broad Central Asian thermal regimes.",
      role: "Normalizes centennial-scale thermal trends across historical climate epochs."
    },
    links: [
      { label: "NOAA Ice Core Archive ↗", url: "https://www.ncei.noaa.gov/products/paleoclimatology/ice-core" },
      { label: "Guliya Ice Core δ¹⁸O Dataset ↗", url: "https://www.ncei.noaa.gov/pub/data/paleo/icecore/trop/guliya/" }
    ]
  },
  {
    color: "#d97706",
    uz: {
      tag: "Astronomik & Vulqon • Sigl et al.",
      title: "4. Quyosh Radiatsiyasi (TSI) va Vulqon Aerozollari",
      short: "TSI 22 yillik o‘rtacha farq bo‘lib, PMOD 1986 minimumiga (1365.57 W/m²) nisbatan berilgan; cal yr BP va 1950 referens yili saqlanadi. Legacy vulqon jadvali manba va birliklar tasdiqlanmaguncha bloklangan.",
      desc: "TSI 1365.57 W/m² PMOD 1986 minimumiga nisbatan farq; 22 yillik o‘rtacha qator. cal yr BP va 1950 referens yili saqlanadi. Vulqon jadvali manba, birlik va noaniqlik tasdiqlanmaguncha bloklangan.",
      role: "Vulqon forcing qiymatlari hisoblashga kiritilmaydi; haroratga javob modeli yo‘q."
    },
    en: {
      tag: "Solar & Volcanic • Sigl et al.",
      title: "4. Total Solar Irradiance (TSI) & Volcanic Aerosols",
      short: "Displays NOAA 22-year TSI source means; legacy volcanic points are disabled pending source, units and chronology verification.",
      desc: "The NOAA TSI series is a 22-year difference relative to the PMOD 1986 minimum (1365.57 W/m²), not absolute irradiance. Preserve cal yr BP with reference epoch 1950; the legacy volcanic table has no verified source-row lineage or units and is not interpolated.",
      role: "No volcanic forcing values enter the model; no forcing-to-local-temperature response is calculated."
    },
    links: [
      { label: "NOAA Solar Variability Archive ↗", url: "https://www.ncei.noaa.gov/products/paleoclimatology/solar-variability" },
      { label: "eVolv2k Volcanic Dataset ↗", url: "https://doi.pangaea.de/10.1594/PANGAEA.871249" }
    ]
  },
  {
    color: "#7c3aed",
    uz: {
      tag: "Iqlim Bazasi • Copernicus ECMWF",
      title: "5. ERA5-Land Kunlik va Oylik Reanaliz (1950–2024)",
      short: "Har bir yodgorlik koordinatasi uchun zamonaviy bazaviy harorat (T_min, T_o‘rt, T_max), shamol va yog‘ingarchilik etaloni sifatida xizmat qiladi.",
      desc: "ECMWF Copernicus tomonidan yaratilgan ERA5-Land (~9 km) yer yuzasi harorati, yog‘ingarchilik va shamol tezligining ishonchli reanaliz bazasidir.",
      role: "Har bir yodgorlik uchun zamonaviy bazaviy va 4 fasllik T_min / T_max etalonini beradi."
    },
    en: {
      tag: "Climate Baseline • Copernicus ECMWF",
      title: "5. ERA5-Land Daily & Monthly Reanalysis (1950–2024)",
      short: "Provides modern baseline temperature (T_min, T_mean, T_max), wind, and precipitation calibration for each site coordinate.",
      desc: "Produced by ECMWF Copernicus at ~9 km spatial resolution, ERA5-Land offers consistent land-surface climate variables.",
      role: "Supplies site-specific modern climatology baselines and 4-season T_min / T_max extremes via Open-Meteo API."
    },
    links: [
      { label: "Copernicus ERA5-Land ↗", url: "https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land" },
      { label: "Open-Meteo ERA5 API ↗", url: "https://open-meteo.com/en/docs/historical-weather-api" }
    ]
  },
  {
    color: "#0f766e",
    uz: {
      tag: "Tuproq & Gidrologiya • ISRIC / GloFAS",
      title: "6. SoilGrids 2.0 va GloFAS Daryo Oqimi API",
      short: "SoilGrids zamonaviy tuproq xususiyatlarining model prognozlarini beradi; bonitet balli va qadimgi tuproq xulosasi chiqarilmaydi.",
      desc: "SoilGrids 0–30 sm zamonaviy tuproq xususiyatlarining fazoviy model prognozini beradi; Copernicus GloFAS daryo oqimini model qiladi. Ikkalasi qadimgi bevosita kuzatuv emas.",
      role: "Faqat source-specific metadata bilan SoilGrids model prognozlari; IDW va balandlik evristikasi alohida, bonitet hisoblanmaydi."
    },
    en: {
      tag: "Soil & Hydrology • ISRIC / GloFAS",
      title: "6. ISRIC SoilGrids 2.0 & Copernicus GloFAS River API",
      short: "Displays SoilGrids 0–30 cm model predictions for modern soil separately from GloFAS river discharge; no calibrated bonitet score is produced.",
      desc: "ISRIC SoilGrids 2.0 maps global soil properties at 0–30 cm depth, while Copernicus GloFAS simulates river basin discharge.",
      role: "Computes self-healing modelled modern-soil properties (SOC, clay/sand, pH); not a validated fertility score and snaps to the nearest river channel across a 3×3 grid."
    },
    links: [
      { label: "ISRIC SoilGrids 2.0 ↗", url: "https://soilgrids.org/" },
      { label: "Copernicus GloFAS ↗", url: "https://www.globalfloods.eu/" },
      { label: "Open-Meteo Flood API ↗", url: "https://open-meteo.com/en/docs/flood-api" }
    ]
  },
  {
    color: "#be123c",
    uz: {
      tag: "Agroekologiya & GIS • FAO / OSM / Wikidata",
      title: "7. FAO EcoCrop, OpenStreetMap va Wikidata",
      short: "FAO EcoCrop chegaralari asosida arxeobotanik ekinlar mosligini hisoblaydi; OSM Overpass va Wikidata’dan O‘zbekiston yodgorliklarini yuklaydi.",
      desc: "FAO EcoCrop ekinlarning ekologik chegaralarini belgilaydi; OpenStreetMap va Wikidata esa O‘zbekiston yodgorliklari koordinatalarini taqdim etadi.",
      role: "Ekinlar mosligini (0–100) hisoblaydi va yodgorliklar ro‘yxatini shakllantiradi."
    },
    en: {
      tag: "Agroecology & GIS • FAO / OSM / Wikidata",
      title: "7. FAO EcoCrop, OpenStreetMap & Wikidata",
      short: "Calculates archaeobotanical crop suitability and loads Uzbekistan archaeological site coordinates.",
      desc: "FAO EcoCrop defines thermal and rainfall thresholds for crops, while OpenStreetMap Overpass and Wikidata provide geospatial site data.",
      role: "Scores crop suitability (0–100) and populates site presets and GeoJSON layers."
    },
    links: [
      { label: "FAO EcoCrop / GAEZ ↗", url: "https://gaez.fao.org/" },
      { label: "OpenStreetMap Overpass ↗", url: "https://overpass-turbo.eu/" },
      { label: "Wikidata Query Service ↗", url: "https://query.wikidata.org/" }
    ]
  }
];

function tStr(key) {
  return (I18N[currentLang] && I18N[currentLang][key]) || (I18N.uz[key]) || key;
}

function translateCrop(cropStr) {
  if (currentLang !== "en" || !cropStr) return cropStr;
  return cropStr
    .replace("Bug'doy", "Wheat")
    .replace("Arpa", "Barley")
    .replace("Tariq", "Millet")
    .replace("Paxta", "Cotton")
    .replace("Uzum", "Grape");
}

function translateSiteName(nameStr) {
  if (currentLang !== "en" || !nameStr) return nameStr;
  return nameStr
    .replace("Farg'ona vodiysi", "Fergana Valley")
    .replace("Toshkent vohasi", "Tashkent Oasis")
    .replace("Samarqand / So'g'd", "Samarkand / Sogd")
    .replace("Buxoro vohasi", "Bukhara Oasis")
    .replace(/Surxondaryo \/ Baqtriya/g, "Surkhandarya / Bactria")
    .replace("Xorazm vohasi", "Khorezm Oasis");
}

// === UNIVERSAL UZ <-> EN TRANSLATION ENGINE ===
const UNIVERSAL_I18N_PAIRS = [
    ["Ochiq Manbalar", "Open Sources"],
    ["Metodologiya", "Methodology"],
    ["Sayt Haqida (Info)", "Site Info"],
    ["Ma'lumot va Metodika", "Data & Methodology"],
    ["Bo'limlar", "Sections"],

    ["Yodgorliklar Interaktiv Xaritasi (220 ta Arxeologik Obyekt)", "Interactive Sites Map (220 Archaeological Sites)"],
    ["Yodgorliklar Interaktiv Xaritasi", "Interactive Sites Map"],
    ["220 ta Arxeologik Obyekt", "220 Archaeological Sites"],
    ["220 ta yodgorlik", "220 sites"],
    ["Markerni bosing", "Click a marker"],
    ["Barchasini ko'rish", "Show All"],
    ["Barchasini ko‘rish", "Show All"],

    ["AI Tahlil & Ilmiy Maqolalar Boti (Bepul)", "AI Analysis & Scientific Papers Bot (Free)"],
    ["AI Tahlil & Ilmiy Maqolalar Boti", "AI Analysis & Scientific Papers Bot"],
    ["Tanlangan yodgorlik va hisob-kitob natijalari asosida qisqa tahliliy xulosa tuzadi hamda shu joy va paleoiqlim/arxeologiya mavzusidagi maqolalarga havolalar beradi:", "Generates a concise analytical summary from the selected site and model results, and provides paper links on this site and paleoclimate/archaeology:"],
    ["Savol yoki qo'shimcha kalit so'z (ixtiyoriy)", "Question or extra keyword (optional)"],
    ["Masalan: ceramics, irrigation, pollen, Fergana, Sogd...", "e.g. ceramics, irrigation, pollen, Fergana, Sogd..."],
    ["Mavzu yo'nalishi", "Topic / Domain"],
    ["Arxeologiya va Paleoiqlim", "Archaeology & Paleoclimate"],
    ["Tahlil va Maqolalar", "Analyze & Papers"],
    ["Tahlil natijasi chiqqach, ushbu tugmani bosing yoki avtomatik tahlil va maqolalar ro'yxatini ko'ring.", "Once analysis results appear, click this button or view the automatic analysis and paper list."],
    ["AI Tahliliy Xulosa", "AI Analytical Summary"],
    ["Ilmiy Maqolalar", "Scientific Papers"],

    ["Tanlangan yillar oralig'ida kutilmagan sovuq qish, anomal issiq yoz, yog'in yoki daryo oqimining keskin og'ishi hamda ML noaniqligi yuqori bo'lgan yillarni avtomatik ajratib ko'rsatadi:", "Automatically highlights years with unexpected cold winters, anomalous hot summers, sharp precipitation or river discharge shifts, and high ML uncertainty over the selected period:"],
    ["Tahlil bajarilgach anomaliyalar avtomatik aniqlanadi.", "Anomalies will be detected automatically once the analysis runs."],
    ["AI Tahlil & Ilmiy Maqolalar Boti (Bepul)", "AI Analysis & Scientific Papers Bot (Free)"],
    ["Tanlangan yodgorlik va hisob-kitob natijalari asosida qisqa tahliliy xulosa tuzadi hamda shu joy va paleoiqlim/arxeologiya mavzusidagi maqolalarga havolalar beradi:", "Generates a concise analytical summary from the selected site and model results, and provides paper links on this site and paleoclimate/archaeology:"],
    ["Savol yoki qo'shimcha kalit so'z (ixtiyoriy)", "Question or extra keyword (optional)"],
    ["Masalan: ceramics, irrigation, pollen, Fergana, Sogd...", "e.g. ceramics, irrigation, pollen, Fergana, Sogd..."],
    ["Mavzu yo'nalishi", "Topic / Domain"],
    ["Arxeologiya va Paleoiqlim", "Archaeology & Paleoclimate"],
    ["Tahlil va Maqolalar", "Analyze & Papers"],
    ["Tahlil natijasi chiqqach, ushbu tugmani bosing yoki avtomatik tahlil va maqolalar ro'yxatini ko'ring.", "Once analysis results appear, click this button or view the automatic analysis and paper list."],
    ["Barcha Erishilgan Natijalarni Eksport Qilish", "Export All Computed Results"],
    ["Joriy sessiyada hisoblangan ML ansambl, 4 fasl ekstremumlari, vohalararo qiyosiy tahlil, anomaliyalar va bot tahlili natijalarini yuklab oling:", "Download results computed in the current session across ML ensemble, 4-season extremes, cross-oasis comparison, anomalies, and bot analysis:"],
    ["Hozircha yuklangan natijalar holati tekshirilmoqda...", "Checking status of loaded results..."],

  ["Bug'doy", "Wheat"],
  ["Bug‘doy", "Wheat"],
  ["Arpa", "Barley"],
  ["Tariq", "Millet"],
  ["Sholi", "Rice"],
  ["Paxta", "Cotton"],
  ["Uzum", "Grape"],
  ["Qish", "Winter"],
  ["Bahor", "Spring"],
  ["Yoz", "Summer"],
  ["Kuz", "Autumn"],
  ["Dominant Ekin", "Dominant Crop"],
  ["SoilGrids model prognozi", "Soil Quality Score"],
  ["O'rtacha Yillik T / Yog'in", "Mean Annual T / Precip"],
  ["O‘rtacha Yillik T / Yog‘in", "Mean Annual T / Precip"],
  ["Daryo Oqimi", "River Discharge"],
  ["Yillik Yog'in", "Annual Precip"],
  ["Real his qilinadigan T", "Apparent Feels-Like T"],
  ["Sovuq Qish Anomaliyasi", "Cold Winter Anomaly"],
  ["Jazirama Yoz Anomaliyasi", "Hot Summer Anomaly"],
  ["Qurg'oqchil Yog'in Anomaliyasi", "Dry Precipitation Anomaly"],
  ["Yuqori Namlik Anomaliyasi", "High Moisture Anomaly"],
  ["Daryo Oqimi Og'ishi", "River Discharge Anomaly"],
  ["Alohida Iqlimiy va Gidrologik Anomaliyalar", "Distinct Climatic & Hydrological Anomalies"],
  ["Vohalararo Qiyosiy Tahlil", "Cross-Oasis Comparative Analysis"],
  ["Anomaliyalar va Bot Tahlili", "Anomalies & Bot Analysis"],
  ["Bot va Anomaliyalar: Tayyor", "Bot & Anomalies: Ready"],
  ["Bot va Anomaliyalar: Kutilmoqda", "Bot & Anomalies: Pending"]
];

function translateUniversalString(text, targetLang) {
  if (!text || typeof text !== "string") return text;
  const toEn = (targetLang === "en");
  const ordered = [...UNIVERSAL_I18N_PAIRS].sort(
    (a, b) => (toEn ? b[0].length - a[0].length : b[1].length - a[1].length)
  );
  let result = text;
  for (const [uz, en] of ordered) {
    const fromVal = toEn ? uz : en;
    const toVal = toEn ? en : uz;
    if (result.includes(fromVal)) {
      result = result.split(fromVal).join(toVal);
    }
  }
  return result;
}

function runUniversalDomSync(targetLang) {
  if (typeof document === "undefined" || !document.body) return;
  const lang = targetLang || ((typeof currentLang !== "undefined" && currentLang) ? currentLang : "uz");
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, null);
  let node;
  while ((node = walker.nextNode())) {
    const tag = node.parentElement ? node.parentElement.tagName : "";
    if (tag === "SCRIPT" || tag === "STYLE" || tag === "TEXTAREA" || tag === "INPUT") continue;
    const cur = node.nodeValue;
    if (!cur || !cur.trim()) continue;
    const upd = translateUniversalString(cur, lang);
    if (node.parentElement && node.parentElement.hasAttribute("placeholder")) {
          const ph = node.parentElement.getAttribute("placeholder");
          const phNext = translateUniversalString(ph, lang);
          if (phNext !== ph) node.parentElement.setAttribute("placeholder", phNext);
        }
        if (upd !== cur) {
      node.nodeValue = upd;
    }
  }
}

if (typeof window !== "undefined" && !window.__uzpCleanUniversalBound) {
  window.__uzpCleanUniversalBound = true;
  let syncTimer = null;
  const domObs = new MutationObserver(() => {
    clearTimeout(syncTimer);
    syncTimer = setTimeout(() => {
      const lang = (typeof currentLang !== "undefined" && currentLang) ? currentLang : "uz";
      runUniversalDomSync(lang);
    }, 70);
  });
  window.addEventListener("DOMContentLoaded", () => {
    if (document.body) {
      domObs.observe(document.body, { childList: true, subtree: true });
      const lang = (typeof currentLang !== "undefined" && currentLang) ? currentLang : "uz";
      runUniversalDomSync(lang);
    }
  });
}
// === END UNIVERSAL UZ <-> EN TRANSLATION ENGINE ===

function applyLangToDom() {
  document.documentElement.lang = currentLang;
  document.querySelectorAll("[data-t]").forEach(el => {
    const k = el.getAttribute("data-t");
    if (I18N[currentLang] && I18N[currentLang][k] !== undefined) {
      el.innerText = I18N[currentLang][k];
    }
  });
  const phMap = {
    wFbAuthor: "ph_author",
    wFbText: "ph_wtext",
    fbAuthor: "ph_fbauthor",
    fbText: "ph_fbtext"
  };
  Object.entries(phMap).forEach(([id, key]) => {
    const el = document.getElementById(id);
    if (el) el.placeholder = tStr(key);
  });
  if (lastAnalysisData) renderAnalysisData(lastAnalysisData);
  if (lastCompareData) renderCompareData(lastCompareData);
  if (lastFeedbackItems) renderFeedbackItems(lastFeedbackItems);
  if (document.getElementById("sourcesView").style.display === "block") renderSourcesCards();
  if (document.getElementById("sourceSingleView").style.display === "block" && activeSourceIdx !== null) {
    showSourceDetail(activeSourceIdx);
  }
}

function regionLabel(regionId) {
  const region = (REGION_CATALOG.regions || []).find(r => r.id === regionId || (r.site_registry_legacy_ids || []).includes(regionId));
  return region ? ((region.name && region.name[currentLang]) || region.id) : regionId;
}

function regionFilterIds(regionId) {
  const region = (REGION_CATALOG.regions || []).find(r => r.id === regionId);
  return region ? [region.id, ...(region.site_registry_legacy_ids || [])] : [regionId];
}

function renderRegionFilter() {
  const select = document.getElementById("cmpRegionFilter");
  if (!select) return;
  const previous = select.value || "all";
  const allLabel = currentLang === "en" ? "All regions / unassigned" : "Barcha hududlar / tasniflanmagan";
  select.innerHTML = `<option value="all">${allLabel}</option>` +
    (REGION_CATALOG.regions || []).map(r => `<option value="${r.id}">${regionLabel(r.id)}</option>`).join("");
  select.value = [...select.options].some(o => o.value === previous) ? previous : "all";
}

function occupationFilterFromControls() {
  const convention = document.getElementById("cmpOccupationConvention")?.value || "";
  const startText = document.getElementById("cmpOccupationStart")?.value || "";
  const endText = document.getElementById("cmpOccupationEnd")?.value || "";
  const status = document.getElementById("cmpFilterStatus");
  if (!convention && !startText && !endText) {
    if (status) status.textContent = "";
    return null;
  }
  if (!convention || !startText || !endText) {
    if (status) status.textContent = currentLang === "en"
      ? "Enter the date convention and both occupation interval bounds."
      : "Sana usuli va mashg‘ulot oralig‘ining ikkala chegarasini kiriting.";
    return undefined;
  }
  const start = Number(startText), end = Number(endText);
  const toAxis = (year) => {
    if (!Number.isFinite(year)) return null;
    if (convention === "BCE" && Number.isInteger(year) && year >= 1) return 1 - year;
    if (convention === "CE" && Number.isInteger(year) && year >= 1) return year;
    if (convention === "cal_yr_BP") return 1950 - year;
    return null;
  };
  const startAxis = toAxis(start), endAxis = toAxis(end);
  if (startAxis === null || endAxis === null || startAxis > endAxis) {
    if (status) status.textContent = currentLang === "en"
      ? "Invalid occupation interval. BCE/CE uses whole years from 1 (no year 0); start must be older than end."
      : "Mashg‘ulot oralig‘i noto‘g‘ri. BCE/CE 1-yildan boshlanadi (0-yil yo‘q); boshlanish tugashdan qadimiy bo‘lishi kerak.";
    return undefined;
  }
  if (status) status.textContent = "";
  return {
    convention,
    start,
    end,
    bp_reference_year: 1950,
    startAxis,
    endAxis
  };
}

function siteMatchesOccupationFilter(site, filter) {
  const chronology = site.occupation_chronology || {};
  return (chronology.phases || []).some(phase => {
    if (phase.status !== "documented" || !phase.date_range) return false;
    const interval = phase.date_range;
    const phaseConvention = interval.convention;
    const convert = year => {
      if (!Number.isFinite(Number(year))) return null;
      const value = Number(year);
      if (phaseConvention === "BCE" && Number.isInteger(value) && value >= 1) return 1 - value;
      if (phaseConvention === "CE" && Number.isInteger(value) && value >= 1) return value;
      if (phaseConvention === "cal_yr_BP") return Number(interval.bp_reference_year || 1950) - value;
      return null;
    };
    const older = convert(interval.start), younger = convert(interval.end);
    const olderUncertainty = Number(interval.start_uncertainty || 0);
    const youngerUncertainty = Number(interval.end_uncertainty || 0);
    if (older === null || younger === null || older > younger ||
        !Number.isFinite(olderUncertainty) || !Number.isFinite(youngerUncertainty) ||
        olderUncertainty < 0 || youngerUncertainty < 0) return false;
    return older - olderUncertainty <= filter.endAxis &&
      younger + youngerUncertainty >= filter.startAxis;
  });
}

function syncOasisPeriodToMain() {
  const start=document.getElementById("cmpClimateStart"),end=document.getElementById("cmpClimateEnd");
  const status=document.getElementById("cmpClimatePeriodStatus");
  if(!start||!end)return;
  if(!start.value||!end.value){
    syncOasisPeriodFromMain();
    if(status)status.textContent=currentLang==="en"?"Enter both years to change the comparison period.":"Taqqoslash davrini o‘zgartirish uchun ikkala yilni ham kiriting.";
    return;
  }
  const pairs=[["cmpClimateStart","start"],["cmpClimateStartEra","startEra"],["cmpClimateEnd","end"],["cmpClimateEndEra","endEra"]];
  pairs.forEach(([sourceId,targetId])=>{
    const source=document.getElementById(sourceId),target=document.getElementById(targetId);
    if(source&&target)target.value=source.value;
  });
  if(status)status.textContent=currentLang==="en"?"Period synchronized with site analysis.":"Davr asosiy nuqta tahlili bilan sinxronlandi.";
  if(typeof renderCompareSiteOptions==="function")renderCompareSiteOptions();
}
function syncOasisPeriodFromMain() {
  const pairs=[["start","cmpClimateStart"],["startEra","cmpClimateStartEra"],["end","cmpClimateEnd"],["endEra","cmpClimateEndEra"]];
  pairs.forEach(([sourceId,targetId])=>{
    const source=document.getElementById(sourceId),target=document.getElementById(targetId);
    if(source&&target)target.value=source.value;
  });
}
function renderCompareSiteOptions() {
  const select = document.getElementById("cmpSiteSelect");
  const regionSelect = document.getElementById("cmpRegionFilter");
  if (!select) return;
  const filter = regionSelect ? regionSelect.value : "all";
  const regionMode = document.getElementById("cmpRegionMode")?.value || "candidate";
  const occupationFilter = occupationFilterFromControls();
  const previous = select.value;
  const entries = Object.entries(PRESETS).filter(([key, site]) => {
    if (key !== site.site_id) return false;
    if (filter !== "all") {
      const geography = site.geography || {};
      const filterIds = regionFilterIds(filter);
      if (regionMode === "confirmed") {
        if (!(geography.confirmed_region_ids || []).some(id => filterIds.includes(id))) return false;
      } else if (!(site.candidate_region_ids || []).some(id => filterIds.includes(id))) return false;
    }
    if (occupationFilter === undefined) return false;
    if (occupationFilter && !siteMatchesOccupationFilter(site, occupationFilter)) return false;
    return true;
  });
  select.innerHTML = "";
  entries.forEach(([key, site]) => {
    const geography = site.geography || {};
    const status = geography.status === "confirmed"
      ? (currentLang === "en" ? "confirmed" : "tasdiqlangan")
      : geography.status === "candidate"
        ? (currentLang === "en" ? "candidate only" : "faqat nomzod")
        : (currentLang === "en" ? "unassigned / review" : "tasniflanmagan / tekshiruv");
    const option = document.createElement("option");
    option.value = key;
    option.textContent = site.name + " — " + status;
    select.appendChild(option);
  });
  if (entries.some(([key]) => key === previous)) select.value = previous;
  if (occupationFilter && entries.length === 0) {
    const status = document.getElementById("cmpFilterStatus");
    if (status) status.textContent = currentLang === "en"
      ? "No selected-registry sites have documented occupation phases overlapping this interval. Unresolved chronology is not inferred."
      : "Ushbu oralig‘iga mos hujjatlashtirilgan mashg‘ulot bosqichi yo‘q. Noma’lum xronologiya taxmin qilinmaydi.";
  } else if (filter !== "all" && entries.length === 0) {
    const status = document.getElementById("cmpFilterStatus");
    if (status) status.textContent = regionMode === "confirmed"
      ? (currentLang === "en"
        ? "No site has verified membership for this region; candidate screening is not treated as confirmation."
        : "Bu hudud uchun tasdiqlangan mansublik yo‘q; nomzod tekshiruvi tasdiq hisoblanmaydi.")
      : (currentLang === "en"
        ? "No site falls in the catalog's coarse candidate screen for this region."
        : "Bu hudud uchun katalogdagi qo‘pol nomzod chegarasiga tushadigan sayt yo‘q.");
  }
  renderSiteClassificationDetails();
}

function renderSiteClassificationDetails() {
  const box = document.getElementById("siteClassificationDetails");
  const select = document.getElementById("cmpSiteSelect");
  if (!box || !select) return;
  const site = PRESETS[select.value];
  if (!site) {
    box.textContent = currentLang === "en"
      ? "Site identity, geographic review status, source citation, and occupation chronology are shown here."
      : "Yodgorlik identifikatori, hududiy tekshiruv holati, manba va mashg‘ulot xronologiyasi shu yerda ko‘rsatiladi.";
    return;
  }
  const geography = site.geography || {};
  const confirmed = (geography.confirmed_region_ids || [])
    .map(regionId => regionLabel(regionId)).join(", ") || (currentLang === "en" ? "none" : "yo‘q");
  const candidates = (geography.candidate_regions || [])
    .map(region => `${regionLabel(region.region_id)} (${region.level}; ${currentLang === "en" ? "candidate only" : "faqat nomzod"})`)
    .join(", ") || (currentLang === "en" ? "none" : "yo‘q");
  const source = geography.source || {};
  const reference = source.reference || (currentLang === "en" ? "No citation supplied" : "Havola berilmagan");
  const chronology = site.occupation_chronology || {};
  const phaseCount = (chronology.phases || []).length;
  box.textContent = [
    `ID: ${site.site_id} (legacy ${site.legacy_master_site_id})`,
    `${currentLang === "en" ? "Confirmed regions" : "Tasdiqlangan hududlar"}: ${confirmed}`,
    `${currentLang === "en" ? "Candidate regions" : "Nomzod hududlar"}: ${candidates}`,
    `${currentLang === "en" ? "Geographic status" : "Hudud holati"}: ${geography.status || "unassigned"}; citation ${geography.citation_status || "unverified"}`,
    `${currentLang === "en" ? "Source reference" : "Manba"}: ${reference}`,
    `${currentLang === "en" ? "Occupation chronology" : "Mashg‘ulot xronologiyasi"}: ${chronology.status || "unresolved"} (${phaseCount} ${currentLang === "en" ? "documented phases" : "bosqich"})`
  ].join(" · ");
}

function updateGlobalNavLabels(lang) {
  document.querySelectorAll(".uzp-global-links [data-nav-uz][data-nav-en]").forEach(function (item) {
    item.textContent = lang === "en" ? item.dataset.navEn : item.dataset.navUz;
  });
}

function setLang(lang) {
  currentLang = lang;
  localStorage.setItem("uzpaleoclim_lang", lang);
  document.getElementById("btnLangUz").style.background = lang === "uz" ? "#f59e0b" : "transparent";
  document.getElementById("btnLangUz").style.color = lang === "uz" ? "#0f172a" : "#e2e8f0";
  document.getElementById("btnLangEn").style.background = lang === "en" ? "#f59e0b" : "transparent";
  document.getElementById("btnLangEn").style.color = lang === "en" ? "#0f172a" : "#e2e8f0";
  applyLangToDom();
  updateGlobalNavLabels(lang);
  renderRegionFilter();
  renderCompareSiteOptions();
}

function setWorkspacePageState(section, title) {
  const heading = document.querySelector(".uzp-topbar-title");
  if (heading && title) heading.textContent = title;
  document.querySelectorAll("#uzpSidebar .sb-link[data-uzp-section]").forEach(button => {
    if (button.dataset.uzpSection === section) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  });
}

let activeSourceIdx = null;
function renderSourcesCards() {
  const grid = document.getElementById("interactiveSrcGrid");
  if (!grid) return;
  grid.innerHTML = OPEN_SOURCES_DATA.map((s, idx) => {
    const loc = s[currentLang] || s.uz;
    return `<div class="src-item" role="button" tabindex="0" aria-label="${loc.title}" onclick="showSourceDetail(${idx})" style="border-left-color:${s.color}; cursor:pointer;">
      <div style="display:flex; justify-content:space-between; align-items:center;">
        <span class="src-tag">${loc.tag}</span>
        <span style="font-size:11.5px; color:#1d4ed8; font-weight:600;">${tStr("card_link_lbl")}</span>
      </div>
      <h5>${loc.title}</h5>
      <p>${loc.short}</p>
    </div>`;
  }).join("");
  grid.querySelectorAll(".src-item").forEach(card => {
    card.addEventListener("keydown", event => {
      if (event.key === "Enter" || event.key === " ") { event.preventDefault(); card.click(); }
    });
  });
}

function showSourceDetail(idx) {
  activeSourceIdx = idx;
  const s = OPEN_SOURCES_DATA[idx];
  if (!s) return;
  const loc = s[currentLang] || s.uz;
  document.getElementById("welcomeView").style.display = "none";
  document.getElementById("sourcesView").style.display = "none";
  document.getElementById("analysisView").style.display = "none";
  document.getElementById("sourceSingleView").style.display = "block";
  document.getElementById("ssTag").innerText = loc.tag;
  document.getElementById("ssTitle").innerText = loc.title;
  document.getElementById("ssDesc").innerText = loc.desc;
  document.getElementById("ssRole").innerText = loc.role;
  document.getElementById("ssRoleBox").style.borderLeftColor = s.color;
  setWorkspacePageState("sources", loc.title);
  document.getElementById("ssLinks").innerHTML = s.links.map(l =>
    `<a href="${l.url}" target="_blank" rel="noopener noreferrer" style="display:inline-flex; align-items:center; gap:8px; background:${s.color}; color:#fff; text-decoration:none; padding:11px 18px; border-radius:9px; font-size:13.5px; font-weight:600;">${l.label}</a>`
  ).join("");
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function openSourcesView() {
  const welcome = document.getElementById("welcomeView");
  const analysis = document.getElementById("analysisView");
  const sources = document.getElementById("sourcesView");
  const detail = document.getElementById("sourceSingleView");
  if (welcome) welcome.style.display = "none";
  if (analysis) analysis.style.display = "none";
  if (detail) detail.style.display = "none";
  if (sources) sources.style.display = "block";
  if (typeof renderSourcesCards === "function") renderSourcesCards();
  if (typeof window.uzpCloseAllSidebars === "function") window.uzpCloseAllSidebars();
  setWorkspacePageState("sources", currentLang === "en" ? "Open data sources" : "Ochiq ma’lumot manbalari");
  window.scrollTo({ top: 0, behavior: "smooth" });
}
</script>
<script>
// === CLEAR OLD CACHE & CONNECT SITES TO OPENSTREETMAP (OSM) ===
(function () {
  const CACHE_VER = "1797020347";
  try {
    if (window.caches && caches.keys) {
      caches.keys().then((keys) => keys.forEach((k) => caches.delete(k)));
    }
  } catch (e) {}

  function ensureOsmLayerAndSites(mapObj, sitesList) {
    if (!mapObj || typeof L === "undefined") return;
    let hasOsm = false;
    mapObj.eachLayer((layer) => {
      if (layer && layer._url && String(layer._url).includes("openstreetmap.org")) {
        hasOsm = true;
      }
    });
    if (!hasOsm) {
      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png?v=" + CACHE_VER, {
        maxZoom: 19,
        attribution: "&copy; OpenStreetMap contributors"
      }).addTo(mapObj);
    }
    if (Array.isArray(sitesList) && sitesList.length) {
      const pts = [];
      sitesList.forEach((s) => {
        const lat = Number(s.lat ?? s.latitude);
        const lon = Number(s.lon ?? s.longitude);
        if (Number.isFinite(lat) && Number.isFinite(lon)) {
          pts.push([lat, lon]);
          const label = s.name || s.site || "Site";
          L.circleMarker([lat, lon], { radius: 5, weight: 1.5, fillOpacity: 0.85 })
            .bindPopup(`<strong>${label}</strong><br/>OSM: ${lat.toFixed(4)}, ${lon.toFixed(4)}`)
            .addTo(mapObj);
        }
      });
      if (pts.length) {
        mapObj.fitBounds(pts, { padding: [24, 24] });
      }
    }
  }

  window.addEventListener("DOMContentLoaded", () => {
    const candidateMap = window.map || window.sitesMap || window.leafletMap || null;
    const candidateSites = window.MASTER_220_SITES || window.UZB_SITES || window.allSites || null;
    if (candidateMap) {
      ensureOsmLayerAndSites(candidateMap, candidateSites);
    }
  });
})();
// === END CLEAR OLD CACHE & OSM CONNECTION ===
</script>
<script>
(function () {
  if (window.__uzpOsmCleanInit) return;
  window.__uzpOsmCleanInit = true;

  function findMap() {
    if (typeof L === "undefined") return null;
    for (var k in window) {
      try {
        var v = window[k];
        if (v && typeof v.eachLayer === "function" && typeof v.setView === "function") {
          return v;
        }
      } catch (e) {}
    }
    return null;
  }

  function bindToMap(sites) {
    var mapObj = findMap();
    if (!mapObj || mapObj.__uzpOsmDone) return;
    mapObj.__uzpOsmDone = true;

    var hasOsm = false;
    mapObj.eachLayer(function (layer) {
      if (layer && layer._url && String(layer._url).indexOf("openstreetmap.org") !== -1) {
        hasOsm = true;
      }
    });
    if (!hasOsm) {
      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: "&copy; OpenStreetMap contributors"
      }).addTo(mapObj);
    }

    if (Array.isArray(sites) && sites.length) {
      var group = L.layerGroup().addTo(mapObj);
      var bounds = [];
      sites.forEach(function (s) {
        var lat = Number(s.lat != null ? s.lat : s.latitude);
        var lon = Number(s.lon != null ? s.lon : s.longitude);
        if (Number.isFinite(lat) && Number.isFinite(lon)) {
          bounds.push([lat, lon]);
          var title = String(s.name || s.site || "Site").replace(/[&<>"]/g, function (c) {
            return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c];
          });
          var status = String((s.geography && s.geography.status) || "unassigned");
          var reference = String((s.geography && s.geography.source && s.geography.source.reference) || "No verifiable citation")
            .replace(/[&<>"]/g, function (c) {
              return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c];
            });
          L.circleMarker([lat, lon], { radius: 4.5, weight: 1.4, fillOpacity: 0.85 })
            .bindPopup("<strong>" + title + "</strong><br/>" + lat.toFixed(4) + ", " + lon.toFixed(4) +
              "<br/>" + status + "<br/>" + reference)
            .addTo(group);
        }
      });
      if (bounds.length) {
        try { mapObj.fitBounds(bounds, { padding: [20, 20] }); } catch (e) {}
      }
    }
  }

  fetch("/api/site_registry?v=" + Date.now())
    .then(function (r) { return r.ok ? r.json() : null; })
    .then(function (d) {
      var list = d && Array.isArray(d.sites) ? d.sites : [];
      var tries = 0;
      var iv = setInterval(function () {
        tries++;
        bindToMap(list);
        if (findMap() && findMap().__uzpOsmDone || tries > 30) clearInterval(iv);
      }, 400);
    })
    .catch(function () {});

  fetch("/api/scientific_sources?v=" + Date.now())
    .then(function (r) { return r.ok ? r.json() : null; })
    .then(function (d) {
      var points = d && Array.isArray(d.points) ? d.points : [];
      var tries = 0;
      var iv = setInterval(function () {
        tries++;
        var mapObj = findMap();
        if (!mapObj) {
          if (tries > 30) clearInterval(iv);
          return;
        }
        clearInterval(iv);
        var group = L.layerGroup().addTo(mapObj);
        points.forEach(function (point) {
          if (!Number.isFinite(Number(point.lat)) || !Number.isFinite(Number(point.lon))) return;
          var title = String(point.name || point.source_id).replace(/[&<>"]/g, function (c) {
            return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c];
          });
          var doi = String(point.doi || "").replace(/[&<>"]/g, function (c) {
            return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c];
          });
          L.circleMarker([Number(point.lat), Number(point.lon)], {
            radius: 7,
            color: "#7c2d12",
            fillColor: "#f97316",
            weight: 2,
            fillOpacity: 0.9
          })
            .bindPopup("<strong>" + title + "</strong><br/>" +
              point.period + "<br/>Proxies: " + (point.proxies || []).join(", ") +
              "<br/>DOI: " + doi +
              "<br/>Status: " + point.source_status +
              "<br/><a href='" + point.source_url + "' target='_blank'>Open source</a>")
            .addTo(group);
        });
      }, 400);
    })
    .catch(function () {});
})();
</script>
<script>
function openAnalysis() {
  document.getElementById("welcomeView").style.display = "none";
  document.getElementById("sourcesView").style.display = "none";
  document.getElementById("sourceSingleView").style.display = "none";
  document.getElementById("analysisView").style.display = "block";
  document.querySelectorAll("#analysisView .uzp-route-hidden").forEach(el => el.classList.remove("uzp-route-hidden"));
  setWorkspacePageState("analysis", currentLang === "en" ? "Analysis studio" : "Ilmiy tahlil");
  window.scrollTo({ top: 0, behavior: "smooth" });
  if (!window.__uzpacAnalysisInitialized) {
    window.__uzpacAnalysisInitialized = true;
    renderCompareChips();
    loadFeedback();
    document.getElementById("outputArea").style.display = "none";
  }
}

function showWelcome() {
  document.getElementById("analysisView").style.display = "none";
  document.getElementById("sourcesView").style.display = "none";
  document.getElementById("sourceSingleView").style.display = "none";
  document.getElementById("welcomeView").style.display = "flex";
  setWorkspacePageState("top", currentLang === "en" ? "Overview" : "Bosh sahifa");
  loadFeedback();
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function applyPreset() {
  const k = document.getElementById("preset").value;
  if (!PRESETS[k]) {
    document.getElementById("siteName").value = "";
    document.getElementById("lat").value = "";
    document.getElementById("lon").value = "";
    return;
  }
  if (PRESETS[k]) {
    const p = PRESETS[k];
    document.getElementById("siteName").value = p.name;
    document.getElementById("lat").value = p.lat;
    document.getElementById("lon").value = p.lon;
    const out = document.getElementById("outputArea");
    if (out) out.style.display = "none";
    const titleEl = document.getElementById("resTitle");
    if (titleEl) {
      const disp = typeof translateSiteName === "function" ? translateSiteName(p.name) : p.name;
      titleEl.innerText = `${disp} (${p.lat}°N, ${p.lon}°E)`;
    }
  }
}

function switchTab(t) {
  document.getElementById("btnTab1").className = "tab-btn" + (t === 1 ? " active" : "");
  document.getElementById("btnTab2").className = "tab-btn" + (t === 2 ? " active" : "");
  document.getElementById("btnTab3").className = "tab-btn" + (t === 3 ? " active" : "");
  document.getElementById("tab1Wrap").style.display = (t === 1 || t === 3) ? "block" : "none";
  document.getElementById("tab2Wrap").style.display = (t === 2 || t === 3) ? "block" : "none";
}

function drawLineChart(svgId, labels, s1, s2, c1, c2, l1, l2) {
  const svg = document.getElementById(svgId);
  const w = 420, h = 185, padL = 40, padR = 14, padT = 22, padB = 26;
  const all = s1.concat(s2);
  let minV = Math.min(...all), maxV = Math.max(...all);
  if (maxV - minV < 0.5) { minV -= 0.5; maxV += 0.5; }
  const xStep = (w - padL - padR) / Math.max(labels.length - 1, 1);
  const yScale = v => padT + (h - padT - padB) * (1 - (v - minV) / (maxV - minV));
  let p1 = "", p2 = "", dots = "";
  const labelEvery = Math.max(1, Math.ceil(labels.length / 8));
  labels.forEach((yr, i) => {
    const x = padL + i * xStep;
    const y1 = yScale(s1[i]), y2 = yScale(s2[i]);
    p1 += (i === 0 ? "M" : "L") + x.toFixed(1) + "," + y1.toFixed(1) + " ";
    p2 += (i === 0 ? "M" : "L") + x.toFixed(1) + "," + y2.toFixed(1) + " ";
    dots += `<circle cx="${x.toFixed(1)}" cy="${y1.toFixed(1)}" r="3.2" fill="${c1}"><title>${yr} CE | ${l1}: ${s1[i].toFixed(2)}</title></circle>`;
    dots += `<circle cx="${x.toFixed(1)}" cy="${y2.toFixed(1)}" r="3.2" fill="${c2}"><title>${yr} CE | ${l2}: ${s2[i].toFixed(2)}</title></circle>`;
    if (i % labelEvery === 0 || i === labels.length - 1) {
      dots += `<text x="${x.toFixed(1)}" y="${h - 7}" font-size="9.5" fill="#475569" text-anchor="middle">${yr}</text>`;
    }
  });
  svg.innerHTML = `<line x1="${padL}" y1="${padT}" x2="${padL}" y2="${h-padB}" stroke="#cbd5e1"/><line x1="${padL}" y1="${h-padB}" x2="${w-padR}" y2="${h-padB}" stroke="#cbd5e1"/><text x="5" y="${padT+6}" font-size="10" fill="#64748b">${maxV.toFixed(1)}</text><text x="5" y="${h-padB}" font-size="10" fill="#64748b">${minV.toFixed(1)}</text><path d="${p1}" fill="none" stroke="${c1}" stroke-width="2.1"/><path d="${p2}" fill="none" stroke="${c2}" stroke-width="2.1" stroke-dasharray="4,2"/>${dots}<rect x="${padL+6}" y="4" width="9" height="4" fill="${c1}"/><text x="${padL+18}" y="10" font-size="10" fill="#334155">${l1}</text><rect x="${padL+145}" y="4" width="9" height="4" fill="${c2}"/><text x="${padL+157}" y="10" font-size="10" fill="#334155">${l2}</text>`;
}

let lastAnalysisData = null;

function detectAndRenderAnomalies(data) {
  const box = document.getElementById("anomalyListBox");
  if (!box || !data || !data.ml_records || !data.ml_records.length) return;
  const ml = data.ml_records;
  const sn = data.season_records || [];
  const isEn = currentLang === "en";
  const reportDate = new Date().toLocaleDateString(isEn ? "en-GB" : "uz-UZ");
  const anomalies = [];

  const mean = arr => arr.reduce((a, b) => a + b, 0) / Math.max(arr.length, 1);
  const std = (arr, m) => Math.sqrt(arr.reduce((a, b) => a + Math.pow(b - m, 2), 0) / Math.max(arr.length, 1));
  const findMlByYear = yr => ml.find(r => r.year_CE === yr) || ml[0];

  if (sn.length) {
    const wMins = sn.map(r => r.Qish_min);
    const wM = mean(wMins), wS = std(wMins, wM);
    const minWRow = sn.reduce((best, r) => r.Qish_min < best.Qish_min ? r : best, sn[0]);
    if (minWRow.Qish_min <= wM - 0.8 * wS || minWRow.Qish_min < -2.0) {
      const mRow = findMlByYear(minWRow.year_CE);
      anomalies.push({
        type: isEn ? "Unexpected Cold Winter" : "Kutilmagan Sovuq Qish",
        year: reportCalendarYear(minWRow),
        detail: isEn
          ? `Winter min reached ${minWRow.Qish_min}°C (season mean ${wM.toFixed(1)}°C).`
          : `Qish minimal harorati ${minWRow.Qish_min}°C ga tushgan (davr o‘rtachasi ${wM.toFixed(1)}°C).`,
        reason: isEn
          ? `Likely driven by cold air advection / cooling signal (ensemble mean T ${mRow.Ensemble_T_C.toFixed(2)}°C, spread ±${mRow.Uncertainty_C.toFixed(2)}°C).`
          : `Sovuq havo massalari kirib kelishi yoki termik proksi pasayishi bilan bog‘liq (shu yil ansambl T: ${mRow.Ensemble_T_C.toFixed(2)}°C, ±${mRow.Uncertainty_C.toFixed(2)}°C).`,
        color: "#0284c7",
        bg: "#eff6ff"
      });
    }

    const yMaxs = sn.map(r => r.Yoz_max);
    const yM = mean(yMaxs), yS = std(yMaxs, yM);
    const maxYRow = sn.reduce((best, r) => r.Yoz_max > best.Yoz_max ? r : best, sn[0]);
    if (maxYRow.Yoz_max >= yM + 0.8 * yS || maxYRow.Yoz_max > 35.0) {
      const mRow = findMlByYear(maxYRow.year_CE);
      anomalies.push({
        type: isEn ? "Extreme Hot Summer" : "Anomal Issiq Yoz",
        year: reportCalendarYear(maxYRow),
        detail: isEn
          ? `Summer max reached ${maxYRow.Yoz_max}°C (season mean ${yM.toFixed(1)}°C).`
          : `Yoz maksimal harorati ${maxYRow.Yoz_max}°C ga yetgan (davr o‘rtachasi ${yM.toFixed(1)}°C).`,
        reason: isEn
          ? `Associated with warm thermal regime and summer heat buildup (feels-like ${mRow.Ensemble_Feels_C.toFixed(2)}°C, precip ${mRow.Ensemble_P_mm.toFixed(1)} mm).`
          : `Yozgi radiatsion isish va nisbatan quruqroq sharoit bilan bog‘liq (his qilinadigan T: ${mRow.Ensemble_Feels_C.toFixed(2)}°C, yog‘in: ${mRow.Ensemble_P_mm.toFixed(1)} mm).`,
        color: "#dc2626",
        bg: "#fef2f2"
      });
    }
  }

  const ps = ml.map(r => r.Ensemble_P_mm);
  const pM = mean(ps), pS = std(ps, pM);
  const dryRow = ml.reduce((best, r) => r.Ensemble_P_mm < best.Ensemble_P_mm ? r : best, ml[0]);
  const wetRow = ml.reduce((best, r) => r.Ensemble_P_mm > best.Ensemble_P_mm ? r : best, ml[0]);

  if (pS > 0.2 && dryRow.Ensemble_P_mm <= pM - 0.9 * pS) {
    anomalies.push({
      type: isEn ? "Dry Precipitation Anomaly" : "Qurg‘oqchil Yog‘in Anomaliyasi",
      year: reportCalendarYear(dryRow),
      detail: isEn
        ? `Precipitation dropped to ${dryRow.Ensemble_P_mm.toFixed(1)} mm vs ${pM.toFixed(1)} mm mean.`
        : `Yog‘ingarchilik ${dryRow.Ensemble_P_mm.toFixed(1)} mm gacha pasaygan (o‘rtacha ${pM.toFixed(1)} mm).`,
      reason: isEn
        ? `Reflects weaker moisture transport / drier speleothem-proxy signal and river flow of ${dryRow.River_Q_m3s.toFixed(1)} m³/s.`
        : `Namlik oqimining zaiflashuvi / quruqroq proksi signali bilan bog‘liq; shu yil daryo oqimi ${dryRow.River_Q_m3s.toFixed(1)} m³/s bo‘lgan.`,
      color: "#d97706",
      bg: "#fffbeb"
    });
  }
  if (pS > 0.2 && wetRow.Ensemble_P_mm >= pM + 0.9 * pS) {
    anomalies.push({
      type: isEn ? "High Moisture Anomaly" : "Yuqori Namlik Anomaliyasi",
      year: reportCalendarYear(wetRow),
      detail: isEn
        ? `Precipitation rose to ${wetRow.Ensemble_P_mm.toFixed(1)} mm vs ${pM.toFixed(1)} mm mean.`
        : `Yog‘ingarchilik ${wetRow.Ensemble_P_mm.toFixed(1)} mm gacha ko‘tarilgan (o‘rtacha ${pM.toFixed(1)} mm).`,
      reason: isEn
        ? `Reflects stronger westerly moisture inflow / wetter proxy anomaly and river flow of ${wetRow.River_Q_m3s.toFixed(1)} m³/s.`
        : `Nam havo oqimining kuchayishi / namroq proksi signali bilan bog‘liq; shu yil daryo oqimi ${wetRow.River_Q_m3s.toFixed(1)} m³/s bo‘lgan.`,
      color: "#2563eb",
      bg: "#eff6ff"
    });
  }

  const qs = ml.map(r => r.River_Q_m3s);
  const qM = mean(qs), qS = std(qs, qM);
  const lowQRow = ml.reduce((best, r) => r.River_Q_m3s < best.River_Q_m3s ? r : best, ml[0]);
  if (qS > 0.5 && lowQRow.River_Q_m3s <= qM - 0.9 * qS) {
    anomalies.push({
      type: isEn ? "Low River Discharge" : "Daryo Oqimining Keskin Kamayishi",
      year: reportCalendarYear(lowQRow),
      detail: isEn
        ? `River flow fell to ${lowQRow.River_Q_m3s.toFixed(1)} m³/s vs ${qM.toFixed(1)} m³/s mean.`
        : `Daryo oqimi ${lowQRow.River_Q_m3s.toFixed(1)} m³/s gacha kamaygan (o‘rtacha ${qM.toFixed(1)} m³/s).`,
      reason: isEn
        ? `Driven by lower basin precipitation (${lowQRow.Ensemble_P_mm.toFixed(1)} mm) and reduced upstream runoff.`
        : `Havzadagi kamroq yog‘ingarchilik (${lowQRow.Ensemble_P_mm.toFixed(1)} mm) va yuqori oqim suvining kamayishi bilan bog‘liq.`,
      color: "#7c3aed",
      bg: "#f5f3ff"
    });
  }

  const uncRow = ml.reduce((best, r) => r.Uncertainty_C > best.Uncertainty_C ? r : best, ml[0]);
  if (uncRow.Uncertainty_C > 0.35) {
    anomalies.push({
      type: isEn ? "High ML Spread (±σ)" : "ML Ansamblda Yuqori Noaniqlik (±σ)",
      year: reportCalendarYear(uncRow),
      detail: isEn
        ? `Ensemble spread reached ±${uncRow.Uncertainty_C.toFixed(2)}°C (RF/GBR/GPR dispersion).`
        : `Model tafovuti ±${uncRow.Uncertainty_C.toFixed(2)}°C ga yetgan (RF, GBR va GPR algoritmlari farqi).`,
      reason: isEn
        ? `Caused by stronger proxy/forcing variability in this year, increasing divergence among the Top-3 ML models.`
        : `Shu yildagi proksi yoki tashqi forse (quyosh/vulqon/namlik) signallarining keskin o‘zgarishi modellarda tafovutni oshirgan.`,
      color: "#0f766e",
      bg: "#f0fdfa"
    });
  }

  // Do not infer causes from statistical co-occurrence or model spread.
  anomalies.forEach(function (item) {
    item.reason = isEn
      ? "Descriptive threshold flag only. It does not identify a causal mechanism or establish an independently validated climate event."
      : "Faqat tavsifiy chegara belgisi. U sabab mexanizmini aniqlamaydi va mustaqil tasdiqlangan iqlimiy hodisani anglatmaydi.";
  });

  if (!anomalies.length) {
    box.innerHTML = `<div style="font-size:13px; color:#334155;">${isEn ? "No sharp anomalies exceeded thresholds in this period." : "Ushbu davrda keskin chegaradan chiqqan anomaliya aniqlanmadi."}</div>`;
    return;
  }

  const reasonLbl = isEn ? "Interpretation limit:" : "Talqin cheklovi:";
  box.innerHTML = anomalies.map(a => `
    <div style="background:${a.bg}; border:1px solid #e2e8f0; border-left:4px solid ${a.color}; border-radius:10px; padding:11px 13px; display:flex; flex-direction:column; justify-content:space-between; gap:6px;">
      <div>
        <div style="display:flex; justify-content:space-between; align-items:center; gap:6px; margin-bottom:4px;">
          <b style="font-size:13px; color:#0f172a;">${a.type}</b>
          <span style="font-size:11.5px; font-weight:700; color:${a.color}; background:#fff; padding:2px 8px; border-radius:8px; border:1px solid #e2e8f0;">${a.year}</span>
        </div>
        <div style="font-size:12.5px; color:#334155; line-height:1.45;">${a.detail}</div>
      </div>
      <div style="font-size:12px; color:#1e293b; background:rgba(255,255,255,.75); padding:7px 9px; border-radius:7px; border:1px dashed #cbd5e1; line-height:1.4;">
        <b>${reasonLbl}</b> ${a.reason}
      </div>
    </div>
  `).join("");
}


function refreshExportPanel() {
  const sumBox = document.getElementById("exportStatusSummary");
  const linksBox = document.getElementById("exportFileLinks");
  if (!sumBox || !linksBox) return;
  const isEn = currentLang === "en";

  const hasSite = !!(lastAnalysisData && lastAnalysisData.ml_records && lastAnalysisData.ml_records.length);
  const analysisApproved = String(lastAnalysisData?.scientific_reconstruction_status || "").toUpperCase() === "VALIDATED";
  const hasCmp = !!(lastCompareData && lastCompareData.summary && lastCompareData.summary.length);
  const botText = document.getElementById("botOutputBox")?.innerText?.trim() || "";
  const hasBot = !!(hasSite && botText && !botText.includes("Avval tahlil natijalarini hisoblang"));

  const st1 = hasSite
    ? (isEn ? `Site Analysis: Ready (${lastAnalysisData.label}, ${reportPeriodLabel(lastAnalysisData.start, lastAnalysisData.end)})` : `Yakka yodgorlik tahlili: Tayyor (${lastAnalysisData.label}, ${reportPeriodLabel(lastAnalysisData.start, lastAnalysisData.end)})`)
    : (isEn ? "Site Analysis: Not run yet" : "Yakka yodgorlik tahlili: Hali bajarilmagan");

  const st2 = hasCmp
    ? (isEn ? `Comparison: Ready (${lastCompareData.summary.length} sites)` : `Qiyosiy tahlil: Tayyor (${lastCompareData.summary.length} ta yodgorlik)`)
    : (isEn ? "Comparison: Not run yet" : "Qiyosiy tahlil: Hali bajarilmagan");

  const st3 = hasBot
    ? (isEn ? "Bot & Anomalies: Ready" : "Bot va Anomaliyalar: Tayyor")
    : (isEn ? "Bot & Anomalies: Pending" : "Bot va Anomaliyalar: Kutilmoqda");

  sumBox.innerHTML = `<b>${isEn ? "Available Results:" : "Mavjud natijalar:"}</b> ${st1} &nbsp;|&nbsp; ${st2} &nbsp;|&nbsp; ${st3}`;

  let linksHtml = "";
  if (hasSite) {
    linksHtml += `<a class="btn-sec" style="margin-left:0; background:#059669;" href="/download?file=${encodeURIComponent(lastAnalysisData.ml_csv)}">ML CSV</a>`;
    linksHtml += `<a class="btn-sec" style="margin-left:0; background:#0284c7;" href="/download?file=${encodeURIComponent(lastAnalysisData.season_csv)}">4-Season CSV</a>`;
    linksHtml += `<a class="btn-sec" style="margin-left:0; background:#2563eb;" href="/download?file=${encodeURIComponent(lastAnalysisData.ml_html)}" target="_blank">Site HTML</a>`;
  }
  if (hasCmp) {
    linksHtml += `<a class="btn-sec" style="margin-left:0; background:#0f766e;" href="/download?file=${encodeURIComponent(lastCompareData.csv)}">Compare CSV</a>`;
    linksHtml += `<a class="btn-sec" style="margin-left:0; background:#4f46e5;" href="/download?file=${encodeURIComponent(lastCompareData.html)}" target="_blank">Compare HTML</a>`;
  }
  linksBox.innerHTML = linksHtml;
}


async function exportAllResultsPdf() {
  const isEn = currentLang === "en";
  const hasSite = !!(lastAnalysisData && lastAnalysisData.ml_records && lastAnalysisData.ml_records.length);
  const analysisApproved = String(lastAnalysisData?.scientific_reconstruction_status || "").toUpperCase() === "VALIDATED";
  const hasCmp = !!(lastCompareData && lastCompareData.summary && lastCompareData.summary.length);
  const legacySourceStatusHtml = `
    <section class="source-status-note">
      <h2>${isEn ? "Source provenance and legacy-output status" : "Manba kelib chiqishi va eski natijalar holati"}</h2>
      <p><b>UNVERIFIED_LEGACY_OUTPUT</b>: ${isEn
        ? "Historical generated files without complete run manifests and input lineage are not treated as current scientific results."
        : "To‘liq ish manifesti va kirish ma’lumotlari kelib chiqishi mavjud bo‘lmagan tarixiy fayllar joriy ilmiy natija sifatida qabul qilinmaydi."}</p>
      <p>${isEn
        ? "Current retrieval rejects cache files without a validated sidecar; missing verified data returns unavailable."
        : "Joriy olish mexanizmi tekshirilgan sidecar fayli bo‘lmagan keshni rad etadi; tasdiqlangan ma’lumot yo‘q bo‘lsa, natija mavjud emas deb qaytariladi."}</p>
    </section>`;
  if (!hasSite && !hasCmp) {
    alert(isEn ? "Run site analysis or comparison first." : "Avval kamida bitta tahlil yoki solishtirishni bajaring.");
    return;
  }

  // Open synchronously to avoid popup blockers; the registry is fetched below.
  const win = window.open("", "_blank");
  if (!win) {
    alert(isEn ? "Allow pop-ups for localhost." : "Pop-up oynalarga ruxsat bering.");
    return;
  }
  win.document.write("<!doctype html><title>UzPaC report</title><p>Preparing report and archaeological passports…</p>");
  win.document.close();

  function localizeBotHtmlForReport(rawHtml, lang) {
    if (lang !== "en" || !rawHtml) return rawHtml || "";
    return rawHtml
      .replace("Fasllik Natijalar Tahlili", "Seasonal Results Analysis")
      .replace("Fasllik harorat rejimi[^:]*:", "Seasonal temperature regime (Min / Mean / Max):")
      .replace("Qish:", "Winter:")
      .replace("Bahor:", "Spring:")
      .replace("Yoz:", "Summer:")
      .replace("Kuz:", "Autumn:")
      .replace("o[‘’']rtacha", "mean")
      .replace("maksimal o[‘’']rtacha", "mean max")
      .replace("diapazon:", "range:")
      .replace("eng sovuq qish:", "coldest winter:")
      .replace("eng issiq yoz:", "hottest summer:")
      .replace("davr oxirida qish min o[‘’']zgarishi:", "end-of-period winter min change:")
      .replace("davr oxirida yoz max o[‘’']zgarishi:", "end-of-period summer max change:")
      .replace("Yog[‘’']in va daryo oqimi:", "Precipitation & river discharge:")
      .replace("Yillik o[‘’']rtacha yog[‘’']ingarchilik", "Mean annual precipitation")
      .replace("o[‘’']zgarish:", "change:")
      .replace("eng nam:", "wettest:")
      .replace("eng qurg[‘’']oqchil:", "driest:")
      .replace("Daryo oqimi o[‘’']rtacha", "Mean river discharge")
      .replace("Tuproq, ekin va ML aniqligi:", "Soil, crop & ML accuracy:")
      .replace("SoilGrids model prognozi", "SoilGrids model prediction")
      .replace("dominant tavsiya etilgan ekin", "dominant recommended crop")
      .replace("davrda", "periods")
      .replace("Top-3 ML ansambl o[‘’']rtacha noaniqligi", "Top-3 ML ensemble mean uncertainty")
      .replace("Mavzuga oid manba qidiruvi:", "Topic literature search:")
      .replace("da ", " at ");
  }

  const botHtml = analysisApproved
    ? localizeBotHtmlForReport(document.getElementById("botOutputBox")?.innerHTML || "", currentLang)
    : `<p>${isEn ? "No scientifically validated interpretation is available; narrative output is withheld." : "Ilmiy tasdiqlangan talqin mavjud emas; matnli natija ko‘rsatilmaydi."}</p>`;
  const anomalyApproved = String(lastAnalysisData?.anomaly_scientific_status || lastAnalysisData?.anomaly_status || "").toUpperCase() === "VERIFIED";
  const anomHtml = anomalyApproved
    ? (document.getElementById("anomalyListBox")?.innerHTML || "")
    : `<p>${isEn ? "No source-verified anomaly results are available; anomaly claims are withheld." : "Manbasi tasdiqlangan anomaliya natijalari mavjud emas; anomaliya xulosalari ko‘rsatilmaydi."}</p>`;

  // Capture the three site-analysis SVG charts so the exported report preserves
  // the visual evidence shown in the analysis dashboard.
  const chartDefinitions = [
    ["tempChart", isEn ? "Temperature and feels-like temperature" : "Havo harorati va his qilinadigan harorat"],
    ["precipChart", isEn ? "Precipitation and river discharge" : "Yog‘ingarchilik va daryo oqimi"],
    ["seasonChart", isEn ? "Seasonal temperature extremes" : "Fasllar bo‘yicha harorat ekstremumlari"]
  ];
  const chartCards = chartDefinitions.map(([id, title]) => {
    const svg = document.getElementById(id);
    return svg && svg.querySelector("path, polyline, line, circle")
      ? `<section class="report-chart"><h3>${title}</h3>${svg.outerHTML}</section>`
      : "";
  }).filter(Boolean);
  const chartBlock = hasSite && analysisApproved && chartCards.length
    ? `<h2>${isEn ? "Site Analysis Diagrams" : "Tahlil diagrammalari"}</h2><div class="report-charts">${chartCards.join("")}</div>`
    : hasSite ? `<p>${isEn ? "No scientifically validated model output is available; site charts are withheld." : "Ilmiy tasdiqlangan model natijasi yo‘q; yodgorlik grafiklari ko‘rsatilmaydi."}</p>` : "";

  let siteBlock = "";
  if (hasSite) {
    const ml = lastAnalysisData.ml_records;
    const sn = lastAnalysisData.season_records || [];
    const missingLabel = isEn ? "NOT_REPORTED" : "MA’LUMOT YO‘Q";
    const hasNumber = value => value !== null && value !== undefined && value !== "" && Number.isFinite(Number(value));
    const fmtNumber = (value, digits = 1) => hasNumber(value) ? Number(value).toFixed(digits) : missingLabel;
    const withUnit = (value, digits, unit) => analysisApproved && hasNumber(value) ? fmtNumber(value, digits) + unit : missingLabel;
    const meanValue = key => { if (!analysisApproved) return null; const values = ml.map(row => row[key]).filter(hasNumber).map(Number); return values.length ? values.reduce((a, b) => a + b, 0) / values.length : null; };
    const htmlEscape = value => String(value ?? "").replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;").replaceAll('"', "&quot;").replaceAll("'", "&#39;");
    const avgT = meanValue("Ensemble_T_C");
    const avgP = meanValue("Precip_mm");
    const avgQ = meanValue("River_Q_m3_s");
    const winterValues = analysisApproved ? sn.map(row => row.Qish_min).filter(hasNumber).map(Number) : [];
    const summerValues = analysisApproved ? sn.map(row => row.Yoz_max).filter(hasNumber).map(Number) : [];
    const winterMin = winterValues.length ? Math.min(...winterValues) : null;
    const summerMax = summerValues.length ? Math.max(...summerValues) : null;
    const cropSuitabilityVerified = analysisApproved && String(lastAnalysisData.crop_suitability_status || "").toUpperCase() === "VERIFIED";
    const cropCounts = new Map();
    ml.forEach(row => { const crop = String(row.Best_Crop ?? "").trim(); if (crop && !["NOT_REPORTED", "N/A", "-"].includes(crop.toUpperCase())) cropCounts.set(crop, (cropCounts.get(crop) || 0) + 1); });
    const dominantCrop = cropSuitabilityVerified ? (Array.from(cropCounts.entries()).sort((a, b) => b[1] - a[1])[0]?.[0] || missingLabel) : missingLabel;
    const soilScoreText = String(lastAnalysisData.soil_score_status || "").toUpperCase() === "VERIFIED" && hasNumber(lastAnalysisData.soil_score) ? fmtNumber(lastAnalysisData.soil_score, 1) + " / 100" : missingLabel;
    const cropScoreText = cropSuitabilityVerified && hasNumber(lastAnalysisData.crop_suitability_score) ? fmtNumber(lastAnalysisData.crop_suitability_score, 1) + " / 100" : missingLabel;
    const regionValue = [lastAnalysisData.region_name, lastAnalysisData.region, lastAnalysisData.oasis].find(value => typeof value === "string" && value.trim());
    const regionLabel = htmlEscape(regionValue || (isEn ? "See passport appendix for geography status" : "Geografik holat uchun pasport ilovasiga qarang"));
    const siteNameLabel = htmlEscape(translateSiteName(lastAnalysisData.label || missingLabel));
    const coordinateLabel = hasNumber(lastAnalysisData.lat) && hasNumber(lastAnalysisData.lon) ? fmtNumber(lastAnalysisData.lat, 4) + ", " + fmtNumber(lastAnalysisData.lon, 4) : missingLabel;
    const periodLabel = htmlEscape(reportPeriodLabel(lastAnalysisData.start, lastAnalysisData.end));
    const cropLabel = dominantCrop === missingLabel ? missingLabel : htmlEscape(translateCrop(dominantCrop));
    const kpiCards = `
      <div class='kpi-row'>
        <div class='kpi'><div class='kpi-label'>${isEn ? "Site / region / period" : "Yodgorlik / voha / davr"}</div><div class='kpi-value'>${siteNameLabel}</div><div class='kpi-sub'>${regionLabel} · ${coordinateLabel} · ${periodLabel}</div></div>
        <div class='kpi'><div class='kpi-label'>${isEn ? "Soil bonitet" : "Tuproq boniteti"}</div><div class='kpi-value'>${soilScoreText}</div><div class='kpi-sub'>${isEn ? "Only a source-verified score is shown" : "Faqat manbasi tasdiqlangan ball ko‘rsatiladi"}</div></div>
        <div class='kpi'><div class='kpi-label'>${isEn ? "Mean annual climate" : "O‘rtacha yillik iqlim"}</div><div class='kpi-value'>${withUnit(avgT, 2, " °C")}</div><div class='kpi-sub'>${withUnit(avgP, 1, " mm")} · Q ${withUnit(avgQ, 3, " m³/s")}</div></div>
        <div class='kpi'><div class='kpi-label'>${isEn ? "Seasonal extremes / crop" : "Mavsumiy ekstremum / ekin"}</div><div class='kpi-value'>${withUnit(winterMin, 1, " °C")} / ${withUnit(summerMax, 1, " °C")}</div><div class='kpi-sub'>${isEn ? "Modelled crop candidate" : "Model tavsiya qilgan ekin"}: ${cropLabel} · ${isEn ? "Suitability" : "Yaroqlilik"}: ${cropScoreText}<br><small>${isEn ? "Agroecological suitability, not archaeobotanical occurrence." : "Agroekologik yaroqlilik, arxeobotanik topilma emas."}</small></div></div>
      </div>
    `;
    const mlRows = ml.map(r => {
      const ensembleText = analysisApproved && hasNumber(r.Ensemble_T_C) ? fmtNumber(r.Ensemble_T_C, 2) + " ± " + fmtNumber(r.Uncertainty_C, 2) + " °C" : missingLabel;
      const crop = cropSuitabilityVerified && r.Best_Crop && !["NOT_REPORTED", "N/A", "-"].includes(String(r.Best_Crop).toUpperCase()) ? translateCrop(r.Best_Crop) : missingLabel;
      return `<tr><td>${reportCalendarYear(r)}</td><td>${withUnit(r.RF_T_C, 2, " °C")}</td><td>${withUnit(r.GBR_T_C, 2, " °C")}</td><td>${withUnit(r.GPR_T_C, 2, " °C")}</td><td><b>${ensembleText}</b></td><td>${withUnit(r.Feels_Like_C, 2, " °C")}</td><td>${withUnit(r.Precip_mm, 1, " mm")}</td><td>${withUnit(r.River_Q_m3_s, 3, " m³/s")}</td><td>${crop}</td></tr>`;
    }).join("");
    const seasonCell = value => withUnit(value, 1, " °C");
    const snRows = sn.length ? sn.map(r => `<tr><td>${reportCalendarYear(r)}</td><td>${seasonCell(r.Qish_min)} / ${seasonCell(r.Qish_mean)} / ${seasonCell(r.Qish_max)}</td><td>${seasonCell(r.Bahor_min)} / ${seasonCell(r.Bahor_mean)} / ${seasonCell(r.Bahor_max)}</td><td>${seasonCell(r.Yoz_min)} / ${seasonCell(r.Yoz_mean)} / ${seasonCell(r.Yoz_max)}</td><td>${seasonCell(r.Kuz_min)} / ${seasonCell(r.Kuz_mean)} / ${seasonCell(r.Kuz_max)}</td></tr>`).join("") : `<tr><td colspan="5">${missingLabel}</td></tr>`;
    const normalizedSiteLabel=String(lastAnalysisData.label||"").normalize("NFKD").replace(/[\u0300-\u036f]/g,"").toLowerCase();
    const isAfrosiyob=/afrosiyob|afrasiyab/.test(normalizedSiteLabel)
      ||(Math.abs(Number(lastAnalysisData.lat)-39.67)<=0.02&&Math.abs(Number(lastAnalysisData.lon)-66.99)<=0.02);
    const afrosiyobPeriodOverlap=Math.min(Number(lastAnalysisData.start),Number(lastAnalysisData.end))<=400
      &&Math.max(Number(lastAnalysisData.start),Number(lastAnalysisData.end))>=300;
    const afrosiyobPeriodText=isEn
      ?"The archaeological synthesis reports contraction of the occupied area at Afrasiab during the 4th–5th centuries CE. At the wider Sogdiana scale, Chionite-linked changes are placed in the second half of the 4th century; Kidarites are dated after 437 CE and therefore fall outside 300–400 CE. These are regional political/settlement contexts, not evidence for a site-specific Xionite/Kidarite occupation phase or an urbanization boom at Afrosiyob."
      :"Arxeologik umumlashtirish Afrosiyobning egallangan hududi milodiy IV–V asrlarda qisqarganini qayd etadi. Kengroq So‘g‘diyona miqyosida Xionitlar bilan bog‘liq o‘zgarishlar IV asrning ikkinchi yarmiga qo‘yiladi; Kidaritlar 437-yildan keyin sanalanadi va 300–400 davridan tashqarida qoladi. Bular mintaqaviy siyosiy/aholi joylashuvi konteksti bo‘lib, Afrosiyobning o‘zida Xionit/Kidaritlar bosqichi yoki urbanizatsiya kuchayganini isbotlamaydi.";
    const afrosiyobPassportHtml=isAfrosiyob
      ? '<section class="archaeological-passport"><h3>'+(isEn?"Afrosiyob archaeological passport":"Afrosiyob arxeologik pasporti")+'</h3>'
        +'<table class="wide-table"><tbody>'
        +'<tr><th>'+(isEn?"Canonical site ID":"Kanonik yodgorlik ID")+'</th><td>uzpac_site_004</td></tr>'
        +'<tr><th>'+(isEn?"Site":"Yodgorlik")+'</th><td>Afrosiyob (Samarqand)</td></tr>'
        +'<tr><th>'+(isEn?"Coordinates":"Koordinatalar")+'</th><td>39.67°N, 66.99°E</td></tr>'
        +'<tr><th>'+(isEn?"Geographic unit":"Geografik birlik")+'</th><td>'+(isEn?"Samarkand Oasis — Middle Zarafshan Valley":"Samarqand vohasi — O‘rta Zarafshon vodiysi")+'</td></tr>'
        +'<tr><th>'+(isEn?"Geographic classification":"Geografik tasnif")+'</th><td>'+(isEn?"Verified from UNESCO property record":"UNESCO yodgorlik tavsifi asosida tasdiqlangan")+'</td></tr>'
        +'<tr><th>'+(isEn?"Occupation chronology status":"Mashg‘ulot xronologiyasi holati")+'</th><td>needs_review</td></tr>'
        +'<tr><th>'+(isEn?"Documented registry phase":"Reyestrdagi hujjatlashtirilgan bosqich")+'</th><td>'+(isEn?"Foundation claim: 7th century BCE (UNESCO wording)":"Asos solinishi haqidagi da’vo: miloddan avvalgi VII asr (UNESCO manba ifodasi)")+'</td></tr>'
        +'</tbody></table><p>'
        +(isEn?"Afrasiab I–IV ceramic periodization is pre-Common Era: Afrasiab I (6th–4th c. BCE), Afrasiab II–III (4th–2nd c. BCE), and Afrasiab IV (2nd–1st c. BCE). These labels are not phases for the selected Common Era interval.":"Afrasiab I–IV sopol davrlashtirishi miloddan avvalgi davrga tegishli: Afrasiab I (mil. avv. VI–IV asrlar), Afrasiab II–III (mil. avv. IV–II asrlar), Afrasiab IV (mil. avv. II–I asrlar). Bu nomlar tanlangan milodiy davr bosqichlari sifatida qo‘llanmaydi.")
        +'</p>'+(afrosiyobPeriodOverlap?'<p><b>'+(isEn?"300–400 CE regional context:":"300–400 milodiy yil mintaqaviy konteksti:")+'</b> '+afrosiyobPeriodText+'</p>':"")
        +'<p>'+(isEn?"Sources: ":"Manbalar: ")
        +'<a href="https://whc.unesco.org/en/list/603/">UNESCO — Samarkand: Crossroad of Cultures</a>; '
        +'<a href="https://journals.ur.edu.pl/anabasis/article/download/10125/9178/19109">Lerner 2010 — Afrasiab I–IV chronology</a>; '
        +'<a href="https://www.iranicaonline.org/articles/afrasiab-turanian-king/afrasiab-the-ruined-site/">Encyclopaedia Iranica — Afrasiab archaeological site</a>; '
        +'<a href="https://www.iranicaonline.org/articles/sogdiana-iii-history-and-archaeology/">Encyclopaedia Iranica — Sogdiana history and archaeology</a>.</p>'
        +'<p><b>'+(isEn?"Chronology caution:":"Xronologik ehtiyot chorasi:")+'</b> '
        +(isEn?"The canonical registry does not currently document a bounded 300–400 CE occupation phase for this site; the analysis period is not treated as an archaeological occupation date.":"Kanonik reyestrda ushbu yodgorlik uchun 300–400 milodiy yilga tegishli chegaralangan mashg‘ulot bosqichi hozircha hujjatlashtirilmagan; tahlil davri arxeologik yashash sanasi sifatida qabul qilinmaydi.")
        +'</p></section>'
      : "";
    siteBlock = `
      <h2>1. ${translateSiteName(lastAnalysisData.label)} (${reportPeriodLabel(lastAnalysisData.start, lastAnalysisData.end)})</h2>
      ${afrosiyobPassportHtml}
      ${kpiCards}
      <table>
        <thead><tr><th>${isEn ? "Calendar year" : "Kalendar yil"}</th><th>Random Forest T</th><th>Gradient Boosting T</th><th>Gaussian Process T</th><th>Ensemble T (±σ)</th><th>Feels-Like T</th><th>Precip</th><th>River Q</th><th>Best Crop</th></tr></thead>
        <tbody>${mlRows}</tbody>
      </table>
      <h3>${isEn ? "4-Season Extremes (Min / Mean / Max °C)" : "4 Fasl Ekstremumlari (Min / O‘rt / Max °C)"}</h3>
      <table>
        <thead><tr><th>${isEn ? "Calendar year" : "Kalendar yil"}</th><th>${isEn ? "Winter" : "Qish"}</th><th>${isEn ? "Spring" : "Bahor"}</th><th>${isEn ? "Summer" : "Yoz"}</th><th>${isEn ? "Autumn" : "Kuz"}</th></tr></thead>
        <tbody>${snRows}</tbody>
      </table>
    `;
  }

  let cmpBlock = "";
  let cmpChartBlock = "";
  if (hasCmp) {
    const cmpMissingLabel = isEn ? "NOT_REPORTED" : "MA’LUMOT YO‘Q";
    const cmpHasNumber = value => value !== null && value !== undefined && value !== "" && Number.isFinite(Number(value));
    const cmpApproved = String(lastCompareData.scientific_status || lastCompareData.status || "").toUpperCase() === "VERIFIED"
      && Array.isArray(lastCompareData.summary)
      && lastCompareData.summary.length > 0
      && lastCompareData.summary.every(row => String(row.scientific_status || row.status || "").toUpperCase() === "VERIFIED");
    const cmpValue = (value, digits, unit) => cmpApproved && cmpHasNumber(value) ? Number(value).toFixed(digits) + unit : cmpMissingLabel;
    const cmpScore = row => cmpApproved && String(row.soil_score_status || "").toUpperCase() === "VERIFIED" && cmpHasNumber(row.soil_score)
      ? Number(row.soil_score).toFixed(1) + " / 100" : cmpMissingLabel;
    const cmpRows = lastCompareData.summary.map(r => `
      <tr>
        <td><b>${translateSiteName(r.name)}</b><br><small>${cmpHasNumber(r.lat) ? Number(r.lat).toFixed(4) + "°N" : cmpMissingLabel}, ${cmpHasNumber(r.lon) ? Number(r.lon).toFixed(4) + "°E" : cmpMissingLabel}</small></td>
        <td>${cmpScore(r)}</td>
        <td>${cmpValue(r.avg_T_C, 2, " °C")}</td>
        <td>${cmpValue(r.avg_Feels_C, 2, " °C")}</td>
        <td>${cmpValue(r.qish_min_C, 1, "°")} / ${cmpValue(r.qish_mean_C, 1, "°")}</td>
        <td>${cmpValue(r.bahor_mean_C, 1, " °C")}</td>
        <td>${cmpValue(r.yoz_mean_C, 1, "°")} / ${cmpValue(r.yoz_max_C, 1, "°")}</td>
        <td>${cmpValue(r.kuz_mean_C, 1, " °C")}</td>
        <td>${cmpValue(r.avg_P_mm, 1, " mm")}</td>
        <td>${cmpValue(r.avg_River_Q, 3, " m³/s")}</td>
        <td>${cmpApproved && String(r.crop_suitability_status || "").toUpperCase() === "VERIFIED" ? translateCrop(r.best_crop) : cmpMissingLabel}</td>
      </tr>
    `).join("");

    const seriesRows = cmpApproved ? Object.entries(lastCompareData.series || {}).flatMap(([siteId, series]) =>
      (series.years || []).map((year, i) => `
        <tr>
          <td>${translateSiteName(series.name || siteId)}</td><td>${reportCalendarYear(year)}</td>
          <td>${cmpValue(series.T?.[i], 2, " °C")}</td>
          <td>${cmpValue(series.Feels?.[i], 2, " °C")}</td>
          <td>${cmpValue(series.P?.[i], 1, " mm")}</td>
          <td>${cmpValue(series.Q?.[i], 3, " m³/s")}</td>
          <td>${cmpValue(series.QishMin?.[i], 1, " °C")}</td>
          <td>${cmpValue(series.BahorMean?.[i], 1, " °C")}</td>
          <td>${cmpValue(series.YozMax?.[i], 1, " °C")}</td>
          <td>${cmpValue(series.KuzMean?.[i], 1, " °C")}</td>
        </tr>
      `)
    ).join("") : "";
    // Descriptive comparison only: derive rankings and ranges from the actual
    // summary rows; do not infer causes from these modelled/site-level values.
    const comparisonMetrics = [
      ["avg_T_C", isEn ? "Mean annual temperature" : "O‘rtacha yillik harorat", "°C"],
      ["avg_P_mm", isEn ? "Annual precipitation" : "Yillik yog‘ingarchilik", " mm"],
      ["avg_River_Q", isEn ? "River discharge" : "Daryo oqimi", " m³/s"],
      ["soil_score", isEn ? "SoilGrids model prediction" : "SoilGrids model prognozi", "/100"]
    ];
    const comparisonFindings = cmpApproved ? comparisonMetrics.filter(([key]) => key !== "soil_score").map(([key, label, unit]) => {
      const valid = lastCompareData.summary
        .filter(row => Number.isFinite(Number(row[key])))
        .map(row => ({ name: translateSiteName(row.name), value: Number(row[key]) }));
      if (!valid.length) return "";
      const low = valid.reduce((a, b) => b.value < a.value ? b : a);
      const high = valid.reduce((a, b) => b.value > a.value ? b : a);
      const spread = high.value - low.value;
      const decimals = key === "avg_P_mm" || key === "avg_River_Q" ? 1 : 2;
      return `<li><b>${label}:</b> ${isEn ? "lowest" : "eng past"} — ${low.name} (${low.value.toFixed(decimals)}${unit}); ${isEn ? "highest" : "eng yuqori"} — ${high.name} (${high.value.toFixed(decimals)}${unit}); ${isEn ? "range" : "tafovut"} — ${spread.toFixed(decimals)}${unit}.</li>`;
    }).filter(Boolean).join("") : "";
    const cropCounts = {};
    if (cmpApproved) lastCompareData.summary.forEach(row => {
      if (String(row.crop_suitability_status || "").toUpperCase() !== "VERIFIED") return;
      const crop = translateCrop(row.best_crop || "");
      if (crop && crop !== "—") cropCounts[crop] = (cropCounts[crop] || 0) + 1;
    });
    const dominantCropEntry = Object.entries(cropCounts).sort((a, b) => b[1] - a[1])[0];
    const cropFinding = dominantCropEntry
      ? `<li><b>${isEn ? "Most frequent modelled crop candidate" : "Eng ko‘p uchragan model ekin nomzodi"}:</b> ${dominantCropEntry[0]} (${dominantCropEntry[1]}/${lastCompareData.summary.length} ${isEn ? "sites" : "yodgorlik"}).</li>`
      : "";
    const cmpInterpretation = cmpApproved ? `
      <h3>${isEn ? "Descriptive comparative interpretation" : "Solishtirma natijalarning tavsifiy talqini"}</h3>
      <p>${isEn
        ? "The findings below summarize differences among source-verified selected sites. They are descriptive rankings, not evidence of causal relationships."
        : "Quyidagi xulosalar manbasi tasdiqlangan tanlangan yodgorliklar orasidagi farqlarni tavsiflaydi. Ular sabab-oqibat munosabatini isbotlamaydi."}</p>
      <ul>${comparisonFindings}${cropFinding}</ul>
    ` : `<p>${isEn ? "No source-verified oasis comparison is available for this period. Numerical values, rankings and charts are withheld." : "Bu davr uchun manbasi tasdiqlangan vohalararo taqqoslash mavjud emas. Sonli qiymatlar, reytinglar va grafiklar ko‘rsatilmaydi."}</p>`;
    const cmpChartDefinitions = [
      ["cmpTempSvg", document.getElementById("cmpLeftTitle")?.innerText || (isEn ? "Comparison metric 1" : "Solishtirma ko‘rsatkich 1")],
      ["cmpPrecipSvg", document.getElementById("cmpRightTitle")?.innerText || (isEn ? "Comparison metric 2" : "Solishtirma ko‘rsatkich 2")]
    ];
    const cmpChartCards = cmpChartDefinitions.map(([id, title]) => {
      const svg = document.getElementById(id);
      return svg && svg.querySelector("path, polyline, line, circle")
        ? `<section class="report-chart"><h3>${title}</h3>${svg.outerHTML}</section>`
        : "";
    }).filter(Boolean);
    cmpChartBlock = !cmpApproved
      ? `<p>${isEn ? "No source-verified comparison charts are available." : "Manbasi tasdiqlangan solishtirma grafiklar mavjud emas."}</p>`
      : cmpChartCards.length
        ? `<h3>${isEn ? "Selected comparative diagrams" : "Tanlangan solishtirma diagrammalar"}</h3><div class="report-charts">${cmpChartCards.join("")}</div>`
        : `<p>${isEn ? "No comparative chart data were available at export time." : "Eksport vaqtida solishtirma diagramma ma’lumotlari mavjud emas edi."}</p>`;

    cmpBlock = `
      <h2>2. ${isEn ? "Cross-Oasis Comparison" : "Vohalararo Qiyosiy Tahlil"} (${reportPeriodLabel(lastCompareData.start, lastCompareData.end)})</h2>
      ${cmpApproved ? `<p>${isEn ? "Source files:" : "Natijalarning manba fayllari:"}
        <a href="/download?file=${encodeURIComponent(lastCompareData.csv || "")}">${isEn ? "Download comparison CSV" : "Solishtirma CSV faylini yuklab olish"}</a> |
        <a href="/download?file=${encodeURIComponent(lastCompareData.html || "")}" target="_blank">${isEn ? "Open comparison HTML report" : "Solishtirma HTML hisobotini ochish"}</a>
      </p>` : `<p>${isEn ? "Comparison source files are withheld until the data are verified." : "Taqqoslash manba fayllari ma’lumotlar tasdiqlanmaguncha ko‘rsatilmaydi."}</p>`}
      <h3>${isEn ? "Summary by archaeological site" : "Arxeologik yodgorliklar bo‘yicha umumiy jadval"}</h3>
      <table class="wide-table">
        <thead><tr>
          <th>${isEn ? "Site / coordinates" : "Yodgorlik / koordinatalar"}</th>
          <th>${isEn ? "Soil score" : "SoilGrids model prognozi"}</th>
          <th>${isEn ? "Mean T" : "O‘rtacha T"}</th>
          <th>${isEn ? "Feels-like T" : "His qilinadigan T"}</th>
          <th>${isEn ? "Winter min / mean" : "Qish min / o‘rt"}</th>
          <th>${isEn ? "Spring mean" : "Bahor o‘rt"}</th>
          <th>${isEn ? "Summer mean / max" : "Yoz o‘rt / max"}</th>
          <th>${isEn ? "Autumn mean" : "Kuz o‘rt"}</th>
          <th>${isEn ? "Annual precipitation" : "Yillik yog‘in"}</th>
          <th>${isEn ? "River discharge" : "Daryo oqimi"}</th>
          <th>${isEn ? "Dominant crop" : "Dominant ekin"}</th>
        </tr></thead>
        <tbody>${cmpRows}</tbody>
      </table>
      ${cmpInterpretation}
      ${cmpChartBlock}
      <h3>${isEn ? "Complete annual comparison series" : "To‘liq yillik solishtirma qatorlar"}</h3>
      <p>${isEn ? "Values are the same annual series used to draw the two selected comparison charts." : "Qiymatlar tanlangan ikkita solishtirma diagrammani chizishda ishlatilgan yillik qatorlarning o‘zidir."}</p>
      <table class="wide-table">
        <thead><tr>
          <th>${isEn ? "Site" : "Yodgorlik"}</th><th>${isEn ? "Calendar year" : "Kalendar yil"}</th><th>T (°C)</th><th>${isEn ? "Feels-like T (°C)" : "His T (°C)"}</th>
          <th>${isEn ? "Precip. (mm)" : "Yog‘in (mm)"}</th><th>Q (m³/s)</th><th>${isEn ? "Winter min (°C)" : "Qish min (°C)"}</th>
          <th>${isEn ? "Spring mean (°C)" : "Bahor o‘rt (°C)"}</th><th>${isEn ? "Summer max (°C)" : "Yoz max (°C)"}</th>
          <th>${isEn ? "Autumn mean (°C)" : "Kuz o‘rt (°C)"}</th>
        </tr></thead>
        <tbody>${seriesRows || `<tr><td colspan="10">${isEn ? "No annual series supplied." : "Yillik qatorlar taqdim etilmagan."}</td></tr>`}</tbody>
      </table>
    `;
  }

  let allSitePassportsHtml = "";
  const passportLabel = (uz, en) => isEn ? en : uz;
  try {
    const registryResponse = await fetch("/api/site_registry", { cache: "no-store" });
    if (!registryResponse.ok) throw new Error("HTTP " + registryResponse.status);
    const siteRegistry = await registryResponse.json();
    const passportSites = Array.isArray(siteRegistry.sites) ? siteRegistry.sites : [];
    const passportRegions = siteRegistry.regions && Array.isArray(siteRegistry.regions.regions)
      ? siteRegistry.regions.regions : [];
    const regionById = new Map(passportRegions.map(region => [region.id, region]));
    const siteIds = new Set(passportSites.map(site => site.site_id));
    if (passportSites.length !== 220 || siteIds.size !== 220 || passportSites.some(site => !/^uzpac_site_\d{3}$/.test(String(site.site_id || "")))) {
      throw new Error("The canonical registry did not return 220 unique canonical site records.");
    }
    const passportValue = value => {
      if (value === null || value === undefined || value === "") return "NOT_REPORTED";
      if (Array.isArray(value)) return value.length ? value.map(passportValue).join("; ") : "NOT_REPORTED";
      if (typeof value === "object") {
        const localized = value[isEn ? "en" : "uz"] || value.en || value.uz || value.label || value.name;
        return localized !== undefined ? passportValue(localized) : JSON.stringify(value);
      }
      return String(value);
    };
    const passportEscape = value => passportValue(value)
      .replace(/[&<>"']/g, character => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[character]));
    const passportField = (label, value) => "<tr><th>" + passportEscape(label) + "</th><td>" + passportEscape(value) + "</td></tr>";
    const passportLink = source => {
      if (typeof source === "string") return passportEscape(source);
      return source && typeof source.url === "string" && source.url.startsWith("https://")
        ? '<a href="' + passportEscape(source.url) + '">' + passportEscape(source.reference || source.url) + "</a>"
        : passportEscape(source && source.reference ? source.reference : "NOT_REPORTED");
    };
    const passportPhase = (phase, index) => {
      const range = phase.date_range || {};
      const date = range.precision || (
        range.start !== undefined && range.end !== undefined
          ? String(range.start) + "–" + String(range.end) + " " + String(range.convention || "")
          : passportLabel("Chegaralangan sana ko‘rsatilmagan", "Date bounds not reported")
      );
      return '<tr><td>' + (index + 1) + ". " + passportEscape(phase.label || "NOT_REPORTED") +
        "</td><td>" + passportEscape(date) + "</td><td>" + passportEscape(phase.status || "NOT_REPORTED") +
        "</td><td>" + passportLink(phase.source) + "</td></tr>";
    };
    const passportRegion = site => {
      const geography = site.geography || {};
      const confirmed = (geography.confirmed_region_ids || []).map(id => {
        const region = regionById.get(id);
        return region && region.name ? (region.name[isEn ? "en" : "uz"] || region.name.en || region.name.uz || id) : id;
      });
      const candidates = (geography.candidate_regions || []).map(item => {
        const region = regionById.get(item.region_id);
        const name = region && region.name ? (region.name[isEn ? "en" : "uz"] || region.name.en || region.name.uz || item.region_id) : item.region_id;
        return name + " (" + (isEn ? "candidate only" : "faqat nomzod") + ")";
      });
      return confirmed.length ? confirmed.join("; ") : candidates.length ? candidates.join("; ") : "NOT_REPORTED";
    };
    const passportCards = passportSites.map((site, index) => {
      const chronology = site.occupation_chronology || {};
      const phases = Array.isArray(chronology.phases) ? chronology.phases : [];
      const geography = site.geography || {};
      const classificationSource = geography.source || site.classification_source || {};
      const notes = site.classification_note || {};
      const note = typeof notes === "string" ? notes : (notes[isEn ? "en" : "uz"] || notes.en || notes.uz || "NOT_REPORTED");
      const researchHistory = site.research_history || site.researchHistory || "NOT_REPORTED";
      const stratigraphy = site.stratigraphy || site.cultural_layers || site.culturalLayers || "NOT_REPORTED";
      const materialEvidence = site.material_evidence || site.materialEvidence || "NOT_REPORTED";
      const archaeobotany = site.archaeobotanical_evidence || site.archaeobotany || "NOT_REPORTED";
      const bibliography = Array.isArray(site.references) ? site.references : [];
      return '<section class="archaeological-passport"><h3>' +
        (index + 1) + ". " + passportEscape(site.name || "NOT_REPORTED") + "</h3><table class=\\\"wide-table\\\"><tbody>" +
        passportField(passportLabel("Kanonik yodgorlik ID", "Canonical site ID"), site.site_id) +
        passportField(passportLabel("Yodgorlik nomi", "Site name"), site.name) +
        passportField(passportLabel("Koordinatalar (reyestr)", "Coordinates (registry)"), (site.lat === null || site.lat === undefined ? "NOT_REPORTED" : site.lat + "°N") + ", " + (site.lon === null || site.lon === undefined ? "NOT_REPORTED" : site.lon + "°E")) +
        passportField(passportLabel("Arxeologik obyekt turi", "Archaeological site type"), site.type) +
        passportField(passportLabel("Geografik birlik / voha", "Geographic unit / oasis"), passportRegion(site)) +
        passportField(passportLabel("Geografik tasnif holati", "Geographic classification status"), geography.status || "unassigned") +
        passportField(passportLabel("Geografik manba", "Geographic source"), classificationSource.reference || "NOT_REPORTED") +
        passportField(passportLabel("Geografik izoh", "Geographic note"), note) +
        passportField(passportLabel("Xronologiya holati", "Chronology status"), chronology.status || "unresolved") +
        passportField(passportLabel("Tadqiqot tarixi", "Research history"), researchHistory) +
        passportField(passportLabel("Stratigrafiya va madaniy qatlamlar", "Stratigraphy and cultural layers"), stratigraphy) +
        passportField(passportLabel("Moddiy topilmalar", "Material evidence"), materialEvidence) +
        passportField(passportLabel("Arxeobotanik dalillar", "Archaeobotanical evidence"), archaeobotany) +
        passportField(passportLabel("Identifikatsiya tekshiruvi", "Identity review"), site.identity_review || "NOT_REPORTED") +
        passportField(passportLabel("Koordinata tekshiruvi", "Coordinate review"), site.coordinate_review || "NOT_REPORTED") +
        "</tbody></table><h4>" + passportLabel("Xronologik da’volar va manbalar", "Chronological claims and sources") +
        "</h4><table class=\\\"wide-table\\\"><thead><tr><th>" + passportLabel("Bosqich / da’vo", "Phase / claim") +
        "</th><th>" + passportLabel("Sana / aniqlik", "Date / precision") + "</th><th>" +
        passportLabel("Holat", "Status") + "</th><th>" + passportLabel("Manba", "Source") +
        "</th></tr></thead><tbody>" +
        (phases.length ? phases.map(passportPhase).join("") :
          '<tr><td colspan="4">' + passportLabel("Hujjatlashtirilgan xronologik bosqich mavjud emas", "No documented chronological phases") + "</td></tr>") +
        "</tbody></table><p><b>" + passportLabel("Bibliografiya", "Bibliography") + ":</b> " +
        (bibliography.length ? bibliography.map(item => passportLink(item)).join("; ") : "NOT_REPORTED") +
        "</p><p><b>" + passportLabel("Ma’lumot to‘liqligi", "Data completeness") + ":</b> " +
        passportLabel("Reyestrda mavjud bo‘lmagan tadqiqot tarixi, stratigrafiya, moddiy topilmalar yoki arxeobotanik ma’lumotlar taxmin bilan to‘ldirilmagan; NOT_REPORTED sifatida ko‘rsatilgan.",
          "Research history, stratigraphy, material finds, or archaeobotanical details absent from the registry are not inferred; they are marked NOT_REPORTED.") +
        "</p></section>";
    }).join("");
    allSitePassportsHtml = '<h2>' + passportLabel("Ilova A. O‘zbekistonning 220 arxeologik yodgorligi pasportlari", "Appendix A. Archaeological passports for all 220 sites in Uzbekistan") +
      "</h2><p>" + passportLabel("Pasportlar kanonik yodgorliklar reyestridan avtomatik tuzildi. Tasdiqlanmagan tasnif va xronologiya alohida maqomda saqlandi.",
        "Passports were generated from the canonical site registry. Unverified classification and chronology retain their explicit status.") +
      "</p>" + passportCards;
  } catch (error) {
    allSitePassportsHtml = '<h2>' + passportLabel("Ilova A. Arxeologik yodgorliklar pasportlari", "Appendix A. Archaeological site passports") +
      "</h2><p><b>" + passportLabel("Pasportlar to‘liq chiqarilmadi:", "Passports could not be generated:") +
      "</b> " + String(error.message || error) + ". " +
      passportLabel("220 ta to‘liq va noyob kanonik yozuv olinmagani sababli qisman ro‘yxat ilmiy to‘liq deb ko‘rsatilmaydi.",
        "A partial list is not presented as complete because 220 unique canonical records were not retrieved.") + "</p>";
  }

  win.document.write(`<!doctype html><html lang="${currentLang}"><head><meta charset="utf-8"><title>UzPaC Report</title>
  <style>
    @page {
      size: A4 landscape;
      margin: 14mm 12mm 18mm;
      @bottom-left { content: "UzPaC Scientific Report"; font-size: 8pt; color: #64748b; }
      @bottom-center { content: "Generated ${reportDate}"; font-size: 8pt; color: #64748b; }
      @bottom-right { content: "Page " counter(page); font-size: 8pt; color: #64748b; }
    }
    body { font-family: system-ui, -apple-system, sans-serif; color: #0f172a; margin: 20px; font-size: 11.5px; }
    h1 { font-size: 19px; margin: 0 0 6px 0; }
    h2 { font-size: 14px; margin: 16px 0 6px 0; border-bottom: 1px solid #cbd5e1; padding-bottom: 3px; }
    h3 { font-size: 12.5px; margin: 12px 0 6px 0; }
    table { width: 100%; border-collapse: collapse; margin-top: 6px; }
    thead { display: table-header-group; }
    tfoot { display: table-footer-group; }
    tr { break-inside: avoid; page-break-inside: avoid; }
    .kpi-row { display:flex; flex-wrap:wrap; margin:8px -6px; }
    .kpi { flex:1 1 160px; min-width:0; margin:0 6px 8px; border:1px solid #cbd5e1; border-radius:8px; padding:8px; background:#f8fafc; }
    .kpi-label { font-size:8px; color:#64748b; margin-bottom:4px; }
    .kpi-value { font-size:14px; font-weight:700; margin-bottom:4px; }
    .kpi-sub { font-size:8px; color:#475569; line-height:1.35; }
    .report-charts { display: flex; flex-direction: column; }
    .report-chart { break-inside: avoid; border: 1px solid #cbd5e1; padding: 8px; margin: 8px 0; }
    .report-chart svg { display: block; width: 100%; height: auto; max-height: 360px; }
    .wide-table { font-size: 8.5px; }
    .wide-table th, .wide-table td { padding: 3px 4px; overflow-wrap: anywhere; }
    .wide-table tr { break-inside: avoid; page-break-inside: avoid; }
    .archaeological-passport { break-inside: avoid; page-break-inside: avoid; margin: 10px 0 16px; }
    .archaeological-passport h3 { border-bottom: 1px solid #cbd5e1; padding-bottom: 3px; }
    .archaeological-passport h4 { margin: 8px 0 4px; font-size: 10.5px; }
    th, td { border: 1px solid #cbd5e1; padding: 5px 7px; text-align: center; }
    th { background: #f1f5f9; }
    .no-print { margin-bottom: 12px; }
    @media print {
      .no-print, input, select, textarea, button, .leaflet-container,
      .leaflet-control-container { display: none !important; }
      body { margin: 0; }
      .kpi-row { display:flex; flex-wrap:wrap; margin:8px -6px; }
      .kpi { flex:1 1 160px; min-width:0; margin:0 6px 8px; }
    }
  </style></head><body>
    <div class="no-print"><button onclick="window.print()" style="padding:8px 16px; font-weight:700;">PDF / Print</button></div>
    <h1>UzPaC — ${isEn ? "Analytical Report" : "Tahliliy Hisobot"}</h1>
    <div style="color:#64748b; margin-bottom:10px;">${reportDate}</div>
    ${legacySourceStatusHtml}
    ${siteBlock}
    ${chartBlock}
    ${cmpBlock}
    ${allSitePassportsHtml}
    <h2>3. ${isEn ? "Anomaly detection" : "Anomaliyalarni aniqlash"}</h2>
    <p>${isEn
      ? "Anomalies are flagged using the thresholds implemented in the platform for the selected period. These flags identify statistical extremes in the available model outputs; they do not by themselves establish historical events or causes. Explanations shown with an anomaly are interpretations/hypotheses and require independent proxy, chronology and documentary evidence."
      : "Anomaliyalar platformada belgilangan chegaralar asosida tanlangan davr uchun ajratiladi. Ular mavjud model natijalaridagi statistik ekstremumlarni ko‘rsatadi, ammo o‘z-o‘zidan tarixiy voqea yoki uning sababini isbotlamaydi. Anomaliya yonidagi izohlar ehtimoliy talqin/gipoteza bo‘lib, mustaqil proksi, xronologik va yozma dalillar bilan tekshirilishi lozim."}</p>
    <div>${anomHtml}</div>
    <h2>4. ${isEn ? "Automated analytical commentary and literature links" : "Avtomatlashtirilgan tahliliy izoh va ilmiy adabiyot havolalari"}</h2>
    <p>${isEn
      ? "This section reproduces the platform bot output available at export time. It is an automated interpretation and literature-discovery aid, not a peer-reviewed conclusion or independent validation of the model."
      : "Ushbu bo‘lim eksport vaqtida platforma botida mavjud bo‘lgan natijani aks ettiradi. Bu avtomatlashtirilgan talqin va adabiyotlarni izlash vositasi bo‘lib, taqrizdan o‘tgan ilmiy xulosa yoki modelning mustaqil validatsiyasi hisoblanmaydi."}</p>
    <div style="margin-top:10px;">${botHtml}</div>

    <h2>5. ${isEn ? "Data sources, provenance and reproducibility" : "Ma’lumot manbalari, kelib chiqishi va takrorlanuvchanlik"}</h2>
    <p>${isEn
      ? "This register is based on the analysis modules’ code paths. It documents declared inputs and known fallbacks; it is not proof that every remote source or optional local file was active in this specific run. Per-run file hashes, retrieval timestamps and dataset versions are not yet retained."
      : "Ushbu reyestr tahlil modullaridagi kod yo‘llari asosida tuzilgan. Unda kirish ma’lumotlari va ma’lum zaxira qiymatlar qayd etiladi; bu barcha masofaviy manbalar yoki ixtiyoriy lokal fayllar aynan shu ishga tushirishda ishlatilganining isboti emas. Har bir ishga tushirish uchun fayl xeshi, yuklab olish vaqti va dataset versiyasi hozircha saqlanmaydi."}</p>
    <table class="wide-table">
      <thead><tr><th>${isEn ? "Input" : "Kirish ma’lumoti"}</th><th>${isEn ? "Role" : "Vazifasi"}</th><th>${isEn ? "Provenance / limitation" : "Kelib chiqishi / cheklov"}</th><th>${isEn ? "Reference" : "Manba"}</th></tr></thead>
      <tbody>
        <tr><td>NOAA cave archives: TON-1, TON-2, KS06A-H, KS08-2-H, KS08-6; <code>scripts/build_speleothem_proxy_evidence.py</code></td><td>Published d18O / d13C proxy evidence for paleo interpretation; separate core/isotope series.</td><td>d18O: precipitation-isotope, moisture-source and circulation signal. d13C: local hydroecological signal. Neither is a direct degrees-C or mm value; modern instrumental transfer calibration remains pending. The legacy cleaned CSV route is not used by the new proxy-evidence API.</td><td><a href="https://doi.org/10.1038/srep36975">Cheng et al. (2016)</a>; NOAA DOI <a href="https://doi.org/10.25921/73x9-kn53">10.25921/73x9-kn53</a></td></tr>
        <tr><td>ERA5 / Open-Meteo archive API; <code>data/era5_master_*.csv</code></td><td>1950–2025 annual calibration/training baseline: T, apparent T, precipitation, ET₀.</td><td>Reanalysis and derived aggregates, not direct measurements at the archaeological site.</td><td><a href="https://open-meteo.com/en/docs/historical-weather-api">Open-Meteo Historical Weather API</a>; <a href="https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land">Copernicus ERA5-Land</a></td></tr>
        <tr><td>Seasonal cache: <code>data/era5_local_seasonal_*.json</code></td><td>Four-season temperature context.</td><td>Current retrieval rejects cache files without a validated sidecar and propagates network failure; the tested retrieval path does not create a synthetic series. Legacy cached files are not verified observations and are under separate quarantine review.</td><td><a href="https://open-meteo.com/en/docs/historical-weather-api">Open-Meteo Historical Weather API</a>; <code>tests/test_seasonal_fallback.py</code>.</td></tr>
        <tr><td>GloFAS / Open-Meteo Flood API; <code>data/external_sources/glofas_*.json</code></td><td>Modelled basin discharge context.</td><td>Current scientific input gates reject unverified legacy caches; missing verified data returns unavailable. The fixed 45.0 m³/s legacy substitution is not accepted. This is not a site gauge measurement.</td><td><a href="https://open-meteo.com/en/docs/flood-api">Open-Meteo Flood API</a>; <a href="https://www.globalfloods.eu/">Copernicus GloFAS</a>; <code>tests/test_scientific_fail_closed.py</code>.</td></tr>
        <tr><td>ISRIC SoilGrids API; <code>data/soilgrids_*.json</code></td><td>Modern soil property model predictions (SOC, clay, sand, pH).</td><td>Only source-specific MODELLED predictions are accepted. Legacy fallback and regional-standard caches are rejected; bonitet is disabled. Not ancient-soil evidence.</td><td><a href="https://rest.isric.org/">ISRIC SoilGrids REST API</a>; <a href="https://soilgrids.org/">SoilGrids</a></td></tr>
        <tr><td>Optional files: <code>data/kyrg_treering_master.csv</code>, <code>data/external_sources/guliya_ice_*.txt</code>, <code>data/external_sources/solar_tsi_*.txt</code></td><td>Tree-ring, Guliya ice-core and solar inputs, if files exist.</td><td>Optional local inputs; runtime presence and exact versions are not captured.</td><td><a href="https://www.ncei.noaa.gov/products/paleoclimatology/tree-ring">NOAA ITRDB</a>; <a href="https://www.ncei.noaa.gov/pub/data/paleo/icecore/trop/guliya/">Guliya study record</a>; <a href="https://www.ncei.noaa.gov/products/paleoclimatology/solar-variability">NOAA Solar Variability</a></td></tr>
        <tr><td><code>NATURAL_FORCING</code> in <code>paleo_master_cli.py</code></td><td>Legacy 21-point forcing table retained for audit only.</td><td>Source rows, variable identity, units, chronology and uncertainty are unverified; runtime interpolation and temperature response are blocked.</td><td>Underlying source metadata not specified in repository.</td></tr>
        <tr><td>Legacy generated files: <code>results/</code></td><td>Historical CSV/HTML/GeoJSON exports from prior pipeline versions.</td><td>Repository inventory snapshot (2026-12-14): 184 files; 92 filenames include 300–400 CE and 25 include negative-year ranges. Individual run manifests and complete input lineage were not found for this set. Treat as <b>UNVERIFIED_LEGACY_OUTPUT</b>, not as current scientific results.</td><td><code>results/README.md</code> and the dated repository inventory.</td></tr>
      </tbody>
    </table>
    <h3>${isEn ? "Processing and interpretation notes" : "Qayta ishlash va talqin qaydlari"}</h3>
    <ul>
      <li>${isEn ? "RF, Gradient Boosting and Gaussian Process outputs are model estimates, not direct ancient measurements." : "RF, Gradient Boosting va Gaussian Process natijalari model baholari, qadimgi bevosita o‘lchovlar emas."}</li>
      <li>${isEn ? "The new speleothem proxy-evidence product preserves source observations and only computes within-core standardized indices; it does not interpolate or extrapolate. The legacy paleo_master_cli.py interpolation path is fail-closed by the scientific formula gate and is not used by the current data-analysis API." : "Yangi speleotem proksi-dalil mahsuloti manba kuzatuvlarini saqlaydi va faqat har bir yadro ichida standartlashtirilgan indeks hisoblaydi; interpolatsiya yoki ekstrapolyatsiya qilmaydi. Eski paleo_master_cli.py interpolatsiya yo‘li ilmiy formula nazorati bilan bloklangan va amaldagi ma’lumotlar tahlili API’sida ishlatilmaydi."}</li>
      <li>${isEn ? "River discharge is scaled from a baseline using modelled precipitation; it is not an independent ancient gauge reconstruction." : "Daryo oqimi tayanch qiymatni modellashtirilgan yog‘in bilan masshtablash orqali hosil qilinadi; bu qadimgi gidrologik postning mustaqil rekonstruksiyasi emas."}</li>
      <li>${isEn ? "Crop suitability is calculated by an internal temperature/water formula; the current calculation does not directly load FAO EcoCrop." : "Ekin mosligi ichki harorat/suv formulasi bilan hisoblanadi; amaldagi hisoblash FAO EcoCrop bazasini bevosita yuklamaydi."}</li>
    </ul>
    <p><b>${isEn ? "Reproducibility limitation:" : "Takrorlanuvchanlik cheklovi:"}</b> ${isEn
      ? "A fully auditable report still requires a per-run provenance manifest: resolved filenames, SHA-256 hashes, source URLs/DOIs, retrieval timestamps, dataset versions, cache/fallback flags, code commit and model parameters. Until then, this section is a code-audited source map, not proof that each listed source was active in this run."
      : "To‘liq audit uchun har bir ishga tushirishga tegishli provenance manifesti zarur: fayl nomlari, SHA-256 xeshlari, URL/DOI, yuklab olish vaqti, dataset versiyasi, kesh/zaxira qiymat bayroqlari, kod commit’i va model parametrlari. Ungacha ushbu bo‘lim kod asosida tekshirilgan manbalar xaritasi bo‘lib, barcha manbalar aynan shu ishga tushirishda ishlatilganining isboti emas."}</p>
  </body></html>`);
  win.document.close();
  win.focus();
  setTimeout(() => {
    try {
      const seen = new Set();
      win.document.querySelectorAll("h1,h2,h3,h4").forEach(heading => {
        const key = heading.textContent.replace(/\s+/g, " ").trim().toLocaleLowerCase();
        if (!key || ![
          "data analysis — scientific results report",
          "ma’lumotlar tahlili — ilmiy natijalar hisoboti",
          "7-day weather forecast",
          "7 kunlik ob-havo prognozi",
          "distinct climatic & hydrological anomalies",
          "alohida iqlimiy va gidrologik anomaliyalar"
        ].includes(key)) return;
        if (seen.has(key)) heading.remove();
        else seen.add(key);
      });
      win.print();
    } catch (e) {}
  }, 250);
}

function downloadFullSessionJson() {
  const botText = document.getElementById("botOutputBox")?.innerText?.trim() || "";
  const anomCards = Array.from(document.querySelectorAll("#anomalyListBox > div")).map(d => d.innerText.trim());
  const payload = {
    exported_at: new Date().toISOString(),
    language: currentLang,
    site_analysis: lastAnalysisData || null,
    multi_site_comparison: lastCompareData || null,
    bot_analysis_text: botText,
    anomalies_summary: anomCards
  };
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "uzpaleoclim_all_results.json";
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

function renderAnalysisData(data) {
  lastAnalysisData = data;
  detectAndRenderAnomalies(data);
  document.getElementById("outputArea").style.display = "block";
  const siteDisp = translateSiteName(data.label);
  document.getElementById("resTitle").innerText = `${siteDisp} (${data.lat}°N, ${data.lon}°E) — ${data.start}–${data.end} CE`;
  document.getElementById("downloadLinks").innerHTML = `
    <a class="btn-sec" style="background:#059669;" href="/download?file=${encodeURIComponent(data.ml_csv)}">${currentLang === "en" ? "ML Ensemble CSV" : "ML Ansambl CSV"}</a>
    <a class="btn-sec" style="background:#0284c7;" href="/download?file=${encodeURIComponent(data.season_csv)}">${currentLang === "en" ? "4-Season CSV" : "4 Fasl CSV"}</a>
    <a class="btn-sec" style="background:#7c3aed;" href="/download?file=${encodeURIComponent(data.ml_html)}" target="_blank">${currentLang === "en" ? "Full HTML Report" : "To'liq HTML Hisobot"}</a>
  `;
  const ml = data.ml_records, sn = data.season_records;
  const avgT = (ml.reduce((a, b) => a + b.Ensemble_T_C, 0) / ml.length).toFixed(2);
  const avgP = (ml.reduce((a, b) => a + b.Ensemble_P_mm, 0) / ml.length).toFixed(1);
  const maxYoz = Math.max(...sn.map(r => r.Yoz_max)).toFixed(1);
  const minQish = Math.min(...sn.map(r => r.Qish_min)).toFixed(1);
  const extLbl = currentLang === "en" ? "ext:" : "ekst:";

  document.getElementById("kpiRow").innerHTML = `
    <div class="kpi"><div class="k-lbl">${tStr("ct_soil")}</div><div class="k-val">${uzpFmtScore(data.soil_score)}/100</div></div>
    <div class="kpi"><div class="k-lbl">${currentLang === "en" ? "Mean Annual T / Precip" : "O'rtacha Yillik T / Yog'in"}</div><div class="k-val">${avgT}°C | ${avgP} mm</div></div>
    <div class="kpi"><div class="k-lbl">${currentLang === "en" ? "Winter Min .. Summer Max" : "Qish Min .. Yoz Max"}</div><div class="k-val">${minQish}°C .. ${maxYoz}°C</div></div>
    <div class="kpi"><div class="k-lbl">${tStr("ct_crop")}</div><div class="k-val">${translateCrop(ml[0].Best_Crop)}</div></div>
  `;

  document.getElementById("mlTable").innerHTML = ml.map(r => `
    <tr>
      <td><b>${reportCalendarYear(r)}</b></td><td>${r.RF_T_C.toFixed(2)}°</td><td>${r.GBR_T_C.toFixed(2)}°</td><td>${r.GPR_T_C.toFixed(2)}°</td>
      <td style="background:#dcfce7;"><b>${r.Ensemble_T_C.toFixed(2)} ±${r.Uncertainty_C.toFixed(2)} °C</b></td>
      <td style="background:#fef3c7;"><b>${r.Ensemble_Feels_C.toFixed(2)} °C</b></td>
      <td><b>${r.Ensemble_P_mm.toFixed(1)} mm</b></td><td>${r.River_Q_m3s.toFixed(1)} m³/s</td>
      <td>${translateCrop(r.Best_Crop)}</td>
    </tr>
  `).join("");

  document.getElementById("seasonTable").innerHTML = sn.map(r => `
    <tr>
      <td><b>${reportCalendarYear(r)}</b></td>
      <td style="background:#eff6ff;">${r.Qish_min}° / <b>${r.Qish_mean}°</b> / ${r.Qish_max}° <small style="color:#64748b">(${extLbl} ${r.Qish_ext_min}°)</small></td>
      <td style="background:#f0fdf4;">${r.Bahor_min}° / <b>${r.Bahor_mean}°</b> / ${r.Bahor_max}°</td>
      <td style="background:#fef2f2;">${r.Yoz_min}° / <b>${r.Yoz_mean}°</b> / ${r.Yoz_max}° <small style="color:#64748b">(${extLbl} ${r.Yoz_ext_max}°)</small></td>
      <td style="background:#fffbeb;">${r.Kuz_min}° / <b>${r.Kuz_mean}°</b> / ${r.Kuz_max}°</td>
    </tr>
  `).join("");

  drawLineChart("tempChart", ml.map(r => r.year_CE), ml.map(r => r.Ensemble_T_C), ml.map(r => r.Ensemble_Feels_C), "#dc2626", "#d97706", currentLang === "en" ? "Air T (°C)" : "Havo T (°C)", currentLang === "en" ? "Feels-Like (°C)" : "His qil. T (°C)");
  drawLineChart("precipChart", ml.map(r => r.year_CE), ml.map(r => r.Ensemble_P_mm), ml.map(r => r.River_Q_m3s), "#2563eb", "#059669", currentLang === "en" ? "Precip (mm)" : "Yog'in (mm)", currentLang === "en" ? "River Q (m³/s)" : "Daryo Q (m³/s)");
  drawLineChart("seasonChart", sn.map(r => r.year_CE), sn.map(r => r.Yoz_max), sn.map(r => r.Qish_min), "#e11d48", "#0284c7", currentLang === "en" ? "Summer Max (°C)" : "Yoz Max (°C)", currentLang === "en" ? "Winter Min (°C)" : "Qish Min (°C)");
}

async function readApiJson(resp) {
  const contentType = (resp.headers.get("content-type") || "").toLowerCase();
  if (!contentType.includes("application/json")) {
    throw new Error(`Server returned HTTP ${resp.status} with a non-JSON response.`);
  }
  let data;
  try {
    data = await resp.json();
  } catch (e) {
    throw new Error(`Server returned HTTP ${resp.status}, but its JSON response was incomplete or invalid.`);
  }
  if (!resp.ok || (data && data.ok === false)) {
    const rawError = data && data.error;
    const message = (typeof rawError === "string" ? data.message : rawError && rawError.message)
      || (data && data.message)
      || `Request failed with HTTP ${resp.status}.`;
    throw new Error(message);
  }
  return data;
}

function renderDataAnalysisReport(data) {
  const panel=document.getElementById("calculationReadinessPanel");if(!panel)return;
  const inv=data.data_analysis||{},datasets=Array.isArray(inv.datasets)?inv.datasets:[],formulas=Array.isArray(data.formula_diagnostics)?data.formula_diagnostics:[];
  const en=currentLang==="en",tr=(uz,eng)=>en?eng:uz,esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const fmt=v=>v==null||v===""?"—":typeof v==="number"?v.toLocaleString(en?"en-US":"uz-UZ",{maximumFractionDigits:3}):esc(v);
  const formulaColumns=[
    {key:"id",label:"ID"},
    {key:"symbol",label:tr("Metod","Method")},
    {key:"units",label:tr("Birlik","Units")},
    {key:"status",label:tr("Maqom","Status")},
    {key:"permission",label:tr("Ruxsat","Permission")},
    {key:"finding",label:tr("Ilmiy izoh","Scientific note")}
  ];
  const formulaHeaders=formulaColumns.map(column=>'<th data-field="'+column.key+'">'+column.label+'</th>').join("");
  const fr=formulas.map(formula=>'<tr>'+formulaColumns.map(column=>'<td data-field="'+column.key+'">'+esc(formula[column.key]??"—")+'</td>').join("")+'</tr>').join("");
  const counts=datasets.reduce((o,x)=>{const k=x.coverage_for_requested_period||"NOT_REPORTED";o[k]=(o[k]||0)+1;return o;},{});
  const p=inv.requested_period_ce||{},period=p.start!=null&&p.end!=null?formatCalendarYear(p.start)+"–"+formatCalendarYear(p.end):"—";
  const kinds=[["OVERLAP",tr("Davrga mos","Period overlap")],["NO_OVERLAP",tr("Mos emas","No overlap")],["NOT_DOCUMENTED",tr("Hujjatsiz","Undocumented")],["NOT_REPORTED",tr("Ko‘rsatilmagan","Not reported")]],max=Math.max(1,...kinds.map(x=>counts[x[0]]||0));
  const bars=kinds.map((x,i)=>{const n=counts[x[0]]||0,w=Math.round(n/max*390),y=24+i*38;return '<text x="0" y="'+(y+14)+'" font-size="12" fill="#334155">'+esc(x[1])+'</text><rect x="150" y="'+y+'" width="'+w+'" height="20" rx="4" fill="#287b83"/><text x="'+(158+w)+'" y="'+(y+14)+'" font-size="12" fill="#334155">'+n+'</text>';}).join("");
  const cov=v=>({OVERLAP:tr("Tanlangan davrga mos","Overlaps selected period"),NO_OVERLAP:tr("Davrga mos emas","Outside selected period"),NOT_DOCUMENTED:tr("Qamrov hujjatlashtirilmagan","Coverage not documented"),NOT_REPORTED:tr("Ko‘rsatilmagan","Not reported")}[v]||v||"—");
  const rows=datasets.map(x=>'<tr><td><strong>'+esc(x.dataset_id||"—")+'</strong><br><small>'+esc(x.path||"")+'</small></td><td>'+esc(x.source||x.provenance_class||"—")+'</td><td>'+esc(x.status||"—")+'</td><td>'+fmt(x.rows)+'</td><td>'+esc(cov(x.coverage_for_requested_period))+'</td><td>'+esc((x.known_issues||[]).join("; ")||"—")+'</td></tr>').join("");

  const syn=data.analysis_conclusion||{},loc=syn.conclusions&&syn.conclusions[en?"en":"uz"]||{},cal=data.calibration_validation||{};
  const mlReadiness=data.ml_readiness||{},bayesianReadiness=cal.uncertainty?.bayesian_hierarchical_readiness||{};
  const archiveReadiness=cal.archive_specific_calibration||{},treeReadiness=archiveReadiness.tree_ring||{},speleoReadiness=archiveReadiness.speleothem_delta18o_delta13c||{};
  const datasetReasons=items=>(Array.isArray(items)?items:[]).flatMap(item=>(Array.isArray(item.reasons)?item.reasons:[]).map(reason=>(item.id||"Dataset")+": "+reason));
  const readinessItems=[
    {label:"ML training",status:mlReadiness.status,blockers:Array.isArray(mlReadiness.blockers)?mlReadiness.blockers:[]},
    {label:"Bayesian hierarchical model",status:bayesianReadiness.status,blockers:Array.isArray(bayesianReadiness.blockers)?bayesianReadiness.blockers:[]},
    {label:"Tree-ring transfer calibration",status:treeReadiness.status,blockers:datasetReasons(treeReadiness.datasets)},
    {label:"Speleothem transfer calibration",status:speleoReadiness.status,blockers:[speleoReadiness.instrumental_transfer_calibration,...datasetReasons(speleoReadiness.datasets)].filter(Boolean)}
  ];
  const readinessDetailsHtml=readinessItems.map(item=>'<section class="readiness-status-item"><h4>'+esc(item.label)+' — '+tr("tayyorlik","readiness")+'</h4><p><strong>'+tr("Maqom:","Status:")+'</strong> <code>'+esc(item.status||"NOT_REPORTED")+'</code></p>'+(item.blockers.length?'<p><strong>'+tr("Sabablar:","Reasons:")+'</strong></p><ul>'+item.blockers.map(reason=>'<li>'+esc(reason)+'</li>').join("")+'</ul>':'<p>'+tr("API alohida blocker qaytarmadi.","The API returned no explicit blockers.")+'</p>')+'</section>').join("");
  const validationPipeline=cal.independent_validation||{};
  const validationPipelineHtml='<section class="readiness-status-item"><h4>'+tr("Mustaqil validatsiya","Independent validation")+'</h4><p><strong>'+tr("Pipeline holati:","Pipeline status:")+'</strong> <code>'+esc(validationPipeline.status||"NOT_REPORTED")+'</code></p><p>'+tr("Metodlar mavjudligi model tasdiqlandi degani emas. Ular real ma’lumotlarda bajarilib, holdout natijalari tekshirilishi kerak.","Available methods do not mean a model is validated. They must be executed on real data and their holdout results reviewed.")+'</p></section>';

  panel.innerHTML='<section class="analysis-report"><h3>'+tr("Ma’lumotlar tahlili — ilmiy natijalar hisoboti","Data analysis — scientific results report")+'</h3><p><strong>'+tr("Natija turi:","Result type:")+'</strong> '+tr("Tavsifiy ma’lumotlar tahlili; iqlim rekonstruksiyasi bajarilmadi.","Descriptive data analysis; no climate reconstruction was performed.")+'</p>'+
    '<div class="kpi-row">'+[[tr("Tanlangan davr","Selected period"),period],[tr("Reyestrdagi datasetlar","Registered datasets"),fmt(inv.dataset_count??datasets.length)],[tr("Davrga mos datasetlar","Datasets overlapping period"),fmt(counts.OVERLAP||0)],[tr("Qamrovi hujjatsiz","Coverage undocumented"),fmt(counts.NOT_DOCUMENTED||0)]].map(x=>'<div class="kpi"><div class="k-lbl">'+esc(x[0])+'</div><div class="k-val">'+esc(x[1])+'</div></div>').join("")+'</div>'+
    '<div class="chart-box"><div class="chart-title">'+tr("Tanlangan davr bo‘yicha dataset qamrovi","Dataset coverage for selected period")+'</div><svg viewBox="0 0 620 190" role="img" aria-label="'+esc(tr("Dataset qamrovi taqsimoti","Dataset coverage distribution"))+'" style="width:100%;height:auto;max-width:680px"><line x1="150" y1="12" x2="150" y2="170" stroke="#cbd5e1"/>'+bars+'</svg><small style="color:#64748b">'+tr("Grafik qamrov holatini ko‘rsatadi, iqlim qiymatlarini emas.","This chart shows coverage status, not climate values.")+'</small></div>'+
    '<details class="report-accordion dataset-inventory-accordion"><summary>'+tr("Datasetlar jadvali","Dataset inventory table")+' ('+datasets.length+')</summary><div class="data-inventory-scroll"><table class="data-inventory-table"><colgroup><col><col><col><col><col><col></colgroup><thead><tr><th>Dataset / '+tr("fayl","file")+'</th><th>'+tr("Manba / provenance","Source / provenance")+'</th><th>'+tr("Holat","Status")+'</th><th>'+tr("Qatorlar","Rows")+'</th><th>'+tr("Davr qamrovi","Period coverage")+'</th><th>'+tr("Ma’lum cheklovlar","Known limitations")+'</th></tr></thead><tbody>'+(rows||'<tr><td colspan="6">—</td></tr>')+'</tbody></table></div></details>'+
    '<h4>'+tr("Ilmiy talqin va xulosa","Scientific interpretation and conclusion")+'</h4><p><strong>'+esc(loc.status_label||syn.status||"—")+'</strong></p><p class="scientific-conclusion-prose">'+esc(loc.text||tr("Mavjud dalillar faqat tanlangan davr bo‘yicha tavsifiy tahlilni qo‘llab-quvvatlaydi.","Available evidence supports descriptive analysis only for the selected period."))+'</p>'+
    '<p>'+tr("Ilmiy kalibrlangan transfer modellari:","Scientifically calibrated transfer models:")+' <strong>'+fmt(cal.scientifically_calibrated_models??0)+'</strong>. '+tr("Shu sababli hisobot qadimgi harorat yoki yog‘in qiymatlarini bermaydi.","Therefore this report does not provide numerical past temperature or precipitation estimates.")+'</p>'+
    '<h4>'+tr("Formula va metodlar reyestri","Formula and method registry")+'</h4><details class="report-accordion formula-diagnostics-accordion"><summary>'+tr("Formula diagnostikasi jadvali","Formula diagnostics table")+' ('+formulas.length+')</summary><div class="formula-diagnostics-scroll"><table class="formula-diagnostics-table"><thead><tr>'+formulaHeaders+'</tr></thead><tbody>'+(fr||'<tr><td colspan="6">—</td></tr>')+'</tbody></table></div></details>'+
    '<details><summary>'+tr("Texnik tayyorlik va validatsiya holati","Technical readiness and validation status")+'</summary>'+readinessDetailsHtml+validationPipelineHtml+'<p>'+tr("Hisoblash bajarilgan:","Calculation executed:")+' '+String(!!data.calculation_executed)+' · '+tr("Ilmiy rekonstruksiya:","Scientific reconstruction:")+' '+String(!!data.scientific_reconstruction)+'</p><p class="scientific-note">'+tr("Hisoblashning texnik bajarilishi ilmiy rekonstruksiya tasdiqlandi degani emas.","Technical execution does not mean a scientific reconstruction has been validated.")+'</p></details>'+
    '<p class="scientific-note">'+tr("G‘or izotop arxivi ushbu yodgorlik tahliliga avtomatik qo‘shilmaydi. Uni alohida “Proksi dalillari” bo‘limida yadro, proksi turi va xronologiyasi bilan ko‘ring.","The cave-isotope archive is not automatically mixed into this site analysis. Review it separately in the Proxy Evidence section by core, proxy type and chronology.")+'</p></section>';
  panel.style.display="block";
}
function renderOasisEvidenceReport(data) {
  const area=document.getElementById("oasisEvidenceResultArea"),output=document.getElementById("oasisEvidenceOutput");if(!area||!output)return;
  const en=currentLang==="en",tr=(uz,eng)=>en?eng:uz,esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const label=v=>v==null||v===""?tr("Ko‘rsatilmagan","Not reported"):String(v).replace(/_/g," ").toLowerCase();
  const units=data.comparison_units||[],matched=data.regional_evidence_records||[],outside=data.regional_evidence_outside_requested_period||[],unresolved=data.regional_evidence_period_unresolved||[],datasets=data.dataset_evidence||[],catalog=data.source_catalog||[],maps=data.historical_map_catalog||[];
  const unassigned=datasets.filter(x=>!x.region_assignment||x.region_assignment==="NOT_ESTABLISHED").length,p=data.requested_period_ce||{},period=p.start!=null&&p.end!=null?formatCalendarYear(p.start)+"–"+formatCalendarYear(p.end):"—";
  const unitRows=units.map(u=>{const name=en?(u.name?.en||u.id):(u.name?.uz||u.id),groups=u.evidence_groups||[],confirmed=groups.filter(g=>["VERIFIED","CONFIRMED"].includes(String(g.status||"").toUpperCase())).length;return '<tr><td><strong>'+esc(name)+'</strong><br><small>'+esc(u.id)+'</small></td><td>'+esc(label(u.site_membership_status))+'</td><td>'+esc(label(u.geometry_status))+'</td><td>'+(u.confirmed_polygon_available?tr("Ha","Yes"):tr("Yo‘q","No"))+'</td><td>'+(u.site_candidates||[]).length+'</td><td>'+confirmed+' / '+groups.length+'</td></tr>';}).join("");
  const sourceRows=matched.map(x=>'<tr><td>'+esc(x.id)+'</td><td>'+esc(x.study_period||"—")+'</td><td>'+esc(label(x.selected_period_status))+'</td><td>'+esc(x.citation||"—")+'</td></tr>').join("");
  const datasetRows=datasets.map(x=>'<tr><td>'+esc(x.dataset_id)+'</td><td>'+esc(x.provenance_class||"—")+'</td><td>'+esc(label(x.coverage_for_requested_period))+'</td><td>'+esc(x.region_assignment||"NOT_ESTABLISHED")+'</td></tr>').join("");
  const catalogRows=catalog.map(x=>{const url=x.url||x.doi||"",safe=/^https?:\/\//i.test(url)?'<a href="'+esc(url)+'" target="_blank" rel="noopener noreferrer">'+esc(url)+'</a>':esc(url||"—");return '<tr><td>'+esc(x.source_id||"—")+'</td><td>'+esc(x.title||"—")+'</td><td>'+esc(x.year||"—")+'</td><td>'+esc(label(x.review_status))+'</td><td>'+safe+'</td></tr>';}).join("");
  const outsideRows=outside.map(x=>'<li>'+esc(x.id)+' — '+esc(x.study_period||"—")+' — '+esc(label(x.selected_period_status))+'</li>').join("");
  const unresolvedRows=unresolved.map(x=>'<li>'+esc(x.id)+' — '+esc(x.study_period||tr("davr ko‘rsatilmagan","period not reported"))+'</li>').join("");
  const mapRows=maps.map(x=>'<tr><td>'+esc(x.map_id||x.id||"—")+'</td><td>'+esc(x.title||"—")+'</td><td>'+esc(x.year||"—")+'</td><td>'+esc(label(x.review_status||x.status))+'</td><td>'+esc(x.url||x.doi||"—")+'</td></tr>').join("");
  output.innerHTML='<section class="analysis-report"><h3>'+tr("Vohalararo dalillar taqqoslanishi","Cross-oasis evidence comparison")+'</h3><p><strong>'+tr("Tanlangan davr:","Selected period:")+'</strong> '+esc(period)+' · <strong>'+tr("Ilmiy maqom:","Scientific status:")+'</strong> '+esc(label(data.scientific_status))+'</p>'+
    '<div class="kpi-row">'+[[tr("Hududiy birliklar","Regional units"),units.length],[tr("Davrga mos manbalar","Period-matched sources"),matched.length],[tr("Davri aniqlanmagan","Unresolved dates"),unresolved.length],[tr("Hududga biriktirilmagan datasetlar","Unassigned datasets"),unassigned]].map(x=>'<div class="kpi"><div class="k-lbl">'+esc(x[0])+'</div><div class="k-val">'+x[1]+'</div></div>').join("")+'</div>'+
    '<div class="chart-box"><strong>'+tr("Taqqoslash maqomi","Comparison status")+'</strong><p>'+(data.comparison_allowed?tr("Hududiy taqqoslashga ruxsat berilgan.","Regional comparison is permitted."):tr("Sonli iqlim reytingi bloklangan. Jadval faqat geografik va daliliy tayyorlikni taqqoslaydi.","Numerical climate ranking is blocked. The table compares geographic and evidence readiness only."))+'</p><p>'+esc(data.reason||"—")+'</p></div>'+
    '<h4>'+tr("Hududlar bo‘yicha tayyorlik matritsasi","Regional readiness matrix")+'</h4><div style="overflow-x:auto"><table><thead><tr><th>'+tr("Hudud","Region")+'</th><th>'+tr("Yodgorlik mansubligi","Site membership")+'</th><th>'+tr("Geometriya","Geometry")+'</th><th>'+tr("Poligon","Polygon")+'</th><th>'+tr("Nomzod yodgorliklar","Candidate sites")+'</th><th>'+tr("Tasdiqlangan dalil guruhlari","Confirmed evidence groups")+'</th></tr></thead><tbody>'+(unitRows||'<tr><td colspan="6">—</td></tr>')+'</tbody></table></div>'+
    '<h4>'+tr("Tanlangan davrga mos manbalar","Sources matching selected period")+'</h4><div style="overflow-x:auto"><table><thead><tr><th>ID</th><th>'+tr("Tadqiqot davri","Study period")+'</th><th>'+tr("Davr holati","Period status")+'</th><th>'+tr("Iqtibos","Citation")+'</th></tr></thead><tbody>'+(sourceRows||'<tr><td colspan="4">'+tr("Mos manba qayd etilmagan.","No matching sources registered.")+'</td></tr>')+'</tbody></table></div>'+
    '<p>'+tr("Davrdan tashqaridagi manbalar:","Sources outside period:")+' '+outside.length+' · '+tr("davri aniqlanmagan:","unresolved dates:")+' '+unresolved.length+'</p>'+
    '<details><summary>'+tr("Davrdan tashqari va sanasi aniqlanmagan manbalar","Out-of-period and undated sources")+'</summary><h5>'+tr("Tanlangan davrdan tashqari","Outside selected period")+'</h5><ul>'+(outsideRows||'<li>—</li>')+'</ul><h5>'+tr("Davri aniqlanmagan","Unresolved dates")+'</h5><ul>'+(unresolvedRows||'<li>—</li>')+'</ul></details>'+
    '<details><summary>'+tr("Datasetlarning hududiy biriktirilishi","Regional assignment of datasets")+' ('+datasets.length+')</summary><div style="overflow-x:auto"><table><thead><tr><th>Dataset</th><th>Provenance</th><th>'+tr("Davr qamrovi","Period coverage")+'</th><th>'+tr("Hududiy biriktirish","Regional assignment")+'</th></tr></thead><tbody>'+(datasetRows||'<tr><td colspan="4">—</td></tr>')+'</tbody></table></div></details>'+
    '<details><summary>'+tr("Manbalar katalogi va havolalar","Source catalogue and links")+' ('+catalog.length+')</summary><div style="overflow-x:auto"><table><thead><tr><th>ID</th><th>'+tr("Manba","Source")+'</th><th>'+tr("Yil","Year")+'</th><th>'+tr("Ko‘rib chiqish holati","Review status")+'</th><th>URL / DOI</th></tr></thead><tbody>'+(catalogRows||'<tr><td colspan="5">—</td></tr>')+'</tbody></table></div></details>'+
    '<details><summary>'+tr("Tarixiy xaritalar katalogi","Historical map catalogue")+' ('+maps.length+')</summary><div style="overflow-x:auto"><table><thead><tr><th>ID</th><th>'+tr("Xarita","Map")+'</th><th>'+tr("Yil","Year")+'</th><th>'+tr("Holat","Status")+'</th><th>URL / DOI</th></tr></thead><tbody>'+(mapRows||'<tr><td colspan="5">—</td></tr>')+'</tbody></table></div></details>'+
    '<p class="scientific-note">'+tr("Nomzod yodgorliklar tasdiqlangan hududiy mansublik sifatida talqin qilinmaydi. Turli proksi qatorlari kalibrlashsiz birlashtirilmaydi; koordinata yoki taxminiy chegara asosida sonli voha reytingi tuzilmaydi.","Candidate sites are not treated as confirmed regional assignments. Proxy series are not combined without calibration, and no numerical oasis ranking is inferred from coordinates or approximate boundaries.")+'</p></section>';
  area.style.display="block";
}
async function runExploratoryCalculation() {
  const button = document.querySelector("#exploratoryControls button");
  const panel = document.getElementById("calculationReadinessPanel");
  const errorBox = document.getElementById("analysisErrorBox");
  try {
    const supplied = JSON.parse(document.getElementById("exploratoryRequestJson").value || "{}");
    const request = {
      ...supplied,
      formula_id: document.getElementById("exploratoryFormulaId").value.trim(),
      explicit_opt_in: document.getElementById("exploratoryOptIn").checked
    };
    button.disabled = true;
    const response = await fetch("/api/exploratory_calculate", {
      method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify(request)
    });
    const data = await response.json();
    if (!response.ok || data.error) throw new Error(data.message || data.error || ("HTTP " + response.status));
    panel.textContent = JSON.stringify(data, null, 2);
    panel.style.display = "block";
    errorBox.style.display = "none";
  } catch (error) {
    errorBox.textContent = "Exploratory calculation blocked: " + (error.message || String(error));
    errorBox.style.display = "block";
  } finally {
    button.disabled = false;
  }
}

function selectedCalendarPeriod() {
  const parseYear = (inputId, eraId) => {
    const raw = document.getElementById(inputId).value.trim();
    const era = document.getElementById(eraId).value;
    const year = Number(raw);
    if (!raw || !Number.isSafeInteger(year) || year < 1 || year > 200001) {
      throw new Error(currentLang === "en"
        ? "Enter a whole calendar year from 1 to 200001; year zero is not used."
        : "Yilni 1 dan 200001 gacha butun son bilan kiriting; 0-yil ishlatilmaydi.");
    }
    return era === "BCE" ? 1 - year : year;
  };
  const start = parseYear("start", "startEra");
  const end = parseYear("end", "endEra");
  if (start < -200000 || start > 3000 || end < -200000 || end > 3000) {
    throw new Error(currentLang === "en"
      ? "The currently supported analysis range is 200001 BCE to 3000 CE."
      : "Hozirgi tahlil oralig‘i 200001 BCE dan 3000 CE gacha.");
  }
  if (start > end) {
    throw new Error(currentLang === "en"
      ? "The start date must be earlier than or equal to the end date."
      : "Boshlanish sanasi tugash sanasidan oldin yoki unga teng bo‘lishi kerak.");
  }
  return {start, end};
}

function formatCalendarYear(value) {
  const year = Number(value);
  if (!Number.isFinite(year)) return "—";
  const nearestCalendarAxisYear = Math.floor(year + 0.5);
  const calendarYear = nearestCalendarAxisYear <= 0 ? 1 - nearestCalendarAxisYear : nearestCalendarAxisYear;
  const formatted = calendarYear.toLocaleString(currentLang === "en" ? "en-US" : "uz-UZ");
  return formatted + (nearestCalendarAxisYear <= 0 ? " BCE" : " CE");
}

function reportCalendarYear(value) {
  if (value && typeof value === "object") {
    const explicitLabel = value.calendar_year_label;
    if (typeof explicitLabel === "string" && explicitLabel.trim()) return explicitLabel;
    const axisYear = value.year_astronomical ?? value.year_CE ?? value.year;
    return formatCalendarYear(axisYear);
  }
  return formatCalendarYear(value);
}

function reportPeriodLabel(start, end) {
  return reportCalendarYear(start) + "–" + reportCalendarYear(end);
}

function speleothemPeriodQuery() {
  const period = selectedCalendarPeriod();
  return new URLSearchParams({start: String(period.start), end: String(period.end)});
}

function renderSpeleothemProxySummary(data) {
  const target=document.getElementById("speleothemProxySummary");if(!target)return;data=data&&typeof data==="object"?data:{};
  const series=Array.isArray(data.series)?data.series:[],records=Array.isArray(data.records)?data.records:[],en=currentLang==="en",tr=(uz,eng)=>en?eng:uz;
  const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const num=v=>v==null||!Number.isFinite(Number(v))?"—":Number(v).toLocaleString(en?"en-US":"uz-UZ",{maximumFractionDigits:3});
  const coverage=data.archive_coverage_ce_envelope||null,period=data.requested_period_ce?formatCalendarYear(data.requested_period_ce.start)+"–"+formatCalendarYear(data.requested_period_ce.end):tr("barcha nashr qilingan davrlar","all published periods");
  const framework=data.interpretation_directions||{},directions=Array.isArray(framework.directions)?framework.directions:[];
  const directionTitles={
    MOISTURE_SOURCE_AND_ATMOSPHERIC_CIRCULATION:tr("Namlik manbai va atmosfera sirkulyatsiyasi","Moisture source and atmospheric circulation"),
    EFFECTIVE_MOISTURE_CONDITIONS:tr("Samarali namlik sharoitlari","Effective moisture conditions"),
    HYDROLOGICAL_VARIABILITY:tr("Gidrologik o‘zgaruvchanlik","Hydrological variability"),
    CLIMATE_EVENTS_AND_CHRONOLOGY:tr("Iqlim hodisalari va xronologiyasi","Climate events and chronology")
  };
  const directionDescriptions={
    MOISTURE_SOURCE_AND_ATMOSPHERIC_CIRCULATION:tr("Kalsit δ18O qiymati yog‘in suvi izotop tarkibi, namlik manbai va transport yo‘nalishi hamda yirik atmosfera sirkulyatsiyasi bilan bog‘liq. Mavsumiylik, mahalliy gidrologiya va g‘or ichidagi fraksiyalanish ham hisobga olinadi.","Calcite δ18O reflects precipitation-water isotope composition, moisture source and trajectory, and large-scale atmospheric circulation, with seasonality, local hydrology and cave-fractionation effects."),
    EFFECTIVE_MOISTURE_CONDITIONS:tr("Kalsit δ13C samarali infiltratsiya, tuproq va o‘simlik mahsuldorligi, tomchilash tezligi, CO2 degazatsiyasi va kalsitning oldindan cho‘kishi (PCP) ta’siridagi mahalliy gidroekologik ko‘rsatkichdir.","Calcite δ13C is a local hydroecological signal influenced by effective infiltration, soil and vegetation productivity, drip rate, CO2 degassing and prior calcite precipitation (PCP)."),
    HYDROLOGICAL_VARIABILITY:tr("δ13C, Sr/Ca va S/Ca qatorlari birgalikda mavjud bo‘lganda g‘or suvi kimyosi, PCP va gidrologik holat o‘zgarishlarini tekshirish mumkin.","Joint δ13C, Sr/Ca and S/Ca evidence can help assess cave-water chemistry, PCP and hydrological-state variability."),
    CLIMATE_EVENTS_AND_CHRONOLOGY:tr("Har bir yadro va proksi qatorida keskin og‘ishlar, trendlar va barqaror davrlar aniqlanadi; ularning sanasi va davomiyligi xronologik noaniqlik hamda mustaqil arxivlar bilan tekshiriladi.","Identify candidate excursions, trends and stable intervals in each core/proxy series, then assess whether they are chronologically robust and consistent with independent archives.")
  };
  const directionConstraints={
    MOISTURE_SOURCE_AND_ATMOSPHERIC_CIRCULATION:[tr("Bu bevosita mahalliy yog‘in miqdori o‘lchagichi yoki havo termometri emas.","Not a direct local rainfall-amount gauge or air thermometer."),tr("Axsikent yoki Qanqaning bevosita iqlim o‘lchovi emas, mintaqaviy sirkulyatsiya va namlik manbai dalili sifatida talqin qilinadi.","Interpret as regional circulation/moisture-source evidence, not a direct Axsikent or Qanqa climate measurement.")],
    EFFECTIVE_MOISTURE_CONDITIONS:[tr("Nam-quruq sharoit uchun universal musbat yoki manfiy yo‘nalish oldindan belgilanmaydi.","No universal positive/negative wet-dry sign is assumed."),tr("Bevosita yog‘in miqdori, havo harorati yoki yagona o‘simlik turining ko‘rsatkichi emas.","Not a direct precipitation amount, air temperature or unique vegetation-type measurement.")],
    HYDROLOGICAL_VARIABILITY:[tr("Faqat yosh va chuqurligi mos, takrorlanmagan nuqtalar saralandi. Natija dastlabki.","Exploratory screen of unique matching depths and ages only.")],
    CLIMATE_EVENTS_AND_CHRONOLOGY:[tr("Hodisa sanasi yoki davomiyligini belgilashdan oldin yosh noaniqligi hisobga olinadi.","Propagate reported age uncertainty before assigning event timing or duration."),tr("Hiatus oralig‘ida interpolatsiya yoki sanalangan qatlam chegarasidan tashqariga ekstrapolyatsiya qilinmaydi.","Do not interpolate across hiatuses or extrapolate beyond dated-horizon coverage."),tr("Noaniqligi hisoblanmagan oraliq namunalar pastroq ishonchlilikda belgilanadi.","Bracketed samples without propagated uncertainty must remain explicitly lower-confidence."),tr("Proksi qatoridagi og‘ish avtomatik ravishda nomlangan yoki butun mintaqaga xos iqlim hodisasi hisoblanmaydi.","A proxy excursion is not automatically a named or region-wide climate event.")]
  };
  const directionStatus={
    AVAILABLE_FOR_PROXY_INTERPRETATION:tr("Proksi talqini uchun ma’lumot mavjud","Data available for proxy interpretation"),
    NO_REGISTERED_PROXY_DATA:tr("Proksi ma’lumoti qayd etilmagan","No registered proxy data"),
    PARTIAL_TRACE_ELEMENT_DATA_NOT_REGISTERED_FOR_TONNELNAYA:tr("Davrda mos juftlik yo‘q","No matched pairs in this period"),
    READY_FOR_MULTIPROXY_INTERPRETATION:tr("Birgalikda tahlil qilish uchun saralangan","Screened for joint interpretation"),
    CHRONOLOGY_AVAILABLE_WITH_HIATUS_AND_UNCERTAINTY_LIMITS:tr("Xronologiya mavjud; hiatus va noaniqlik cheklovlari bor","Chronology available with hiatus and uncertainty limits")
  };
  const directionCards=directions.map(d=>{
    const title=directionTitles[d.id]||d.title_uz||d.id;
    const status=directionStatus[d.status]||String(d.status||"NOT_REPORTED").replace(/_/g," ");
    const countSource=d.observation_counts_by_core||d.observation_counts_by_proxy||{};
    const counts=Object.entries(countSource).map(([key,value])=>{
      const detail=value&&typeof value==="object"?Object.entries(value).map(([core,n])=>esc(core)+": "+num(n)).join(", "):num(value);
      return esc(key)+": "+detail;
    }).join(" · ");
    const available=Array.isArray(d.available_proxy_ids)?d.available_proxy_ids:[];
    const missing=Array.isArray(d.missing_proxy_ids)?d.missing_proxy_ids:[];
    const proxyText=available.length?tr("Mavjud proksilar: ","Available proxies: ")+available.map(esc).join(", "):"";
    const missingText=missing.length?tr("Hozircha kiritilmagan: ","Not yet ingested: ")+missing.map(esc).join(", "):"";
    const constraints=(directionConstraints[d.id]||d.constraints||[]).map(x=>"<li>"+esc(x)+"</li>").join("");
    return '<div class="scientific-note" style="border:1px solid #d8e0e7;border-radius:8px;padding:10px;margin:8px 0"><strong>'+esc(title)+'</strong><div style="font-size:11px;color:#64748b;margin:4px 0">'+esc(status)+'</div><p>'+esc(directionDescriptions[d.id]||d.interpretation||"")+'</p>'+(counts?'<p style="font-size:11px">'+tr("Kuzatuvlar: ","Observations: ")+counts+'</p>':"")+(proxyText?'<p style="font-size:11px">'+proxyText+'</p>':"")+(missingText?'<p style="font-size:11px">'+missingText+'</p>':"")+(constraints?'<ul>'+constraints+'</ul>':"")+'</div>';
  }).join("");
  const grouped=new Map();
  records.forEach(r=>{const k=[r.site_id,r.core_id,r.proxy_id].join("|"),v=Number(r.measurement_value),y=Number(r.year_astronomical??r.year_CE);if(!Number.isFinite(v)||!Number.isFinite(y))return;if(!grouped.has(k))grouped.set(k,[]);grouped.get(k).push({v,y,unit:r.measurement_unit});});
  const charts=Array.from(grouped.entries()).sort((a,b)=>b[1].length-a[1].length).slice(0,6).map(([key,pts])=>{
    pts.sort((a,b)=>a.y-b.y);const vals=pts.map(p=>p.v),lo=Math.min(...vals),hi=Math.max(...vals),yr0=pts[0].y,yr1=pts[pts.length-1].y,ys=hi-lo||1,xs=yr1-yr0||1;
    const poly=pts.map(p=>(40+(p.y-yr0)/xs*560).toFixed(1)+","+(170-(p.v-lo)/ys*135).toFixed(1)).join(" ");
    const bins=8,counts=new Array(bins).fill(0);vals.forEach(v=>counts[hi===lo?0:Math.min(bins-1,Math.floor((v-lo)/(hi-lo)*bins))]++);
    const maxBin=Math.max(1,...counts),bars=counts.map((n,i)=>'<rect x="'+(12+i*34)+'" y="'+(104-Math.round(n/maxBin*86))+'" width="25" height="'+Math.round(n/maxBin*86)+'" rx="2" fill="#b77937"><title>'+n+'</title></rect>').join("");
    const name=key.split("|").join(" / ");
    return '<div class="chart-box"><div class="chart-title">'+esc(name)+' · n='+pts.length+'</div><div style="font-size:11px;color:#64748b">'+tr("Sanasi ko‘rsatilgan manba kuzatuvlari","Dated source observations")+'</div><svg viewBox="0 0 620 205" role="img" aria-label="'+esc(name)+'" style="width:100%;height:auto"><line x1="40" y1="170" x2="600" y2="170" stroke="#94a3b8"/><line x1="40" y1="25" x2="40" y2="170" stroke="#94a3b8"/><polyline points="'+poly+'" fill="none" stroke="#1d6f86" stroke-width="2.4"/><text x="40" y="190" font-size="11" fill="#475569">'+yr0.toFixed(0)+'</text><text x="600" y="190" text-anchor="end" font-size="11" fill="#475569">'+yr1.toFixed(0)+'</text><text x="8" y="22" font-size="10" fill="#475569">'+esc(pts[0].unit||"")+'</text></svg><div style="font-size:11px;color:#64748b">'+tr("Kuzatilgan qiymatlar gistogrammasi (8 interval)","Observed-value histogram (8 bins)")+'</div><svg viewBox="0 0 300 116" role="img" aria-label="Proxy value histogram" style="width:100%;height:auto"><line x1="8" y1="104" x2="292" y2="104" stroke="#94a3b8"/>'+bars+'<text x="8" y="114" font-size="9" fill="#64748b">'+num(lo)+'</text><text x="292" y="114" text-anchor="end" font-size="9" fill="#64748b">'+num(hi)+'</text></svg></div>';
  }).join("");
  const rows=series.map(x=>'<tr><td>'+esc(x.site_id)+'</td><td>'+esc(x.core_id)+'</td><td>'+esc(x.proxy_id)+'</td><td>'+num(x.selected_observations)+' / '+num(x.available_observations)+'</td><td>'+esc(formatCalendarYear(x.available_period_ce.start)+"–"+formatCalendarYear(x.available_period_ce.end))+'</td><td>'+(x.selected_period_ce?esc(formatCalendarYear(x.selected_period_ce.start)+"–"+formatCalendarYear(x.selected_period_ce.end)):"—")+'</td><td>'+(x.mean_value==null?"—":num(x.mean_value)+" "+esc(x.measurement_unit))+'</td><td>'+num(x.population_sd)+'</td><td>'+(x.minimum_value==null?"—":num(x.minimum_value)+" … "+num(x.maximum_value))+'</td></tr>').join("");
  const pairs=Object.entries(data.ton_paired_evidence?.cores||{}).map(([core,item])=>{
    const points=item.rows||[];
    if(!points.length)return "";
    const years=points.map(r=>r.year_astronomical),start=Math.min(...years),end=Math.max(...years);
    const plots=["Sr_Ca","S_Ca"].map(field=>{
      const values=points.map(r=>r[field]),low=Math.min(...values),high=Math.max(...values);
      const dots=points.map(r=>'<circle r="2" cx="'+(10+480*(r.year_astronomical-start)/(end-start||1))+'" cy="'+(88-80*(r[field]-low)/(high-low||1))+'"><title>'+esc(formatCalendarYear(r.year_astronomical))+' · '+esc(r[field])+' · 95% BP '+esc(r.age_low)+'–'+esc(r.age_high)+'</title></circle>').join("");
      return '<div><b>'+field.replace("_","/")+'</b> · '+esc(low)+' – '+esc(high)+'<svg role="img" aria-label="'+field+'" viewBox="0 0 500 96" style="width:100%;display:block;background:#f3f7f8" fill="#14675f">'+dots+'</svg></div>';
    }).join("");
    return '<details><summary>'+esc(core)+' · '+num(points.length)+' '+tr("mos nuqta","paired points")+' · '+esc(formatCalendarYear(start))+' – '+esc(formatCalendarYear(end))+'</summary>'+plots+'</details>';
  }).join("");
  target.innerHTML='<p><strong>'+tr("Tanlangan davr: ","Selected period: ")+'</strong>'+esc(period)+' · <strong>'+tr("Qaydlar: ","Observations: ")+'</strong>'+num(data.requested_period_observations)+' / '+num(data.total_source_observations)+' · <strong>'+tr("Mustaqil qatorlar: ","Independent series: ")+'</strong>'+num(data.total_core_isotope_series)+'</p>'+
    '<p><strong>'+tr("Arxiv qamrovi: ","Archive coverage: ")+'</strong>'+(coverage?formatCalendarYear(coverage.start)+"–"+formatCalendarYear(coverage.end):"—")+' ('+tr("umumiy tashqi chegara; uzluksiz qamrov emas","union envelope, not continuous coverage")+'). '+tr("Kalibrlangan transfer modellari: ","Calibrated transfer models: ")+'<strong>'+num(data.scientifically_calibrated_transfer_functions)+'</strong>.</p>'+
    '<h4>'+tr("Ilmiy talqin yo‘nalishlari","Scientific interpretation directions")+'</h4>'+(directionCards||'<p class="scientific-note">'+tr("Talqin yo‘nalishlari metama’lumoti mavjud emas.","Interpretation-direction metadata is unavailable.")+'</p>')+
    '<p class="scientific-note">'+tr("TON-1/TON-2 — mintaqaviy paleoiqlim dalillari; ular Axsikent yoki Qanqaning bevosita o‘lchovi emas. Harorat (°C) va yog‘in (mm) transferlari kalibrlash hamda mustaqil validatsiyagacha o‘chirilgan.","TON-1/TON-2 are regional paleoclimate evidence, not direct measurements at Axsikent or Qanqa. Temperature (°C) and precipitation (mm) transfers remain disabled pending calibration and independent validation.")+'</p>'+
    pairs+
    '<h4>'+tr("Kuzatuv qatorlari grafiklari va gistogrammalar","Observed-series charts and histograms")+'</h4>'+(charts||'<p class="scientific-note">'+tr("Grafik uchun sanasi va sonli qiymati bor qayd topilmadi; qiymatlar taxmin qilinmadi.","No dated numeric observations are available to plot; no values were inferred.")+'</p>')+
    '<h4>'+tr("Proksi qatorlari statistik jadvali","Proxy-series statistics table")+'</h4><div style="overflow-x:auto"><table style="width:100%;border-collapse:collapse;font-size:11px"><thead><tr><th>'+tr("G‘or","Site")+'</th><th>'+tr("Yadro","Core")+'</th><th>'+tr("Proksi","Proxy")+'</th><th>'+tr("Tanlangan / jami","Selected / total")+'</th><th>'+tr("Mavjud davr","Available period")+'</th><th>'+tr("Tanlangan davr","Selected period")+'</th><th>'+tr("O‘rtacha","Mean")+'</th><th>SD</th><th>Min–max</th></tr></thead><tbody>'+rows+'</tbody></table></div>'+
    '<p style="color:#64748b;margin-top:8px">'+tr("Har bir yadro–proksi qatori alohida hisoblangan. O‘lchovlar harorat yoki yog‘in bahosi emas; grafiklar faqat manba kuzatuvlaridan tuzilgan.","Each core–proxy series is summarized independently. These measurements are not temperature or precipitation estimates; plots use source observations only.")+'</p>';
}
async function analyzeSpeleothemProxyEvidence() {
  const button = document.getElementById("speleothemAnalyzeBtn");
  const target = document.getElementById("speleothemProxySummary");
  button.disabled = true;
  target.textContent = "Nashr qilingan proksi qatorlari tahlil qilinmoqda…";
  try {
    const query = speleothemPeriodQuery();
    const suffix = query.toString() ? "?" + query.toString() : "";
    const response = await fetch("/api/speleothem_proxy_evidence.json" + suffix, {cache:"no-store"});
    const data = await readApiJson(response);
    if (!Array.isArray(data.series)) throw new Error("Speleothem API returned no series inventory.");
    renderSpeleothemProxySummary(data);
  } catch (error) {
    target.textContent = error.message || String(error);
  } finally {
    button.disabled = false;
  }
}

async function downloadSpeleothemProxyEvidence() {
  const button = document.getElementById("speleothemProxyExportBtn");
  const status = document.getElementById("speleothemProxyExportStatus");
  button.disabled = true;
  status.textContent = currentLang === "en" ? "Preparing source-matched isotope proxy rows..." : "Manbaga mos izotop proksi qatorlari tayyorlanmoqda...";
  try {
    const query = speleothemPeriodQuery();
    const suffix = query.toString() ? "?" + query.toString() : "";
    const response = await fetch("/api/speleothem_proxy_evidence.csv" + suffix, {cache:"no-store"});
    if (!response.ok) throw new Error("HTTP " + response.status);
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "speleothem_proxy_evidence_" +
      (query.get("start") ?? "all") + "_" + (query.get("end") ?? "all") + "_calendar_years.csv";
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
    status.textContent = currentLang === "en" ? "Proxy CSV prepared. Rows are source observations, not climate estimates." : "Proksi CSV tayyor. Qatorlar manba kuzatuvlari, iqlim baholari emas.";
  } catch (error) {
    status.textContent = (error.message || String(error));
  } finally {
    button.disabled = false;
  }
}

const speleothemSummaryTarget = document.getElementById("speleothemProxySummary");
if (speleothemSummaryTarget) {
  speleothemSummaryTarget.textContent = "Natijalarni ko‘rish uchun yuqorida tahlil davrini tanlang va hisoblashni boshlang.";
}

async function runAll() {
  const btn = document.getElementById("runBtn");
  const errorBox = document.getElementById("analysisErrorBox");
  const panel = document.getElementById("calculationReadinessPanel");
  let selectedPeriod;
  try {
    selectedPeriod = selectedCalendarPeriod();
  } catch (error) {
    errorBox.textContent = error.message || String(error);
    errorBox.style.display = "block";
    return;
  }
  const startYear = selectedPeriod.start;
  const endYear = selectedPeriod.end;
  btn.disabled = true;
  btn.innerText = currentLang === "en" ? "Analyzing registered data..." : "Mavjud ma’lumotlar tahlil qilinmoqda...";
  errorBox.style.display = "none";
  document.getElementById("outputArea").style.display = "none";
  panel.style.display = "none";
  const q = new URLSearchParams({
    start: String(startYear),
    end: String(endYear)
  });
  try {
    const resp = await fetch("/api/data_analysis?" + q.toString(), {cache:"no-store"});
    const data = await readApiJson(resp);
    renderDataAnalysisReport(data);
  } catch (error) {
    errorBox.textContent = (currentLang === "en" ? "Data analysis unavailable: " : "Ma’lumotlar tahlili mavjud emas: ") + friendlyServiceError(error, currentLang === "en");
    errorBox.style.display = "block";
  } finally {
    btn.disabled = false;
    btn.innerText = tStr("btn_run");
  }
}

function drawMultiSeries(svgId, seriesObj, metricKey) {
  const svg = document.getElementById(svgId);
  const colors = ["#dc2626", "#2563eb", "#059669", "#d97706", "#7c3aed", "#0891b2", "#be123c"];
  const names = Object.keys(seriesObj);
  if (!names.length) return;
  const years = seriesObj[names[0]].years;
  let allVals = [];
  names.forEach(n => { allVals = allVals.concat(seriesObj[n][metricKey]); });
  let minV = Math.min(...allVals), maxV = Math.max(...allVals);
  if (maxV - minV < 0.5) { minV -= 0.5; maxV += 0.5; }
  const w = 460, h = 195, padL = 42, padR = 14, padT = 26, padB = 26;
  const xStep = (w - padL - padR) / Math.max(years.length - 1, 1);
  const yScale = v => padT + (h - padT - padB) * (1 - (v - minV) / (maxV - minV));
  let paths = "", legends = "", xLabels = "";
  names.forEach((n, idx) => {
    const c = colors[idx % colors.length];
    const arr = seriesObj[n][metricKey];
    const siteName = seriesObj[n].name || n;
    let d = "";
    arr.forEach((val, i) => {
      const x = padL + i * xStep, y = yScale(val);
      d += (i === 0 ? "M" : "L") + x.toFixed(1) + "," + y.toFixed(1) + " ";
      paths += `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="2.7" fill="${c}"><title>${translateSiteName(siteName)} (${years[i]} CE): ${val}</title></circle>`;
    });
    paths += `<path d="${d}" fill="none" stroke="${c}" stroke-width="2"/>`;
    const lx = padL + (idx % 3) * 138, ly = idx < 3 ? 10 : 21;
    legends += `<rect x="${lx}" y="${ly-5}" width="8" height="4" fill="${c}"/><text x="${lx+11}" y="${ly}" font-size="9.5" fill="#1e293b">${translateSiteName(siteName).split(" ")[0]}</text>`;
  });
  const labelEvery = Math.max(1, Math.ceil(years.length / 7));
  years.forEach((yr, i) => {
    if (i % labelEvery === 0 || i === years.length - 1) {
      const x = padL + i * xStep;
      xLabels += `<text x="${x.toFixed(1)}" y="${h - 7}" font-size="9.5" fill="#475569" text-anchor="middle">${yr}</text>`;
    }
  });
  svg.innerHTML = `<line x1="${padL}" y1="${padT}" x2="${padL}" y2="${h-padB}" stroke="#cbd5e1"/><line x1="${padL}" y1="${h-padB}" x2="${w-padR}" y2="${h-padB}" stroke="#cbd5e1"/><text x="5" y="${padT+6}" font-size="10" fill="#64748b">${maxV.toFixed(1)}</text><text x="5" y="${h-padB}" font-size="10" fill="#64748b">${minV.toFixed(1)}</text>${paths}${legends}${xLabels}`;
}

let selectedCompareKeys = [];
let lastCompareData = null;

function renderCompareChips() {
  const box = document.getElementById("selectedChips");
  if (!box) return;
  box.innerHTML = selectedCompareKeys.map(k => {
    const label = PRESETS[k] ? translateSiteName(PRESETS[k].name) : k;
    return `<span style="background:#e0f2fe;color:#0369a1;padding:5px 10px;border-radius:16px;font-size:12px;font-weight:600;display:inline-flex;align-items:center;gap:6px;">${label} <b onclick="removeCompareKey('${k}')" style="cursor:pointer;color:#be123c;">×</b></span>`;
  }).join("");
}

function addSiteToCompare() {
  const k = document.getElementById("cmpSiteSelect").value;
  if (k && k !== "custom" && !selectedCompareKeys.includes(k)) {
    selectedCompareKeys.push(k);
    renderCompareChips();
  }
}

function removeCompareKey(k) {
  selectedCompareKeys = selectedCompareKeys.filter(x => x !== k);
  renderCompareChips();
}

function redrawCompareCharts() {
  if (!lastCompareData) return;
  const mL = document.getElementById("metricLeft");
  const mR = document.getElementById("metricRight");
  document.getElementById("cmpLeftTitle").innerText = mL.options[mL.selectedIndex].text;
  document.getElementById("cmpRightTitle").innerText = mR.options[mR.selectedIndex].text;
  drawMultiSeries("cmpTempSvg", lastCompareData.series, mL.value);
  drawMultiSeries("cmpPrecipSvg", lastCompareData.series, mR.value);
  refreshExportPanel();
}

function renderCompareData(data) {
  lastCompareData = data;
  document.getElementById("compareResultArea").style.display = "block";
  document.getElementById("cmpTitle").innerText = currentLang === "en"
    ? `${data.summary.length} Sites Comparative Results (${data.start}–${data.end} CE)`
    : `${data.summary.length} ta Yodgorlik Qiyosiy Natijasi (${data.start}–${data.end} CE)`;
  document.getElementById("cmpDownloads").innerHTML = `
    <a class="btn-sec" style="background:#059669;" href="/download?file=${encodeURIComponent(data.csv)}">CSV</a>
    <a class="btn-sec" style="background:#7c3aed;" href="/download?file=${encodeURIComponent(data.html)}" target="_blank">HTML</a>
  `;
  document.getElementById("cmpTableBody").innerHTML = data.summary.map(r => `
    <tr>
      <td><b>${translateSiteName(r.name)}</b><br><small style="color:#64748b">${r.site_id} · ${r.lat}°N, ${r.lon}°E</small>
        <br><small style="color:#64748b">${r.geography_status}: ${r.candidate_region_ids || r.region_id || "unassigned"}</small>
        <br><small style="color:#64748b">${r.classification_reference || (currentLang === "en" ? "No citation supplied" : "Havola berilmagan")} (${r.classification_citation_status})</small>
        <br><small style="color:#64748b">${currentLang === "en" ? "Occupation chronology" : "Mashg‘ulot xronologiyasi"}: ${r.occupation_chronology_status}</small>
      </td>
      <td><b>${uzpFmtScore(r.soil_score)}</b>/100</td>
      <td style="background:#fef2f2;"><b>${r.avg_T_C}°C</b></td>
      <td>${r.avg_Feels_C}°C</td>
      <td style="background:#eff6ff;">${r.qish_min_C}° / <b>${r.qish_mean_C}°</b></td>
      <td style="background:#f0fdf4;">${r.bahor_mean_C}°C</td>
      <td style="background:#fff1f2;"><b>${r.yoz_mean_C}°</b> / ${r.yoz_max_C}°</td>
      <td style="background:#fffbeb;">${r.kuz_mean_C}°C</td>
      <td style="background:#ecfdf5;"><b>${r.avg_P_mm} mm</b></td>
      <td><b>${r.avg_River_Q} m³/s</b></td>
      <td><b>${translateCrop(r.best_crop)}</b></td>
    </tr>
  `).join("");
  redrawCompareCharts();
}

function renderScientificAuditTable(host, columns, rows) {
  if (!host) return;
  host.replaceChildren();
  const table = document.createElement("table");
  table.style.width = "100%";
  table.style.borderCollapse = "collapse";
  const head = document.createElement("tr");
  columns.forEach(column => {
    const cell = document.createElement("th");
    cell.textContent = column.label;
    cell.style.textAlign = "left";
    cell.style.padding = "7px";
    cell.style.borderBottom = "1px solid #cbd5e1";
    head.appendChild(cell);
  });
  table.appendChild(head);
  rows.forEach(item => {
    const row = document.createElement("tr");
    columns.forEach(column => {
      const cell = document.createElement("td");
      const value = column.value(item);
      cell.textContent = value == null || value === "" ? "—" :
        (typeof value === "string" ? value : JSON.stringify(value));
      cell.style.padding = "7px";
      cell.style.verticalAlign = "top";
      cell.style.borderBottom = "1px solid #e2e8f0";
      cell.style.fontSize = "12px";
      row.appendChild(cell);
    });
    table.appendChild(row);
  });
  host.appendChild(table);
}

async function runScientificStatusAudit() {
  const button=document.getElementById("scientificStatusAuditBtn"),area=document.getElementById("scientificStatusAuditArea"),summary=document.getElementById("scientificStatusAuditSummary");if(!button||!area||!summary)return;
  button.disabled=true;button.textContent=currentLang==="en"?"Running audit...":"Audit bajarilmoqda...";
  try{
    const response=await fetch("/api/scientific_status_audit",{cache:"no-store"}),data=await readApiJson(response);
    const ds=data.dataset_summary||{},fs=data.formula_summary||{},phase=data.phase1_data_audit||{},ml=data.ml||{},bayes=data.bayesian||{};
    const en=currentLang==="en",tr=(uz,eng)=>en?eng:uz,esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
    const findings=[];
    if((ml.scientifically_calibrated_models||0)===0)findings.push([tr("Tasdiqlangan kalibrlash modeli yo‘q","No scientifically calibrated model"),tr("Natijalarni paleoiqlim rekonstruksiyasi deb ko‘rsatib bo‘lmaydi. Proksi–iqlim transfer-kalibrlashi va mustaqil back-test talab qilinadi.","Outputs cannot be presented as palaeoclimate reconstructions. Proxy-to-climate transfer calibration and independent back-testing are required.")]);
    if((phase.parse_failure_count||0)>0)findings.push([tr("Fayllarni o‘qishda xatolar bor","File parsing failures"),tr(phase.parse_failure_count+" ta faylni parser o‘qiy olmadi; ularni alohida tekshirish kerak.",phase.parse_failure_count+" file(s) could not be parsed and require separate review.")]);
    if((phase.not_verified_file_count||0)>0)findings.push([tr("Tekshirilmagan manbalar qolgan","Unverified source files remain"),tr(phase.not_verified_file_count+" ta fayl NOT_VERIFIED holatida. Manba, birlik, xronologiya va qamrovni tasdiqlash zarur.",phase.not_verified_file_count+" files remain NOT_VERIFIED. Source, units, chronology and coverage need confirmation.")]);
    if((ds.regional_assignment_confirmed_count||0)===0)findings.push([tr("Hududiy biriktirish tasdiqlanmagan","Regional assignments are not confirmed"),tr("Yodgorlik va datasetlar koordinata yoki taxminiy chegaraga qarab vohaga avtomatik biriktirilmaydi.","Sites and datasets are not automatically assigned to oases by coordinates or approximate boundaries.")]);
    if((fs.scientifically_confirmed_count||0)<(fs.registered_count||0))findings.push([tr("Formulalarning bir qismi tekshiruvdan o‘tmagan","Some formulas remain unverified"),tr(fs.scientifically_confirmed_count+" / "+fs.registered_count+" formula tasdiqlangan. Qolganlari uchun birlik, taxmin, manba va validatsiya talablari zarur.",fs.scientifically_confirmed_count+" of "+fs.registered_count+" formulas are confirmed. Remaining methods need documented units, assumptions, sources and validation.")]);
    findings.push([tr("ML va Bayesian modullari","ML and Bayesian modules"),"ML: "+(ml.status||"—")+"; Bayesian: "+(bayes.status||"—")+". "+(ml.blockers||[]).concat(bayes.blockers||[]).join(" ")]);
    summary.innerHTML='<div class="kpi-row">'+[[tr("Datasetlar","Datasets"),ds.registered_count??"—"],[tr("Tasdiqlangan formulalar","Confirmed formulas"),(fs.scientifically_confirmed_count??0)+" / "+(fs.registered_count??0)],[tr("Parse xatolari","Parse failures"),phase.parse_failure_count??0],[tr("NOT_VERIFIED fayllar","NOT_VERIFIED files"),phase.not_verified_file_count??0]].map(x=>'<div class="kpi"><div class="k-lbl">'+esc(x[0])+'</div><div class="k-val">'+esc(x[1])+'</div></div>').join("")+'</div><h4>'+tr("Auditning asosiy xulosalari","Key audit findings")+'</h4><div class="audit-findings">'+findings.map(x=>'<article class="chart-box"><strong>'+esc(x[0])+'</strong><p>'+esc(x[1])+'</p></article>').join("")+'</div>';
    renderScientificAuditTable(document.getElementById("scientificDatasetAuditTable"),[{label:"Dataset ID",value:x=>x.dataset_id},{label:tr("Manba / fayl","Source / file"),value:x=>x.source+" | "+x.path},{label:tr("Davr","Period"),value:x=>x.period},{label:tr("Hududiy aloqa","Regional assignment"),value:x=>x.regional_link},{label:tr("Tekshiruv holati","Review status"),value:x=>x.review_status+" / "+x.declared_status},{label:tr("Cheklovlar","Limitations"),value:x=>(x.limitations||[]).join("; ")}],data.datasets||[]);
    renderScientificAuditTable(document.getElementById("scientificFormulaAuditTable"),[{label:"ID",value:x=>x.id},{label:tr("Formula / metod","Formula / method"),value:x=>x.symbol+" | "+x.expression},{label:tr("Birliklar","Units"),value:x=>x.units},{label:tr("Maqom / izoh","Status / note"),value:x=>x.review_category+" | "+x.review_explanation+" | "+x.finding},{label:tr("Talablar","Requirements"),value:x=>(x.requirements||[]).join("; ")}],data.formulas||[]);
    renderScientificAuditTable(document.getElementById("scientificRuntimeAuditTable"),[{label:"Formula ID",value:x=>x.formula_id},{label:tr("Ijrochi","Handler"),value:x=>x.handler},{label:tr("Kod / test","Code / test"),value:x=>(x.handler_registered?"registered":"missing")+" / "+x.unit_regression_suite},{label:tr("Ilmiy maqom","Scientific status"),value:x=>x.scientific_validation},{label:tr("Natija yorlig‘i","Result label"),value:x=>x.result_label}],data.runtime_implementations||[]);
    renderScientificAuditTable(document.getElementById("scientificFileAuditTable"),[{label:tr("Fayl","File"),value:x=>x.path},{label:"Format",value:x=>x.format},{label:"Audit",value:x=>x.audit_status},{label:"Parse",value:x=>x.parse_status},{label:tr("Qatorlar","Rows"),value:x=>x.row_count},{label:tr("Belgilar","Flags"),value:x=>(x.flags||[]).join("; ")}],phase.files||[]);
    document.getElementById("scientificMLAudit").textContent="Status: "+(ml.status||"—")+"\\nTraining matrix: "+ml.training_matrix_created+"\\nScientifically calibrated models: "+ml.scientifically_calibrated_models+"\\n\\nBlockers:\\n- "+(ml.blockers||[]).join("\\n- ");
    document.getElementById("scientificBayesianAudit").textContent="Status: "+(bayes.status||"—")+"\\nActivated: "+bayes.activated+"\\nChronology inventory: "+bayes.chronology_inventory+"\\n\\nBlockers:\\n- "+(bayes.blockers||[]).join("\\n- ");
    document.getElementById("scientificPhase1AuditDetails").textContent=JSON.stringify({total_bytes:phase.total_bytes,format_counts:phase.format_counts,parse_failures:phase.parse_failures,dataset_registry:phase.dataset_registry,archaeological_site_registry:phase.archaeological_site_registry,d18o_source_audit:phase.d18o_source_audit,d13c_source_audit:phase.d13c_source_audit,tree_ring_sources:phase.tree_ring_sources,era5_findings:phase.era5_findings,required_dataset_fields:ml.required_dataset_fields,required_method_fields:ml.required_method_fields},null,2);
    document.getElementById("scientificAuditInterpretation").textContent=data.interpretation||"";area.style.display="block";
  }catch(error){summary.textContent=error.message||String(error);area.style.display="block";}
  finally{button.disabled=false;button.textContent=currentLang==="en"?"Check scientific status":"Ilmiy holatni tekshirish";}
}
async function runRegionalProxyCalculation() {
  const button = document.getElementById("regionalProxyCalcBtn");
  const area = document.getElementById("regionalProxyCalcArea");
  const output = document.getElementById("regionalProxyCalcOutput");
  const status = document.getElementById("cmpFilterStatus");
  const region = document.getElementById("cmpRegionFilter");
  if (!button || !area || !output || !region || !region.value) {
    if (status) status.textContent = currentLang === "en"
      ? "Select a region first." : "Avval hududni tanlang.";
    return;
  }
  let query;
  try {
    query = speleothemPeriodQuery();
  } catch (error) {
    if (status) status.textContent = error.message || String(error);
    return;
  }
  query.set("region_id", region.value);
  button.disabled = true;
  button.textContent = currentLang === "en" ? "Calculating proxy series..." : "Proksi qatorlari hisoblanmoqda...";
  if (status) status.textContent = "";
  try {
    const response = await fetch("/api/regional_proxy_calculation?" + query.toString(), {cache:"no-store"});
    const data = await readApiJson(response);
    const regional = data.regional_series || [];
    const context = data.unassigned_comparison_series || [];
    const lines = [
      "Status: " + data.status,
      "Region: " + data.region_id,
      "Period CE: " + data.requested_period_ce.start + "–" + data.requested_period_ce.end,
      "Source observations: " + data.counts.source_observations_in_period,
      "Independent series: " + data.counts.independent_series_in_period,
      "Confirmed region-assigned series: " + data.counts.region_assigned_series,
      "",
      "Regional series (confirmed assignments only):",
      ...(regional.length ? regional.map(s => s.site_id + " / " + s.core_id + " / " + s.proxy_id +
        " | n=" + s.n + " | mean=" + s.mean + " " + s.measurement_unit +
        " | SD=" + s.population_sd) : ["None: no confirmed archive-to-region assignments are registered."]),
      "",
      "Unassigned comparison series (not attributed to this region):",
      ...(context.length ? context.map(s => s.site_id + " / " + s.core_id + " / " + s.proxy_id +
        " | n=" + s.n + " | mean=" + s.mean + " " + s.measurement_unit +
        " | SD=" + s.population_sd) : ["No proxy records in selected period."]),
      "",
      "Temperature/precipitation: " + data.temperature_precipitation.status,
      "Method: " + JSON.stringify(data.method),
      "Limitations: " + data.limitations.join(" ")
    ];
    output.textContent = lines.join("\\n");
    const tableHost = document.getElementById("regionalProxyTable");
    const chartHost = document.getElementById("regionalProxyCharts");
    if (tableHost) {
      tableHost.replaceChildren();
      const table = document.createElement("table");
      const head = document.createElement("tr");
      ["Site", "Core", "Proxy", "n", "Mean", "SD", "Unit", "Regional status"].forEach(label => {
        const cell = document.createElement("th"); cell.textContent = label; head.appendChild(cell);
      });
      table.appendChild(head);
      [...regional, ...context].forEach(series => {
        const row = document.createElement("tr");
        const assigned = regional.indexOf(series) !== -1;
        [
          series.site_id, series.core_id, series.proxy_id, series.n,
          series.mean, series.population_sd, series.measurement_unit,
          assigned ? "CONFIRMED REGION ASSIGNMENT" : "UNASSIGNED COMPARISON ONLY"
        ].forEach(value => {
          const cell = document.createElement("td");
          cell.textContent = value == null ? "—" : String(value);
          row.appendChild(cell);
        });
        table.appendChild(row);
      });
      tableHost.appendChild(table);
    }
    if (chartHost) {
      chartHost.replaceChildren();
      context.forEach(series => {
        const points = (series.records || []).filter(item => Number.isFinite(item.z_score));
        if (points.length < 2) return;
        const years = points.map(item => Number(item.year_ce));
        const zs = points.map(item => Number(item.z_score));
        const minYear = Math.min(...years), maxYear = Math.max(...years);
        const minZ = Math.min(...zs), maxZ = Math.max(...zs);
        const spanYear = maxYear - minYear || 1;
        const spanZ = maxZ - minZ || 1;
        const coords = points.map(item => {
          const x = 42 + ((Number(item.year_ce) - minYear) / spanYear) * 570;
          const y = 176 - ((Number(item.z_score) - minZ) / spanZ) * 140;
          return x.toFixed(2) + "," + y.toFixed(2);
        }).join(" ");
        const card = document.createElement("div");
        card.className = "chart-box";
        const title = document.createElement("div");
        title.className = "chart-title";
        title.textContent = series.site_id + " / " + series.core_id + " / " + series.proxy_id +
          " — " + (regional.indexOf(series) !== -1 ? "regional assignment confirmed" : "unassigned comparison series");
        const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
        svg.setAttribute("viewBox", "0 0 640 220");
        svg.setAttribute("role", "img");
        svg.setAttribute("aria-label", "Within-series standardized proxy values through selected CE period");
        svg.innerHTML = '<line x1="42" y1="176" x2="612" y2="176" stroke="#94a3b8"/>' +
          '<line x1="42" y1="26" x2="42" y2="176" stroke="#94a3b8"/>' +
          '<polyline points="' + coords + '" fill="none" stroke="#2563eb" stroke-width="2.5"/>' +
          '<text x="42" y="202" font-size="11" fill="#475569">' + minYear.toFixed(0) + ' CE</text>' +
          '<text x="612" y="202" text-anchor="end" font-size="11" fill="#475569">' + maxYear.toFixed(0) + ' CE</text>' +
          '<text x="8" y="32" font-size="11" fill="#475569">z</text>';
        svg.style.width = "100%";
        svg.style.height = "auto";
        card.appendChild(title);
        card.appendChild(svg);
        chartHost.appendChild(card);
      });
    }
    area.style.display = "block";
  } catch (error) {
    if (status) status.textContent = (currentLang === "en" ? "Proxy calculation unavailable: " : "Proksi hisoblash bajarilmadi: ") + (error.message || String(error));
  } finally {
    button.disabled = false;
    button.textContent = currentLang === "en" ? "Calculate selected-region proxies" : "Tanlangan hudud proksilarini hisoblash";
  }
}

async function runCompare() {
  syncOasisPeriodToMain();
  const btn = document.getElementById("cmpBtn");
  const status = document.getElementById("cmpFilterStatus");
  let q;
  try {
    q = speleothemPeriodQuery();
  } catch (error) {
    if (status) status.textContent = error.message || String(error);
    return;
  }
  btn.disabled = true;
  btn.innerText = currentLang === "en" ? "Comparing evidence..." : "Dalillar taqqoslanmoqda...";
  if (status) status.textContent = "";
  try {
    const resp = await fetch("/api/oasis_comparison?" + q.toString(), {cache:"no-store"});
    const data = await readApiJson(resp);
    renderOasisEvidenceReport(data);
  } catch (error) {
    if (status) status.textContent = "Comparison unavailable: " + (error.message || String(error));
  } finally {
    btn.disabled = false;
    btn.innerText = tStr("btn_cmp");
  }
}

let lastFeedbackItems = null;
function renderFeedbackItems(items) {
  lastFeedbackItems = Array.isArray(items) ? items : [];
  const boxes = [document.getElementById("fbList"), document.getElementById("wFbList")].filter(Boolean);
  if (!boxes.length) return;
  boxes.forEach(box => {
    box.replaceChildren();
    if (!lastFeedbackItems.length) {
      const empty = document.createElement("div");
      empty.style.cssText = "font-size:12.5px;color:#64748b;font-style:italic;";
      empty.textContent = tStr("empty_fb");
      box.appendChild(empty);
      return;
    }
    lastFeedbackItems.forEach(it => {
      const card = document.createElement("div");
      card.style.cssText = "background:#f8fafc;border:1px solid #e2e8f0;border-left:4px solid #0f766e;border-radius:8px;padding:11px 14px;";
      const header = document.createElement("div");
      header.style.cssText = "display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;flex-wrap:wrap;gap:6px;";
      const identity = document.createElement("div");
      const author = document.createElement("b");
      author.style.cssText = "font-size:13px;color:#0f172a;";
      author.textContent = String(it.author ?? "");
      const category = document.createElement("span");
      category.style.cssText = "font-size:11px;background:#e0f2fe;color:#0369a1;padding:2px 8px;border-radius:10px;margin-left:6px;";
      category.textContent = String(it.category ?? "");
      identity.append(author, category);
      const created = document.createElement("span");
      created.style.cssText = "font-size:11.5px;color:#64748b;";
      created.textContent = String(it.created_at ?? "");
      header.append(identity, created);
      const body = document.createElement("div");
      body.style.cssText = "font-size:13px;color:#334155;line-height:1.5;white-space:pre-wrap;";
      body.textContent = String(it.text ?? "");
      card.append(header, body);
      box.appendChild(card);
    });
  });
}

async function loadFeedback() {
  try {
    const resp = await fetch("/api/feedback");
    const items = await resp.json();
    renderFeedbackItems(items);
  } catch (e) {}
}

async function submitFeedback() {
  const author = (document.getElementById("fbAuthor").value || (currentLang === "en" ? "Anonymous Researcher" : "Anonim tadqiqotchi")).trim();
  const category = document.getElementById("fbCategory").value;
  const text = document.getElementById("fbText").value.trim();
  if (!text) return;
  const resp = await fetch("/api/feedback", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ author, category, text })
  });
  if (resp.ok) { document.getElementById("fbText").value = ""; await loadFeedback(); }
}

async function submitWelcomeFeedback() {
  const author = (document.getElementById("wFbAuthor").value || (currentLang === "en" ? "Anonymous User" : "Anonim foydalanuvchi")).trim();
  const category = document.getElementById("wFbCategory").value;
  const text = document.getElementById("wFbText").value.trim();
  if (!text) return;
  const resp = await fetch("/api/feedback", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ author, category, text })
  });
  if (resp.ok) { document.getElementById("wFbText").value = ""; await loadFeedback(); }
}


function translateBotTextToEn(str) {
    if (!str) return "";
    return str
      .replace("Fasllik Natijalar Tahlili", "Seasonal Results Analysis")
      // fixed syntax error line
      .replace("Qish:", "Winter:")
      .replace("Bahor:", "Spring:")
      .replace("Yoz:", "Summer:")
      .replace("Kuz:", "Autumn:")
      .replace("o[‘’']rtacha", "mean")
      .replace("maksimal o[‘’']rtacha", "mean max")
      .replace("diapazon:", "range:")
      .replace("eng sovuq qish:", "coldest winter:")
      .replace("eng issiq yoz:", "hottest summer:")
      .replace("davr oxirida qish min o[‘’']zgarishi:", "end-of-period winter min change:")
      .replace("davr oxirida yoz max o[‘’']zgarishi:", "end-of-period summer max change:")
      .replace("Yog[‘’']in va daryo oqimi:", "Precipitation & river discharge:")
      .replace("Yillik o[‘’']rtacha yog[‘’']ingarchilik", "Mean annual precipitation")
      .replace("o[‘’']zgarish:", "change:")
      .replace("eng nam:", "wettest:")
      .replace("eng qurg[‘’']oqchil:", "driest:")
      .replace("Daryo oqimi o[‘’']rtacha", "Mean river discharge")
      .replace("Tuproq, ekin va ML aniqligi:", "Soil, crop & ML accuracy:")
      .replace("SoilGrids model prognozi", "SoilGrids model prediction")
      .replace("dominant tavsiya etilgan ekin", "dominant recommended crop")
      .replace("davrda", "periods")
      .replace("Top-3 ML ansambl o[‘’']rtacha noaniqligi", "Top-3 ML ensemble mean uncertainty")
      .replace("Mavzuga oid manba qidiruvi:", "Topic literature search:")
      .replace("\bda\b", "at");
  }
function runFreeAiBot() {
  const out=document.getElementById("botOutputBox");
  const btn=document.getElementById("botRunBtn");
  const site=(document.getElementById("siteName")?.value||"tanlangan obyekt").trim();
  const isEn=currentLang==="en";
  if(btn){btn.disabled=false;btn.innerText=isEn?"Summarize local analysis":"Mahalliy tahlilni qisqacha ko‘rsatish";}
  if(!out)return;
  const records=Array.isArray(lastAnalysisData?.ml_records)?lastAnalysisData.ml_records:[];
  const seasons=Array.isArray(lastAnalysisData?.season_records)?lastAnalysisData.season_records:[];
  const esc=value=>String(value??"").replace(/[&<>"']/g,ch=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
  if(!records.length){
    out.innerHTML=isEn
      ? "<p><strong>LOCAL ANALYSIS:</strong> No model-output records are available.</p><p>Run site analysis first; if it is blocked, review the readiness panel.</p><p>No climate values are inferred or invented by this summary.</p>"
      : "<p><strong>MAHALLIY TAHLIL:</strong> Hozircha model chiqish yozuvlari mavjud emas.</p><p>Avval nuqta tahlilini ishga tushiring; bloklansa, tayyorlik panelidagi sabablarni ko‘ring.</p><p>Ushbu xulosa iqlim qiymatlarini taxmin qilmaydi yoki to‘qib chiqarmaydi.</p>";
    return;
  }
  const period=reportPeriodLabel(lastAnalysisData.start,lastAnalysisData.end);
  out.innerHTML=isEn
    ? "<p><strong>LOCAL ANALYSIS:</strong> "+esc(site)+" — "+esc(period)+".</p><p>Available output: "+records.length+" time-series records and "+seasons.length+" seasonal records.</p><p><strong>Scientific status:</strong> these records alone do not establish an independently validated paleoclimate reconstruction.</p>"
    : "<p><strong>MAHALLIY TAHLIL:</strong> "+esc(site)+" — "+esc(period)+".</p><p>Mavjud chiqish: "+records.length+" ta vaqt qatori yozuvi va "+seasons.length+" ta fasliy yozuv.</p><p><strong>Ilmiy maqom:</strong> ushbu yozuvlarning o‘zi mustaqil validatsiyadan o‘tgan paleoiqlim rekonstruksiyasini tasdiqlamaydi.</p>";
}

window.addEventListener("DOMContentLoaded", () => {
  setLang(currentLang);
  syncOasisPeriodFromMain();
  loadFeedback();
});


// === MULTI_SITE_ANOMALY_START ===
function translateBotOrAnomEn(text) {
  if (!text) return "";
  return String(text)
    .replace("Fasllik Natijalar Tahlili", "Seasonal Results Analysis")
    // fixed syntax error line
    .replace("Qish:", "Winter:")
    .replace("Bahor:", "Spring:")
    .replace("Yoz:", "Summer:")
    .replace("Kuz:", "Autumn:")
    .replace("o[‘’']rtacha", "mean")
    .replace("diapazon:", "range:")
    .replace("eng sovuq qish:", "coldest winter:")
    .replace("eng issiq yoz:", "hottest summer:")
    .replace("Yog[‘’']in va daryo oqimi:", "Precipitation & river discharge:")
    .replace("Tuproq, ekin va ML aniqligi:", "Soil, crop & ML accuracy:")
    .replace("Mavzuga oid manba qidiruvi:", "Topic literature search:");
}

function renderThreeStageAnomalies() {
  const box = document.getElementById("anomalyListBox");
  if (!box) return;
  const isEn = (typeof currentLang !== "undefined" && currentLang === "en");
  const items = (typeof lastCompareData !== "undefined" && lastCompareData && Array.isArray(lastCompareData.items))
    ? lastCompareData.items : [];
  const summary = (typeof lastCompareData !== "undefined" && lastCompareData && Array.isArray(lastCompareData.summary))
    ? lastCompareData.summary : [];

  if (items.length < 2) {
    if (typeof detectAndRenderAnomalies === "function") detectAndRenderAnomalies();
    return;
  }

  const s1 = items[0], s2 = items[1];
  const m1 = summary[0] || {}, m2 = summary[1] || {};
  const n1 = (typeof translateSiteName === "function") ? translateSiteName(s1.label || s1.name || m1.name || "Site 1") : (s1.label || s1.name || "Site 1");
  const n2 = (typeof translateSiteName === "function") ? translateSiteName(s2.label || s2.name || m2.name || "Site 2") : (s2.label || s2.name || "Site 2");

  const peakLine = (obj, sum) => {
    const recs = obj.ml_records || obj.records || [];
    if (!recs.length) return `T=${sum.avg_T_C ?? "-"}°C, P=${sum.avg_P_mm ?? "-"} mm, Q=${sum.avg_River_Q ?? "-"} m³/s`;
    let maxT = -Infinity, minT = Infinity, minP = Infinity, maxP = -Infinity;
    let yMaxT = "", yMinT = "", yMinP = "", yMaxP = "";
    for (let i = 0; i < recs.length; i++) {
      const r = recs[i];
      const t = Number(r.Ensemble_T_C ?? r.avg_T_C ?? 0);
      const p = Number(r.Ensemble_P_mm ?? r.avg_P_mm ?? 0);
      const y = r.year_CE ?? "";
      if (t > maxT) { maxT = t; yMaxT = y; }
      if (t < minT) { minT = t; yMinT = y; }
      if (p < minP) { minP = p; yMinP = y; }
      if (p > maxP) { maxP = p; yMaxP = y; }
    }
    return isEn
      ? `Warmest: ${yMaxT} (${maxT.toFixed(2)}°C) | Coldest: ${yMinT} (${minT.toFixed(2)}°C) | Dry: ${yMinP} (${minP.toFixed(1)} mm) | Wet: ${yMaxP} (${maxP.toFixed(1)} mm)`
      : `Eng issiq: ${yMaxT} (${maxT.toFixed(2)}°C) | Eng sovuq: ${yMinT} (${minT.toFixed(2)}°C) | Qurg‘oq: ${yMinP} (${minP.toFixed(1)} mm) | Nam: ${yMaxP} (${maxP.toFixed(1)} mm)`;
  };

  const t1 = Number(m1.avg_T_C ?? 0), t2 = Number(m2.avg_T_C ?? 0);
  const p1 = Number(m1.avg_P_mm ?? 0), p2 = Number(m2.avg_P_mm ?? 0);
  const q1 = Number(m1.avg_River_Q ?? 0), q2 = Number(m2.avg_River_Q ?? 0);

  box.innerHTML = `
    <div style="display:flex;flex-direction:column;gap:8px;">
      <div><b>${isEn ? "1. First Site:" : "1-bosqich:"} ${n1}</b><br>${peakLine(s1, m1)}</div>
      <div><b>${isEn ? "2. Second Site:" : "2-bosqich:"} ${n2}</b><br>${peakLine(s2, m2)}</div>
      <div><b>${isEn ? "3. Comparison:" : "3-bosqich (Solishtirish):"} ${n1} vs ${n2}</b><br>
        T: ${t1.toFixed(2)}°C vs ${t2.toFixed(2)}°C (Δ${Math.abs(t1 - t2).toFixed(2)}°C) |
        P: ${p1.toFixed(1)} vs ${p2.toFixed(1)} mm (Δ${Math.abs(p1 - p2).toFixed(1)} mm) |
        Q: ${q1.toFixed(1)} vs ${q2.toFixed(1)} m³/s (Δ${Math.abs(q1 - q2).toFixed(1)} m³/s)
      </div>
    </div>
  `;
}

document.addEventListener("click", (ev) => {
  const btn = ev.target && ev.target.closest ? ev.target.closest("button") : null;
  if (!btn) return;
  const txt = (btn.textContent || "").toLowerCase();
  if (txt.includes("compare") || txt.includes("solishtir")) {
    setTimeout(renderThreeStageAnomalies, 250);
  }
});
// === MULTI_SITE_ANOMALY_END ===

// === NATIVE_ANOMALY_HOOK_START ===
(function() {
  function tryApplyThreeStage() {
    if (typeof fillThreeStageAnomaliesFromDom === "function") {
      fillThreeStageAnomaliesFromDom();
    }
  }

  if (typeof window.detectAndRenderAnomalies === "function" && !window.detectAndRenderAnomalies._hooked3Stage) {
    const prevDetect = window.detectAndRenderAnomalies;
    const nextDetect = function() {
      const out = prevDetect.apply(this, arguments);
      setTimeout(tryApplyThreeStage, 80);
      return out;
    };
    nextDetect._hooked3Stage = true;
    window.detectAndRenderAnomalies = nextDetect;
  }

  setTimeout(tryApplyThreeStage, 300);
})();
// === NATIVE_ANOMALY_HOOK_END ===
 
// Explicitly expose inline-handler entry points on window.
window.openAnalysis = openAnalysis;
window.showWelcome = showWelcome;
window.applyPreset = function applyPreset() {
  const presetSelect = document.getElementById("preset");
  const k = presetSelect ? presetSelect.value : "";
  if (!PRESETS[k]) {
    document.getElementById("siteName").value = "";
    document.getElementById("lat").value = "";
    document.getElementById("lon").value = "";
    return;
  }
  const p = PRESETS[k];
  document.getElementById("siteName").value = p.name;
  document.getElementById("lat").value = p.lat;
  document.getElementById("lon").value = p.lon;
  const out = document.getElementById("outputArea");
  if (out) out.style.display = "none";
  const titleEl = document.getElementById("resTitle");
  if (titleEl) {
    const disp = typeof translateSiteName === "function" ? translateSiteName(p.name) : p.name;
    titleEl.innerText = `${disp} (${p.lat}°N, ${p.lon}°E)`;
  }
};
window.switchTab = switchTab;
window.runAll = runAll;
window.analyzeSpeleothemProxyEvidence = analyzeSpeleothemProxyEvidence;
window.downloadSpeleothemProxyEvidence = downloadSpeleothemProxyEvidence;
window.runExploratoryCalculation = runExploratoryCalculation;
window.runFreeAiBot = runFreeAiBot;
window.addSiteToCompare = addSiteToCompare;
window.runCompare = runCompare;
window.exportAllResultsPdf = exportAllResultsPdf;
window.downloadFullSessionJson = downloadFullSessionJson;
window.refreshExportPanel = refreshExportPanel;
window.submitFeedback = submitFeedback;
window.showSourceDetail = showSourceDetail;
window.removeCompareKey = removeCompareKey;

</script>


<style>
.uzp-ch{cursor:pointer;user-select:none}
.uzp-ch::after{content:" \25be";font-size:.8em;opacity:.6}
.uzp-closed .uzp-ch::after{content:" \25b8"}
.uzp-hide{display:none !important}
</style>
<script>
(function(){
var SEL = ".card";
function mark(){
  document.querySelectorAll(SEL).forEach(function(c){
    var h = c.querySelector("h2, h3");
    if (h) h.classList.add("uzp-ch");
  });
}
document.addEventListener("click", function(e){
  var h = e.target.closest(".uzp-ch");
  if (!h) return;
  var c = h.closest(SEL);
  if (!c) return;
  var r = h;
  while (r.parentElement && r.parentElement !== c) r = r.parentElement;
  var closed = c.classList.toggle("uzp-closed");
  Array.prototype.forEach.call(c.children, function(k){
    if (k !== r) k.classList.toggle("uzp-hide", closed);
  });
});
mark();
new MutationObserver(mark).observe(document.body, {childList:true, subtree:true});
})();
</script>
<script src="/uzp_sidebar.js?v=1797020347" defer></script>
<script src="/uzp_i18n.js?v=1.1.1" defer></script>
<script src="/uzpac_workspace.js?v=1.0.0" defer></script>
<script>
(function(){
  const reportTitles=new Set([
    "data analysis — scientific results report",
    "ma’lumotlar tahlili — ilmiy natijalar hisoboti",
    "7-day weather forecast",
    "7 kunlik ob-havo prognozi",
    "distinct climatic & hydrological anomalies",
    "alohida iqlimiy va gidrologik anomaliyalar"
  ]);
  let hiddenHeadings=[];
  window.addEventListener("beforeprint",function(){
    hiddenHeadings=[];
    const seen=new Set();
    document.querySelectorAll("h1,h2,h3,h4").forEach(function(heading){
      const key=(heading.textContent||"").replace(/\s+/g," ").trim().toLocaleLowerCase();
      if(!reportTitles.has(key)||!heading.getClientRects().length)return;
      if(seen.has(key)){
        hiddenHeadings.push([heading,heading.style.display]);
        heading.style.display="none";
      }else{
        seen.add(key);
      }
    });
  });
  window.addEventListener("afterprint",function(){
    hiddenHeadings.forEach(function(entry){entry[0].style.display=entry[1];});
    hiddenHeadings=[];
  });
})();
</script>
<script>
window.runAnomalyDetectionNow = function () {
  const box = document.getElementById("anomalyListBox");
  const status = document.getElementById("anomalyRunStatus");
  const en = typeof currentLang !== "undefined" && currentLang === "en";
  if (typeof lastAnalysisData === "undefined" || !lastAnalysisData || !Array.isArray(lastAnalysisData.ml_records) || !lastAnalysisData.ml_records.length) {
    if (box) box.textContent = en
      ? "No analysis series is available. First run Site Analysis and wait for its result. If it is blocked, open Technical Readiness to see the exact missing inputs."
      : "Tahlil qatori mavjud emas. Avval Nuqta tahlilini ishga tushirib, natija chiqishini kuting. Hisoblash bloklansa, yetishmayotgan dalillarni Technical Readiness bo‘limida ko‘ring.";
    if (status) status.textContent = en ? "Waiting for site-analysis data." : "Nuqta tahlili ma’lumoti kutilmoqda.";
    return;
  }
  if (typeof detectAndRenderAnomalies !== "function") {
    if (status) status.textContent = en ? "Anomaly routine is unavailable." : "Anomaliya funksiyasi yuklanmagan.";
    return;
  }
  detectAndRenderAnomalies(lastAnalysisData);
  if (status) status.textContent = en
    ? "Detection rerun on " + lastAnalysisData.ml_records.length + " analysis rows. Exploratory indicators, not independently validated climate events."
    : lastAnalysisData.ml_records.length + " ta tahlil qatori qayta tekshirildi. Bu exploratory indikatorlar, mustaqil tasdiqlangan iqlimiy hodisalar emas.";
};
</script>
</body>
</html>
"""


class UnifiedPaleoHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        LOGGER.info("%s - %s", self.address_string(), format % args)

    def _acquire_analysis_lock(self):
        if ANALYSIS_LOCK.acquire(blocking=False):
            return True
        self._send_api_error(
            APIError(
                "Another analysis is already running. Retry after it completes.",
                "analysis_busy",
                503,
            )
        )
        return False

    def _log_analysis_failure(self, endpoint, exc):
        LOGGER.exception(
            "Analysis endpoint %s failed (%s): %s",
            endpoint,
            type(exc).__name__,
            exc,
        )
        self._send_api_error(classify_analysis_exception(exc))

    def _send_api_error(self, error):
        status, payload = error_payload(error)
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    ANALYSIS_ROUTES = frozenset({
        "/api/data_analysis",
        "/api/oasis_comparison",
        "/api/regional_proxy_calculation",
        "/api/exploratory_calculate",
        "/api/speleothem_proxy_evidence.csv",
        "/api/speleothem_proxy_evidence.json",
        "/api/historical_climate_anomalies",
        "/api/historical_climate_anomalies.csv",
        "/api/scientific_status_audit",
        "/api/calibration_validation",
        "/api/ml_readiness",
        "/api/calculation_readiness",
    })
    def _send_registry_edit_error(self, error):
        body = json.dumps(
            {"error": error.code, "message": str(error)},
            ensure_ascii=False,
        ).encode("utf-8")
        self.send_response(error.status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path not in UnifiedPaleoHandler.ANALYSIS_ROUTES:
            return UnifiedPaleoHandler._do_GET_impl(self)
        if not self._acquire_analysis_lock():
            return
        try:
            return UnifiedPaleoHandler._do_GET_impl(self)
        finally:
            ANALYSIS_LOCK.release()

    def _do_GET_impl(self):
        # UZP_SIDEBAR_ROUTE_START
        _uzp_path = self.path.split("?", 1)[0]
        if _uzp_path == "/archaeomind":
            from uzpac.api.archaeomind_beta import serve_archaeomind_beta
            return serve_archaeomind_beta(self)
        if _uzp_path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        if _uzp_path.startswith("/api/workspace_reports/") and _uzp_path.endswith(".pdf"):
            report_id = _uzp_path.rsplit("/", 1)[-1][:-4]
            report_path = workspace_pdf_path(report_id)
            if report_path is None:
                self.send_error(404, "Generated workspace report not found or expired")
                return
            try:
                pdf_stream = report_path.open("rb")
            except OSError:
                self.send_error(404, "Generated workspace report not found or expired")
                return
            with pdf_stream:
                import shutil
                self.send_response(200)
                self.send_header("Content-Type", "application/pdf")
                self.send_header("Content-Disposition", f'attachment; filename="uzpac_report_{report_id[:8]}.pdf"')
                self.send_header("Cache-Control", "private, no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Length", str(os.fstat(pdf_stream.fileno()).st_size))
                self.end_headers()
                shutil.copyfileobj(pdf_stream, self.wfile, length=65536)
            return
        if _uzp_path.startswith("/api/drive-tables/"):
            from uzpac.api.drive_read import TABLES, verified_table
            import subprocess
            import shutil
            key = _uzp_path.rsplit("/", 1)[-1]
            if (_uzp_path != "/api/drive-tables/" + key or key not in TABLES
                    or not os.environ.get("UZPAC_DRIVE_READ_CONFIG")):
                self.send_error(404, "Table unavailable")
                return
            started = False
            try:
                with verified_table(key) as (table, checksum), table.open("rb") as stream:
                    started = True
                    self.send_response(200)
                    self.send_header("Content-Type", "text/csv; charset=utf-8")
                    self.send_header("Content-Length", str(os.fstat(stream.fileno()).st_size))
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.send_header("X-Source-SHA256", checksum)
                    self.send_header("Cache-Control", "public, max-age=3600")
                    self.end_headers()
                    shutil.copyfileobj(stream, self.wfile, length=65536)
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
                if not started:
                    self.send_error(503, "Verified Drive source unavailable")
                else:
                    self.close_connection = True
            return
        if _uzp_path == "/healthz":
            body = json.dumps({"status": "ok", "version": __version__}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if _uzp_path == "/data/master_220_sites.json":
            from pathlib import Path as _UzpPath
            _sites_path = _UzpPath(__file__).resolve().parent / "data" / "master_220_sites.json"
            if not _sites_path.is_file():
                self.send_error(404, "Site registry not found")
                return
            _sites_bytes = _sites_path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "public, max-age=300")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Length", str(len(_sites_bytes)))
            self.end_headers()
            self.wfile.write(_sites_bytes)
            return
        if _uzp_path == "/uzpac_workspace.css":
            from pathlib import Path as _UzpPath
            _asset = _UzpPath(__file__).resolve().parent / "frontend" / "uzpac_workspace.css"
            if _asset.is_file():
                _bytes = _asset.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/css; charset=utf-8")
                self.send_header("Cache-Control", "public, max-age=300")
                self.send_header("Content-Length", str(len(_bytes)))
                self.end_headers()
                self.wfile.write(_bytes)
            else:
                self.send_error(404, "Workspace stylesheet not found")
            return
        if _uzp_path == "/uzpac_workspace.js":
            from pathlib import Path as _UzpPath
            _asset = _UzpPath(__file__).resolve().parent / "frontend" / "uzpac_workspace.js"
            if _asset.is_file():
                _bytes = _asset.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "application/javascript; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Content-Length", str(len(_bytes)))
                self.end_headers()
                self.wfile.write(_bytes)
            else:
                self.send_error(404, "Workspace script not found")
            return
        if _uzp_path == "/uzp_sidebar.js":
            from pathlib import Path as _UzpPath
            _uzp_js = _UzpPath(__file__).resolve().parent / "frontend" / "uzp_sidebar.js"
            if _uzp_js.exists():
                _uzp_bytes = _uzp_js.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "application/javascript; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Content-Length", str(len(_uzp_bytes)))
                self.end_headers()
                self.wfile.write(_uzp_bytes)
                return
        # UZP_SIDEBAR_ROUTE_END
        if _uzp_path == "/uzp_i18n.js":
            from pathlib import Path as _UzpPath
            _uzp_i18n_js = _UzpPath(__file__).resolve().parent / "frontend" / "uzp_i18n.js"
            if _uzp_i18n_js.exists():
                _uzp_i18n_bytes = _uzp_i18n_js.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "application/javascript; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Content-Length", str(len(_uzp_i18n_bytes)))
                self.end_headers()
                self.wfile.write(_uzp_i18n_bytes)
            else:
                self.send_error(404, "Terminology loader not found")
            return
        if _uzp_path == "/i18n/terms.json":
            from pathlib import Path as _UzpPath
            _terms_path = _UzpPath(__file__).resolve().parent / "i18n" / "terms.json"
            if _terms_path.exists():
                _terms_bytes = _terms_path.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Content-Length", str(len(_terms_bytes)))
                self.end_headers()
                self.wfile.write(_terms_bytes)
            else:
                self.send_error(404, "Terminology catalog not found")
            return
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/methodology":
            method_path = Path(__file__).resolve().parent / "SCIENTIFIC_EVIDENCE_REGISTRY.md"
            try:
                body = method_path.read_text(encoding="utf-8").encode("utf-8")
            except OSError:
                self.send_error(404, "Methodology registry not found")
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/markdown; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if parsed.path == "/site-registry-editor":
            editor_path = Path(__file__).resolve().parent / "frontend" / "site_registry_editor.html"
            try:
                body = editor_path.read_bytes()
            except OSError:
                self.send_error(404, "Registry editor is not available")
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if parsed.path == "/api/admin/site-registry":
            try:
                authorize_admin(self.headers, self.headers.get("Host", ""))
                payload, revision = read_registry_for_editor()
                body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("ETag", f'"{revision}"')
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except RegistryEditError as exc:
                self._send_registry_edit_error(exc)
            except Exception:
                LOGGER.exception("Registry editor read failed")
                self._send_registry_edit_error(
                    RegistryEditError(
                        "The site registry could not be loaded for editing.",
                        "registry_unavailable",
                        503,
                    )
                )
            return
        elif parsed.path == "/":
            presets, options_html = load_presets_and_options()
            presets_json = json.dumps(presets, ensure_ascii=False).replace("<", "\\u003c")
            page = HTML_PAGE.replace("__PRESETS_JSON__", presets_json)
            page = page.replace("__OPTIONS_HTML__", options_html)
            regions_catalog = load_oasis_region_catalog()
            regions_json = json.dumps(regions_catalog, ensure_ascii=False).replace("<", "\\u003c")
            page = page.replace("__REGIONS_JSON__", regions_json)
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(page.encode("utf-8"))


        elif parsed.path == "/api/site_registry":
            try:
                sites, regions = load_site_registry()
                payload = json.dumps(
                    {"sites": sites, "regions": regions}, ensure_ascii=False
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except Exception as exc:
                self._log_analysis_failure("/api/site_registry", exc)
            return

        elif parsed.path == "/api/scientific_sources":
            try:
                registry = load_scientific_source_points()
                payload = json.dumps(registry, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except Exception as exc:
                self._log_analysis_failure("/api/scientific_sources", exc)
            return

        elif parsed.path == "/api/scientific_sources.csv":
            try:
                payload = scientific_sources_csv().encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Disposition", 'attachment; filename="uzpac_scientific_sources.csv"')
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except Exception as exc:
                self._log_analysis_failure("/api/scientific_sources.csv", exc)
            return

        elif parsed.path == "/api/scientific_sources.geojson":
            try:
                payload = json.dumps(scientific_sources_geojson(), ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/geo+json; charset=utf-8")
                self.send_header("Content-Disposition", 'attachment; filename="uzpac_scientific_sources.geojson"')
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except Exception as exc:
                self._log_analysis_failure("/api/scientific_sources.geojson", exc)
            return

        elif parsed.path == "/api/scientific_sources.lipd.json":
            try:
                payload = json.dumps(scientific_sources_lipd(), ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Disposition", 'attachment; filename="uzpac_scientific_sources.lipd.json"')
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except Exception as exc:
                self._log_analysis_failure("/api/scientific_sources.lipd.json", exc)
            return

        elif parsed.path == "/api/scientific_sources.netcdf":
            try:
                payload = scientific_sources_netcdf()
                self.send_response(200)
                self.send_header("Content-Type", "application/x-netcdf")
                self.send_header("Content-Disposition", 'attachment; filename="uzpac_scientific_sources.nc"')
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except RuntimeError as exc:
                payload = json.dumps({"error": "netcdf_unavailable", "message": str(exc)}, ensure_ascii=False).encode("utf-8")
                self.send_response(503)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except Exception as exc:
                self._log_analysis_failure("/api/scientific_sources.netcdf", exc)
            return

        elif parsed.path == "/api/scientific_calculation/fazilman":
            qs = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
            try:
                start = int(qs.get("start_cal_yr_bp", [""])[0])
                end = int(qs.get("end_cal_yr_bp", [""])[0])
                payload = json.dumps(
                    calculate_fazilman_period(start, end),
                    ensure_ascii=False,
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except (ValueError, FileNotFoundError) as exc:
                payload = json.dumps(
                    {
                        "error": "scientific_calculation_unavailable",
                        "message": str(exc),
                    },
                    ensure_ascii=False,
                ).encode("utf-8")
                self.send_response(422)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except Exception as exc:
                self._log_analysis_failure("/api/scientific_calculation/fazilman", exc)
            return

        elif parsed.path in {"/api/historical_climate_anomalies", "/api/historical_climate_anomalies.csv"}:
            qs = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
            try:
                required = ("latitude", "longitude", "start_year", "end_year")
                if any(not qs.get(key, [""])[0].strip() for key in required):
                    raise ValueError("Latitude, longitude, start year and end year are required.")
                result = build_historical_climate_anomalies(
                    qs["latitude"][0], qs["longitude"][0],
                    qs["start_year"][0], qs["end_year"][0],
                    qs.get("baseline_start", ["1991"])[0],
                    qs.get("baseline_end", ["2020"])[0],
                    qs.get("location_name", [""])[0],
                )
                # Match only exact registry coordinates and, where possible, the selected
                # site name. Never infer a site's identity from a nearby coordinate.
                requested_lat = result["location"]["requested_latitude"]
                requested_lon = result["location"]["requested_longitude"]
                requested_name = str(qs.get("location_name", [""])[0]).strip().casefold()
                matching_sites = []
                try:
                    registry_sites, _ = load_site_registry()
                    matching_sites = [
                        site for site in registry_sites
                        if round(float(site["lat"]), 6) == round(requested_lat, 6)
                        and round(float(site["lon"]), 6) == round(requested_lon, 6)
                    ]
                except Exception:
                    LOGGER.warning("Site registry unavailable while adding CSV coordinate provenance")
                named_matches = [
                    site for site in matching_sites
                    if str(site.get("name", "")).strip().casefold() == requested_name
                ]
                matched_site = (
                    named_matches[0] if len(named_matches) == 1
                    else matching_sites[0] if len(matching_sites) == 1
                    else None
                )
                if matched_site:
                    coordinate_source = str(matched_site.get("source") or "canonical_site_registry")
                    coordinate_status = "registry_recorded_source_not_independently_verified"
                    site_id = matched_site.get("site_id", "")
                    site_name = matched_site.get("name", "")
                    site_latitude = matched_site.get("lat")
                    site_longitude = matched_site.get("lon")
                else:
                    coordinate_source = "user_supplied"
                    coordinate_status = "custom_coordinate_not_registry_verified"
                    site_id = ""
                    site_name = result["location"]["name"]
                    site_latitude = requested_lat
                    site_longitude = requested_lon
                source = result.get("source") or {}
                period = result.get("requested_period") or {}
                baseline = result.get("baseline_period") or {}
                csv_provenance = {
                    "site_id": site_id,
                    "site_name": site_name,
                    "latitude": site_latitude,
                    "longitude": site_longitude,
                    "coordinate_crs": "EPSG:4326",
                    "coordinate_units": "decimal_degrees",
                    "coordinate_source": coordinate_source,
                    "coordinate_status": coordinate_status,
                    "coordinate_precision_m": None,
                    "requested_latitude": requested_lat,
                    "requested_longitude": requested_lon,
                    "era5_grid_latitude": (result.get("grid_cell") or {}).get("latitude"),
                    "era5_grid_longitude": (result.get("grid_cell") or {}).get("longitude"),
                    "grid_selection": (result.get("grid_cell") or {}).get("selection"),
                    "climate_source": source.get("name"),
                    "climate_model": source.get("model"),
                    "source_url": source.get("url"),
                    "source_doi": source.get("doi"),
                    "requested_start_year": period.get("start_year"),
                    "requested_end_year": period.get("end_year"),
                    "baseline_start_year": baseline.get("start_year"),
                    "baseline_end_year": baseline.get("end_year"),
                    "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                    "software_version": __version__,
                }
                result["coordinate_provenance"] = csv_provenance
                result["csv_provenance"] = csv_provenance
                if parsed.path.endswith(".csv"):
                    payload = historical_anomalies_csv(result).encode("utf-8-sig")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/csv; charset=utf-8")
                    self.send_header("Content-Disposition", 'attachment; filename="uzpac_historical_climate_anomalies.csv"')
                else:
                    payload = json.dumps(result, ensure_ascii=False).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except ValueError as exc:
                self._send_api_error(RequestValidationError(str(exc)))
            except HistoricalClimateUnavailable as exc:
                self._send_api_error(UpstreamDataUnavailable(str(exc)))
            except Exception as exc:
                self._log_analysis_failure("/api/historical_climate_anomalies", exc)
            return

        elif parsed.path == "/api/weather_forecast":
            qs = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
            try:
                latitude = qs.get("latitude", [""])[0].strip()
                longitude = qs.get("longitude", [""])[0].strip()
                location_name = qs.get("location_name", [""])[0].strip()
                if not latitude or not longitude:
                    raise WeatherForecastValidationError(
                        "Latitude and longitude are required; select a site or enter coordinates."
                    )
                result = build_weather_forecast(latitude, longitude, location_name)
                payload = json.dumps(result, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except WeatherForecastValidationError as exc:
                self._send_api_error(RequestValidationError(str(exc)))
            except WeatherForecastUnavailable as exc:
                self._send_api_error(UpstreamDataUnavailable(str(exc)))
            except Exception as exc:
                self._log_analysis_failure("/api/weather_forecast", exc)
            return

        elif parsed.path == "/api/sites_map":


            sites_out, anom_map = [], {}

            anom_csv = "results/all_sites_3stage_anomalies.csv"

            if os.path.exists(anom_csv):

                with open(anom_csv, "r", encoding="utf-8-sig") as af:

                    for r in csv.DictReader(af):

                        anom_map[r.get("Site_Name", "")] = r

            coord_csv = "results/sites_coordinates_only.csv"

            if os.path.exists(coord_csv):

                with open(coord_csv, "r", encoding="utf-8-sig") as cf:

                    for r in csv.DictReader(cf):

                        nm = r.get("Site_Name", "")

                        try:

                            lat_v, lon_v = float(r["Lat"]), float(r["Lon"])

                            if lat_v > 50.0 and lon_v < 50.0:

                                lat_v, lon_v = lon_v, lat_v

                            sites_out.append({
                                "name": nm, "lat": lat_v, "lon": lon_v,
                                "legacy_anomaly_status": "DISABLED_UNVERIFIED_S1_S2_S3",
                            })

                        except Exception:

                            pass

            self.send_response(200)

            self.send_header("Content-Type", "application/json; charset=utf-8")

            self.end_headers()

            self.wfile.write(json.dumps({"sites": sites_out}, ensure_ascii=False).encode("utf-8"))

            return

        elif parsed.path in {"/api/speleothem_proxy_evidence.csv", "/api/speleothem_proxy_evidence.json"}:
            qs = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
            try:
                start_raw = qs.get("start", [""])[0].strip()
                end_raw = qs.get("end", [""])[0].strip()
                if bool(start_raw) != bool(end_raw):
                    raise ValueError("Provide both calendar-year bounds, or leave both empty for the full archive.")
                start_ce = int(start_raw) if start_raw else None
                end_ce = int(end_raw) if end_raw else None
                evidence = build_speleothem_proxy_evidence(start_ce, end_ce)
                if parsed.path.endswith(".json"):
                    summary = {
                        key: value for key, value in evidence.items()
                        if key not in {"records", "manifest"}
                    }
                    payload = json.dumps(summary, ensure_ascii=False).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
                else:
                    fields = [
                        "site_id", "site_name", "core_id", "proxy_id", "age_calBP", "year_astronomical", "calendar_year", "calendar_era", "calendar_year_label",
                        "age_reference", "depth_mm", "measurement_value", "measurement_unit",
                        "within_core_z", "standardization", "age_uncertainty_status", "source_file",
                        "source_doi", "interpretation", "not_a_direct_measure",
                        "climate_variable_conversion", "interpolation", "cross_core_averaging",
                    ]
                    buffer = io.StringIO()
                    writer = csv.DictWriter(buffer, fieldnames=fields, extrasaction="ignore")
                    writer.writeheader()
                    writer.writerows(evidence["records"])
                    payload = buffer.getvalue().encode("utf-8-sig")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/csv; charset=utf-8")
                    self.send_header("Content-Disposition", "attachment; filename=speleothem_proxy_evidence.csv")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.send_header("Content-Length", str(len(payload)))
                    self.end_headers()
                    self.wfile.write(payload)
            except (ValueError, TypeError) as exc:
                self._send_api_error(RequestValidationError(str(exc)))
            except Exception as exc:
                self._log_analysis_failure(parsed.path, exc)

        elif parsed.path == "/api/regional_proxy_calculation":
            qs = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
            try:
                region_id = qs.get("region_id", [""])[0].strip()
                start_raw = qs.get("start", [""])[0].strip()
                end_raw = qs.get("end", [""])[0].strip()
                if not region_id:
                    raise ValueError("A region_id is required; no default region is assumed.")
                if not start_raw or not end_raw:
                    raise ValueError("Both start and end calendar years are required (signed astronomical-year values); no default period is assumed.")
                result = build_regional_proxy_analysis(region_id, int(start_raw), int(end_raw))
                payload = json.dumps(result, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except (ValueError, TypeError) as exc:
                self._send_api_error(RequestValidationError(str(exc)))
            except Exception as exc:
                self._log_analysis_failure("/api/regional_proxy_calculation", exc)

        elif parsed.path == "/api/scientific_status_audit":
            try:
                result = build_scientific_status_report()
                payload = json.dumps(result, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except (ValueError, TypeError) as exc:
                self._send_api_error(RequestValidationError(str(exc)))
            except Exception as exc:
                self._log_analysis_failure("/api/scientific_status_audit", exc)

        elif parsed.path == "/api/data_analysis":
            qs = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
            try:
                start_raw = qs.get("start", [""])[0].strip()
                end_raw = qs.get("end", [""])[0].strip()
                if not start_raw or not end_raw:
                    raise ValueError("Both start and end calendar years are required (signed astronomical-year values); no default period is assumed.")
                start_ce = int(start_raw)
                end_ce = int(end_raw)
                payload = json.dumps(build_data_analysis(start_ce, end_ce), ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except (ValueError, TypeError) as exc:
                self._send_api_error(RequestValidationError(str(exc)))
            except Exception as exc:
                self._log_analysis_failure("/api/data_analysis", exc)

        elif parsed.path == "/api/oasis_comparison":
            qs = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
            try:
                start_raw = qs.get("start", [""])[0].strip()
                end_raw = qs.get("end", [""])[0].strip()
                if not start_raw or not end_raw:
                    raise ValueError("Both start and end calendar years are required (signed astronomical-year values); no default period is assumed.")
                start_ce = int(start_raw)
                end_ce = int(end_raw)
                payload = json.dumps(build_oasis_comparison(start_ce, end_ce), ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except (ValueError, TypeError) as exc:
                self._send_api_error(RequestValidationError(str(exc)))
            except Exception as exc:
                self._log_analysis_failure("/api/oasis_comparison", exc)

        elif parsed.path == "/api/calibration_validation":
            try:
                payload = json.dumps(build_calibration_validation_report(), ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except Exception as exc:
                self._log_analysis_failure("/api/calibration_validation", exc)

        elif parsed.path == "/api/ml_readiness":
            try:
                payload = json.dumps(build_ml_readiness(), ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except Exception as exc:
                self._log_analysis_failure("/api/ml_readiness", exc)

        elif parsed.path == "/api/calculation_readiness":
            qs = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
            try:
                readiness = assess_calculation_readiness(qs)
                payload = json.dumps(readiness, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except ValueError as exc:
                self._send_api_error(RequestValidationError(str(exc)))
            except Exception as exc:
                self._log_analysis_failure("/api/calculation_readiness", exc)

        elif parsed.path == "/api/run_all":
            self._send_api_error(ScientificInputUnavailable(
                "Legacy all-in-one reconstruction is disabled. Use /api/data_analysis for "
                "descriptive real-data inventory and /api/exploratory_calculate for explicitly "
                "allowlisted, labelled exploratory calculations."
            ))
            return
        elif parsed.path == "/api/feedback":
            os.makedirs("data", exist_ok=True)
            fb_path = "data/suggestions.json"
            items = []
            if os.path.exists(fb_path):
                with open(fb_path, "r", encoding="utf-8") as f:
                    items = json.load(f)
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps(items, ensure_ascii=False).encode("utf-8"))
        elif parsed.path == "/download":
            qs = urllib.parse.parse_qs(parsed.query)
            requested = qs.get("file", [""])[0]
            try:
                candidate = resolve_result_download(requested, "results")
            except (FileNotFoundError, OSError):
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            ctype = "text/csv; charset=utf-8" if candidate.suffix.lower() == ".csv" else "text/html; charset=utf-8"
            self.send_header("Content-Type", ctype)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            send_result_file(candidate, self.wfile)
        else:
            self.send_error(404, "Route not found")

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/workspace_reports":
            try:
                content_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip()
                if content_type != "application/json":
                    raise WorkspaceReportError("Workspace PDF export requires application/json.")
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > MAX_REPORT_BYTES:
                    raise WorkspaceReportError("Workspace PDF request size is invalid.")
                try:
                    request = json.loads(self.rfile.read(length).decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    raise WorkspaceReportError("Workspace PDF request must be valid UTF-8 JSON.") from exc
                report_id, _, module = create_workspace_pdf(request)
                response = {
                    "ok": True,
                    "module": module,
                    "report_id": report_id,
                    "download_url": f"/api/workspace_reports/{report_id}.pdf",
                    "expires_after_seconds": 86400,
                }
                body = json.dumps(response, ensure_ascii=False).encode("utf-8")
                self.send_response(201)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except (WorkspaceReportError, ValueError, TypeError) as exc:
                body = json.dumps({"ok": False, "error": "invalid_workspace_report", "message": str(exc)}, ensure_ascii=False).encode("utf-8")
                self.send_response(422)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except Exception:
                LOGGER.exception("Workspace PDF generation failed")
                body = json.dumps({"ok": False, "error": "workspace_report_generation_failed", "message": "The PDF report could not be generated."}).encode("utf-8")
                self.send_response(500)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            return
        if parsed.path == "/api/exploratory_calculate":
            try:
                length = int(self.headers.get("Content-Length", 0))
                if length <= 0 or length > 1_048_576:
                    raise ExploratoryCalculationBlocked("Exploratory request size is invalid.")
                request = json.loads(self.rfile.read(length).decode("utf-8"))
                result = run_exploratory_calculation(request)
                payload = json.dumps(result, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except ExploratoryCalculationBlocked as exc:
                payload = json.dumps({"ok": False, "error": "exploratory_calculation_blocked", "message": str(exc)}, ensure_ascii=False).encode("utf-8")
                self.send_response(422)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except (ValueError, TypeError, UnicodeDecodeError, json.JSONDecodeError) as exc:
                payload = json.dumps({"ok": False, "error": "invalid_exploratory_request", "message": str(exc)}, ensure_ascii=False).encode("utf-8")
                self.send_response(400)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            return
        if parsed.path == "/api/admin/site-registry":
            try:
                authorize_admin(
                    self.headers,
                    self.headers.get("Host", ""),
                    require_same_origin=True,
                )
                content_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip()
                if content_type != "application/json":
                    raise RegistryEditError(
                        "Registry edits require an application/json body.",
                        "unsupported_media_type",
                        415,
                    )
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                except ValueError as exc:
                    raise RegistryEditError("Content-Length is invalid.", "invalid_payload", 400) from exc
                if length <= 0 or length > MAX_EDITOR_BODY_BYTES:
                    raise RegistryEditError(
                        "Registry edit payload size is invalid.",
                        "invalid_payload",
                        413,
                    )
                try:
                    payload = json.loads(self.rfile.read(length).decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    raise RegistryEditError("Registry edit payload is not valid JSON.", "invalid_payload") from exc
                updated, revision = save_site_update(payload, self.headers.get("If-Match"))
                body = json.dumps(updated, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("ETag", f'"{revision}"')
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except RegistryEditError as exc:
                self._send_registry_edit_error(exc)
            except Exception:
                LOGGER.exception("Registry editor write failed")
                self._send_registry_edit_error(
                    RegistryEditError(
                        "The site registry edit could not be saved.",
                        "registry_write_failed",
                        500,
                    )
                )
            return
        if parsed.path == "/api/feedback":
            try:
                length = int(self.headers.get("Content-Length", 0))
                if length <= 0 or length > 16_384:
                    raise ValueError("feedback request size is invalid")
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                if not isinstance(body, dict):
                    raise ValueError("feedback payload must be a JSON object")
                text_value = str(body.get("text", "")).strip()
                if not text_value:
                    raise ValueError("feedback text is required")
            except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
                self.send_response(400)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(json.dumps({"ok": False, "error": "invalid_feedback"}).encode("utf-8"))
                return
            os.makedirs("data", exist_ok=True)
            fb_path = Path("data/suggestions.json")
            items = []
            if fb_path.exists():
                try:
                    loaded = json.loads(fb_path.read_text(encoding="utf-8"))
                    if isinstance(loaded, list):
                        items = loaded
                except (OSError, json.JSONDecodeError):
                    self.send_response(503)
                    self.end_headers()
                    return
            entry = {
                "author": str(body.get("author", "Anonim"))[:80],
                "category": str(body.get("category", "Umumiy"))[:80],
                "text": text_value[:1500],
                "created_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
            }
            items.insert(0, entry)
            temp_path = fb_path.with_suffix(".json.tmp")
            temp_path.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(temp_path, fb_path)
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps({"ok": True}, ensure_ascii=False).encode("utf-8"))


if __name__ == "__main__":
    port = int(os.environ.get('PORT', '8080'))
    server = ThreadingHTTPServer(("0.0.0.0", port), UnifiedPaleoHandler)
    server.daemon_threads = True
    print(f"UzPaC web server listening on 0.0.0.0:{port} (version {__version__})")
    server.serve_forever()

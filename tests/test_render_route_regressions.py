import io
import json
import os
import urllib.error
import unittest
from http.server import HTTPServer
from unittest.mock import patch

import app_web
from app_web import (
    ANALYSIS_LOCK,
    UnifiedPaleoHandler,
    classify_analysis_exception,
)
from uzpac.api.errors import APIError


class FakeHandler:
    def __init__(self, path):
        self.path = path
        self.status = None
        self.headers = {}
        self.request_headers = {}
        self.body = io.BytesIO()
        self.wfile = self.body
        self.errors = []

    def get_request_header(self, name, default=""):
        return self.request_headers.get(name, default)

    def send_response(self, status):
        self.status = status

    def send_header(self, name, value):
        self.headers[name] = value

    def end_headers(self):
        pass

    def send_error(self, status, message=None):
        self.status = status
        self.errors.append(message or "")

    def _send_api_error(self, error):
        status, payload = app_web.error_payload(error)
        self.send_response(status)
        body = json.dumps(payload).encode("utf-8")
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.wfile.write(body)

    def _send_registry_edit_error(self, error):
        UnifiedPaleoHandler._send_registry_edit_error(self, error)

    def _acquire_analysis_lock(self):
        return UnifiedPaleoHandler._acquire_analysis_lock(self)


class RenderRouteRegressionTests(unittest.TestCase):
    def test_sidebar_script_route_ignores_cache_query(self):
        handler = FakeHandler("/uzp_sidebar.js?v=1797020347")
        UnifiedPaleoHandler.do_GET(handler)
        self.assertEqual(handler.status, 200)
        self.assertIn("javascript", handler.headers["Content-Type"])
        self.assertGreater(len(handler.body.getvalue()), 1000)

    def test_site_registry_json_has_an_explicit_get_route(self):
        handler = FakeHandler("/data/master_220_sites.json?v=1797071456115")
        UnifiedPaleoHandler.do_GET(handler)
        self.assertEqual(handler.status, 200)
        self.assertIn("application/json", handler.headers["Content-Type"])
        payload = json.loads(handler.body.getvalue().decode("utf-8"))
        self.assertEqual(len(payload["sites"]), 220)
        self.assertIn("has_ml_csv", payload["sites"][0])
        self.assertIn("ml_file", payload["sites"][0])

    def test_compare_presets_expose_only_canonical_ids_and_review_data(self):
        presets, options = app_web.load_presets_and_options()
        self.assertEqual(len(presets), 220)
        self.assertIn("uzpac_site_001", presets)
        self.assertNotIn("site_0", presets)
        self.assertIn("uzpac_site_001", options)
        self.assertEqual(presets["uzpac_site_001"]["geography"]["status"], "confirmed")
        self.assertEqual(
            presets["uzpac_site_001"]["occupation_chronology"]["status"],
            "needs_review",
        )

    def test_canonical_site_registry_api_serves_ids_and_review_metadata(self):
        handler = FakeHandler("/api/site_registry")
        UnifiedPaleoHandler.do_GET(handler)
        self.assertEqual(handler.status, 200)
        payload = json.loads(handler.body.getvalue().decode("utf-8"))
        self.assertEqual(len(payload["sites"]), 220)
        self.assertEqual(payload["sites"][0]["site_id"], "uzpac_site_001")
        self.assertEqual(payload["sites"][0]["legacy_master_site_id"], 1)
        self.assertEqual(payload["sites"][0]["geography"]["status"], "confirmed")
        self.assertEqual(
            payload["sites"][0]["occupation_chronology"]["status"],
            "needs_review",
        )
        self.assertTrue(payload["regions"]["regions"])

    def test_full_report_includes_source_linked_afrosiyob_archaeological_passport(self):
        self.assertIn("Afrosiyob arxeologik pasporti", app_web.HTML_PAGE)
        self.assertIn("Samarkand Oasis — Middle Zarafshan Valley", app_web.HTML_PAGE)
        self.assertIn("Afrasiab I–IV ceramic periodization is pre-Common Era", app_web.HTML_PAGE)
        self.assertIn("Kidarites are dated after 437 CE", app_web.HTML_PAGE)
        self.assertIn("does not currently document a bounded 300–400 CE occupation phase", app_web.HTML_PAGE)
        self.assertIn("afrasiab-the-ruined-site", app_web.HTML_PAGE)
        self.assertIn("sogdiana-iii-history-and-archaeology", app_web.HTML_PAGE)

    def test_root_page_uses_canonical_registry_and_separate_occupation_filter(self):
        self.assertIn('fetch("/api/site_registry")', app_web.HTML_PAGE)
        self.assertIn('id="cmpOccupationConvention"', app_web.HTML_PAGE)
        self.assertIn('id="cmpOccupationStart"', app_web.HTML_PAGE)
        self.assertIn('id="cmpOccupationEnd"', app_web.HTML_PAGE)

    def test_site_registry_editor_route_serves_the_editing_interface(self):
        handler = FakeHandler("/site-registry-editor")
        UnifiedPaleoHandler.do_GET(handler)
        self.assertEqual(handler.status, 200)
        self.assertIn("text/html", handler.headers["Content-Type"])
        self.assertIn("Add occupation phase", handler.body.getvalue().decode("utf-8"))

    def test_site_registry_editor_api_requires_authorization(self):
        handler = FakeHandler("/api/admin/site-registry")
        handler.headers = handler.request_headers
        handler.request_headers = {}
        with patch.dict(os.environ, {"UZPAC_REGISTRY_ADMIN_TOKEN": "short"}):
            UnifiedPaleoHandler.do_GET(handler)
        self.assertEqual(handler.status, 503)
        payload = json.loads(handler.body.getvalue().decode("utf-8"))
        self.assertEqual(payload["error"], "registry_editor_disabled")

    def test_legacy_compare_endpoint_is_removed(self):
        handler = FakeHandler("/api/compare?sites=uzpac_site_001,uzpac_site_002")
        UnifiedPaleoHandler.do_GET(handler)
        self.assertEqual(handler.status, 404)

    def test_data_analysis_api_returns_descriptive_inventory_only(self):
        handler = FakeHandler("/api/data_analysis?start=650&end=700")
        UnifiedPaleoHandler.do_GET(handler)
        payload = json.loads(handler.body.getvalue().decode("utf-8"))
        self.assertEqual(handler.status, 200)
        self.assertEqual(payload["mode"], "data_analysis")
        self.assertEqual(payload["analysis_kind"], "DESCRIPTIVE_DATA_INVENTORY")
        self.assertFalse(payload["calculation_executed"])
        self.assertFalse(payload["scientific_reconstruction"])
        self.assertEqual(payload["data_analysis"]["formula_registry"]["formula_count"], 48)
        self.assertEqual(
            payload["speleothem_proxy_evidence"]["requested_period_ce"],
            {"start": 650, "end": 700},
        )
        self.assertEqual(
            payload["speleothem_proxy_evidence"]["total_source_observations"], 18964
        )

    def test_analysis_apis_reject_missing_period_instead_of_using_a_default(self):
        for path in ("/api/data_analysis", "/api/oasis_comparison"):
            handler = FakeHandler(path)
            UnifiedPaleoHandler.do_GET(handler)
            self.assertNotEqual(handler.status, 200, path)
            payload = json.loads(handler.body.getvalue().decode("utf-8"))
            self.assertIn("start and end", str(payload).lower())

    def test_main_analysis_form_has_no_default_site_or_fixed_period(self):
        self.assertNotIn('id="siteName" value="Axsikent', app_web.HTML_PAGE)
        self.assertNotIn('id="start" type="number" value="300"', app_web.HTML_PAGE)
        self.assertNotIn('id="end" type="number" value="400"', app_web.HTML_PAGE)
        self.assertIn('value="" selected disabled', app_web.load_presets_and_options()[1])

    def test_speleothem_panel_uses_the_shared_main_analysis_period(self):
        self.assertNotIn('id="speleothemStart"', app_web.HTML_PAGE)
        self.assertNotIn('id="speleothemEnd"', app_web.HTML_PAGE)
        self.assertIn('id="startEra"', app_web.HTML_PAGE)
        self.assertIn('id="endEra"', app_web.HTML_PAGE)
        self.assertIn("function selectedCalendarPeriod()", app_web.HTML_PAGE)
        self.assertIn('parseYear("start", "startEra")', app_web.HTML_PAGE)
        self.assertIn('parseYear("end", "endEra")', app_web.HTML_PAGE)
        self.assertIn("const period = selectedCalendarPeriod();", app_web.HTML_PAGE)
        self.assertIn("return new URLSearchParams({start: String(period.start), end: String(period.end)});", app_web.HTML_PAGE)
        self.assertIn("renderSpeleothemProxySummary(data);", app_web.HTML_PAGE)
        self.assertNotIn("await analyzeSpeleothemProxyEvidence();", app_web.HTML_PAGE)

    def test_regional_evidence_is_separated_by_requested_period(self):
        handler = FakeHandler("/api/oasis_comparison?start=1998&end=2014")
        UnifiedPaleoHandler.do_GET(handler)
        payload = json.loads(handler.body.getvalue().decode("utf-8"))
        self.assertEqual(handler.status, 200)
        self.assertEqual(payload["requested_period_ce"], {"start": 1998, "end": 2014})
        for record in payload["regional_evidence_records"]:
            self.assertIn(
                record["selected_period_status"],
                {
                    "OVERLAPS_REQUESTED_CE_PERIOD",
                    "REPORTED_YEAR_WITHIN_REQUESTED_CE_PERIOD",
                },
            )
            for value in record.get("reported_values", []):
                self.assertTrue(1998 <= value["year"] <= 2014)
        self.assertGreater(
            payload["regional_evidence_period_counts"]["period_unresolved"], 0
        )

    def test_proxy_records_are_filtered_and_sorted_for_requested_period(self):
        from uzpac.api.evidence_analysis import build_speleothem_proxy_evidence

        evidence = build_speleothem_proxy_evidence(632, 1098)
        records = evidence["records"]
        self.assertTrue(records)
        self.assertTrue(all(632 <= row["year_CE"] <= 1098 for row in records))
        keys = [
            (row["year_CE"], row["site_id"], row["core_id"], row["proxy_id"],
             str(row.get("sample_id", "")))
            for row in records
        ]
        self.assertEqual(keys, sorted(keys))
        series_keys = [
            (row["site_id"], row["core_id"], row["proxy_id"])
            for row in evidence["series"]
        ]
        self.assertEqual(series_keys, sorted(series_keys))

    def test_ui_region_catalog_uses_all_oasis_geography_registry_units(self):
        catalog = app_web.load_oasis_region_catalog()
        region_ids = {item["id"] for item in catalog["regions"]}
        self.assertEqual(len(region_ids), 13)
        self.assertTrue({
            "fergana_valley",
            "tashkent_oasis",
            "qashqadaryo_kesh_nakhshab",
            "aral_amudarya_delta_uz",
            "sherabad_oasis",
        }.issubset(region_ids))
        qashqadaryo = next(
            item for item in catalog["regions"]
            if item["id"] == "qashqadaryo_kesh_nakhshab"
        )
        self.assertEqual(qashqadaryo["site_registry_legacy_ids"], ["qashqadaryo"])

    def test_root_page_uses_no_store_and_registry_driven_region_catalog(self):
        handler = FakeHandler("/")
        UnifiedPaleoHandler.do_GET(handler)
        page = handler.body.getvalue().decode("utf-8")
        self.assertEqual(handler.status, 200)
        self.assertEqual(handler.headers["Cache-Control"], "no-store")
        self.assertIn('"id": "sherabad_oasis"', page)
        self.assertIn("Hududiy dalillarni ko‘rish", page)

    def test_oasis_comparison_api_returns_evidence_matrix_not_numeric_ranking(self):
        handler = FakeHandler("/api/oasis_comparison?start=300&end=400")
        UnifiedPaleoHandler.do_GET(handler)
        payload = json.loads(handler.body.getvalue().decode("utf-8"))
        self.assertEqual(handler.status, 200)
        self.assertEqual(payload["status"], "EVIDENCE_INVENTORY_ONLY")
        self.assertFalse(payload["comparison_allowed"])
        self.assertEqual(len(payload["comparison_units"]), 13)
        comparison_ids = {item["id"] for item in payload["comparison_units"]}
        self.assertTrue({
            "fergana_valley",
            "tashkent_oasis",
            "qashqadaryo_kesh_nakhshab",
            "aral_amudarya_delta_uz",
            "sherabad_oasis",
        }.issubset(comparison_ids))

    def test_calibration_validation_api_exposes_phase3_phase4_gates(self):
        handler = FakeHandler("/api/calibration_validation")
        UnifiedPaleoHandler.do_GET(handler)
        payload = json.loads(handler.body.getvalue().decode("utf-8"))
        self.assertEqual(handler.status, 200)
        self.assertEqual(payload["scientifically_calibrated_models"], 0)
        self.assertFalse(payload["release_gate"]["scientific_approval"])
        self.assertEqual(
            payload["archive_specific_calibration"]["speleothem_delta18o_delta13c"]["status"],
            "PROXY_USE_ALLOWED_TRANSFER_CALIBRATION_PENDING",
        )
        self.assertTrue(
            payload["archive_specific_calibration"]["speleothem_delta18o_delta13c"]["proxy_based_paleo_interpretation_allowed"]
        )
        self.assertTrue(payload["release_gate"]["proxy_evidence_use_allowed"])

    def test_ml_readiness_api_does_not_use_unverified_training_caches(self):
        handler = FakeHandler("/api/ml_readiness")
        UnifiedPaleoHandler.do_GET(handler)
        payload = json.loads(handler.body.getvalue().decode("utf-8"))
        self.assertEqual(handler.status, 200)
        self.assertEqual(payload["status"], "BLOCKED_NO_VERIFIED_TRAINING_MATRIX")
        self.assertFalse(payload["training_matrix_available"])

    def test_weather_forecast_route_returns_provider_data_for_selected_uzbekistan_site(self):
        forecast = {
            "status": "OPERATIONAL_WEATHER_FORECAST_NOT_PALEOCLIMATE_RECONSTRUCTION",
            "location": {"name": "Axsikent", "latitude": 40.88, "longitude": 71.45},
            "provider": "Open-Meteo",
            "forecast_days": 7,
            "current": {"temperature_c": 8.2},
            "daily": [{"date": "2026-12-14"}],
        }
        handler = FakeHandler(
            "/api/weather_forecast?latitude=40.88&longitude=71.45&location_name=Axsikent"
        )
        with patch.object(app_web, "build_weather_forecast", return_value=forecast) as build:
            UnifiedPaleoHandler.do_GET(handler)
        self.assertEqual(handler.status, 200)
        payload = json.loads(handler.body.getvalue().decode("utf-8"))
        self.assertEqual(payload["provider"], "Open-Meteo")
        self.assertEqual(payload["forecast_days"], 7)
        build.assert_called_once_with("40.88", "71.45", "Axsikent")

    def test_weather_forecast_route_rejects_missing_coordinates(self):
        handler = FakeHandler("/api/weather_forecast?location_name=Axsikent")
        UnifiedPaleoHandler.do_GET(handler)
        self.assertEqual(handler.status, 400)
        payload = json.loads(handler.body.getvalue().decode("utf-8"))
        self.assertIn("Latitude and longitude are required", payload["message"])

    def test_nonfunctional_weather_forecast_is_not_exposed_in_analysis_ui(self):
        # The 7-day forecast was removed from the active UI because its
        # integration was nonfunctional. It must not be presented as a
        # working feature or be coupled to paleoclimate calculations.
        self.assertNotIn('id="weatherForecastCard"', app_web.HTML_PAGE)
        self.assertNotIn('onclick="loadWeatherForecast()"', app_web.HTML_PAGE)
        self.assertNotIn('fetch("/api/weather_forecast?"', app_web.HTML_PAGE)

    def test_health_route_reports_running_version(self):
        handler = FakeHandler("/healthz")
        UnifiedPaleoHandler.do_GET(handler)
        payload = json.loads(handler.body.getvalue().decode("utf-8"))
        self.assertEqual(handler.status, 200)
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["version"], "1.1.1")

    def test_unknown_get_route_returns_404_instead_of_empty_response(self):
        handler = FakeHandler("/this-route-does-not-exist")
        UnifiedPaleoHandler.do_GET(handler)
        self.assertEqual(handler.status, 404)

    def test_open_analysis_uses_initialized_window_state(self):
        self.assertIn("window.__uzpacAnalysisInitialized", app_web.HTML_PAGE)
        self.assertNotIn("if (!initializedAnalysis)", app_web.HTML_PAGE)

    def test_server_uses_threaded_http_server(self):
        self.assertTrue(issubclass(app_web.ThreadingHTTPServer, HTTPServer))

    def test_heavy_analysis_route_returns_busy_when_another_analysis_holds_lock(self):
        handler = FakeHandler("/api/data_analysis?start=650&end=700")
        handler._send_api_error = lambda error: (
            setattr(handler, "captured_error", error),
            FakeHandler._send_api_error(handler, error),
        )
        self.assertTrue(ANALYSIS_LOCK.acquire(blocking=False))
        try:
            UnifiedPaleoHandler.do_GET(handler)
            self.assertEqual(handler.status, 503)
            payload = json.loads(handler.body.getvalue().decode("utf-8"))
            self.assertEqual(payload["error"], "analysis_busy")
            self.assertEqual(handler.captured_error.status, 503)
        finally:
            ANALYSIS_LOCK.release()

    def test_analysis_lock_rejects_a_second_concurrent_analysis(self):
        handler = FakeHandler("/api/run_all")
        handler._send_api_error = lambda error: setattr(handler, "captured_error", error)
        self.assertTrue(ANALYSIS_LOCK.acquire(blocking=False))
        try:
            self.assertFalse(UnifiedPaleoHandler._acquire_analysis_lock(handler))
            self.assertIsInstance(handler.captured_error, APIError)
            self.assertEqual(handler.captured_error.status, 503)
            self.assertEqual(handler.captured_error.code, "analysis_busy")
        finally:
            ANALYSIS_LOCK.release()


    def test_pdf_export_uses_bce_ce_labels_and_current_source_status(self):
        start = app_web.HTML_PAGE.index("function exportAllResultsPdf()")
        pdf = app_web.HTML_PAGE[start:start + 30000]
        self.assertIn("reportCalendarYear(r)", pdf)
        self.assertIn("reportCalendarYear(year)", pdf)
        self.assertIn("function reportCalendarYear(value)", app_web.HTML_PAGE)
        self.assertIn("function reportPeriodLabel(start, end)", app_web.HTML_PAGE)
        self.assertNotIn("const reportCalendarYear", pdf)
        self.assertNotIn("const reportPeriodLabel", pdf)
        for row_name in ("minWRow", "maxYRow", "dryRow", "wetRow", "lowQRow", "uncRow"):
            self.assertNotIn(f"${{{row_name}.year_CE}} CE", app_web.HTML_PAGE)
        for row_name in ("minWinter", "maxSummer", "wetRow", "dryRow"):
            self.assertNotIn(f"${{{row_name}.year_CE}} CE", app_web.HTML_PAGE)
        self.assertNotIn("function reportPeriodLabel", pdf)
        self.assertIn(
            "reportPeriodLabel(lastAnalysisData.start, lastAnalysisData.end)", pdf
        )
        self.assertIn(
            "reportPeriodLabel(lastCompareData.start, lastCompareData.end)", pdf
        )
        self.assertNotIn("${r.year_CE} CE", pdf)
        self.assertNotIn("${year} CE", pdf)
        self.assertNotIn("<th>CE</th>", pdf)
        self.assertIn("UNVERIFIED_LEGACY_OUTPUT", pdf)
        self.assertIn("Current retrieval rejects cache files without a validated sidecar", pdf)
        self.assertIn("missing verified data returns unavailable", pdf)


    def test_calendar_year_inputs_keep_a_usable_width_and_are_shared_by_analysis_panels(self):
        self.assertIn(".calendar-year-controls input { flex: 1 1 0; min-width: 8rem; width: auto; }", app_web.HTML_PAGE)
        self.assertIn(".calendar-year-controls select { flex: 0 0 76px; width: 76px; }", app_web.HTML_PAGE)
        self.assertIn('id="start" type="number"', app_web.HTML_PAGE)
        self.assertIn('id="end" type="number"', app_web.HTML_PAGE)
        self.assertIn("function selectedCalendarPeriod()", app_web.HTML_PAGE)
        self.assertIn("const period = selectedCalendarPeriod();", app_web.HTML_PAGE)
        self.assertIn('fetch("/api/data_analysis?"', app_web.HTML_PAGE)
        self.assertIn("Taqqoslash uchun davrni shu yerda belgilang. Tanlangan BCE/CE oralig‘i asosiy tahlil davri bilan sinxronlanadi.", app_web.HTML_PAGE)

    def test_historical_climate_ui_explains_pre_1950_era5_limit_before_request(self):
        self.assertIn("ERA5 reanalysis qatori 1950-yildan boshlanadi.", app_web.HTML_PAGE)
        self.assertIn("1950-yilgacha bo‘lgan davr uchun bu bo‘lim hisoblamaydi", app_web.HTML_PAGE)

    def test_speleothem_ui_handles_missing_series_and_uses_shared_period(self):
        self.assertIn("const series=Array.isArray(data.series)?data.series:[]", app_web.HTML_PAGE)
        self.assertIn("if(!target)return;", app_web.HTML_PAGE)
        self.assertIn("Speleothem API returned no series inventory.", app_web.HTML_PAGE)
        self.assertIn("return new URLSearchParams({start: String(period.start), end: String(period.end)});", app_web.HTML_PAGE)

    def test_scientific_status_audit_exposes_file_level_inventory(self):
        self.assertIn('id="scientificFileAuditTable"', app_web.HTML_PAGE)
        self.assertIn('id="scientificPhase1AuditDetails"', app_web.HTML_PAGE)
        self.assertIn("phase.files||[]", app_web.HTML_PAGE)
        self.assertIn('data.interpretation||""', app_web.HTML_PAGE)

class FullReportArchaeologicalPassportTests(unittest.TestCase):
    def test_full_report_exports_all_220_canonical_site_passports(self):
        self.assertIn("async function exportAllResultsPdf()", app_web.HTML_PAGE)
        self.assertIn('fetch("/api/site_registry", { cache: "no-store" })', app_web.HTML_PAGE)
        self.assertIn("passportSites.length !== 220", app_web.HTML_PAGE)
        self.assertIn("siteIds.size !== 220", app_web.HTML_PAGE)
        self.assertIn("Appendix A. Archaeological passports for all 220 sites in Uzbekistan", app_web.HTML_PAGE)
        self.assertIn("Stratigraphy and cultural layers", app_web.HTML_PAGE)
        self.assertIn("Archaeobotanical evidence", app_web.HTML_PAGE)
        self.assertIn("marked NOT_REPORTED", app_web.HTML_PAGE)
        self.assertIn("@bottom-left", app_web.HTML_PAGE)
        self.assertIn("@bottom-center", app_web.HTML_PAGE)
        self.assertIn('@bottom-right { content: "Page " counter(page);', app_web.HTML_PAGE)
        self.assertIn("thead { display: table-header-group; }", app_web.HTML_PAGE)
        self.assertIn("tr { break-inside: avoid; page-break-inside: avoid; }", app_web.HTML_PAGE)
        self.assertIn(' / 100', app_web.HTML_PAGE)
        self.assertIn('isEn ? "NOT_REPORTED" : "MA’LUMOT YO‘Q"', app_web.HTML_PAGE)

        self.assertIn("class='kpi-row'", app_web.HTML_PAGE)
        self.assertEqual(app_web.HTML_PAGE.count("<div class='kpi'>"), 4)
        self.assertIn("Site / region / period", app_web.HTML_PAGE)
        self.assertIn("Dominant crop", app_web.HTML_PAGE)
        self.assertIn("crop_suitability_status", app_web.HTML_PAGE)
        self.assertIn("cropSuitabilityVerified", app_web.HTML_PAGE)
        self.assertIn("analysisApproved", app_web.HTML_PAGE)
        self.assertIn("const analysisApproved = String(lastAnalysisData?.scientific_reconstruction_status", app_web.HTML_PAGE)
        self.assertIn("No scientifically validated model output is available", app_web.HTML_PAGE)
        self.assertIn("anomalyApproved", app_web.HTML_PAGE)
        self.assertIn("No source-verified anomaly results are available", app_web.HTML_PAGE)
        self.assertIn("No scientifically validated interpretation is available", app_web.HTML_PAGE)
        self.assertIn("Modelled crop candidate", app_web.HTML_PAGE)
        self.assertIn("not archaeobotanical occurrence", app_web.HTML_PAGE)
        self.assertIn("const cmpApproved", app_web.HTML_PAGE)
        self.assertIn("Numerical values, rankings and charts are withheld", app_web.HTML_PAGE)
        self.assertIn("Comparison source files are withheld", app_web.HTML_PAGE)
        self.assertIn("soil_score_status", app_web.HTML_PAGE)

class AnalysisErrorClassificationTests(unittest.TestCase):
    def test_proxy_coverage_failure_is_a_scientific_input_error(self):
        error = classify_analysis_exception(
            ValueError("ML training blocked: proxy coverage is insufficient.")
        )
        self.assertEqual(error.status, 422)
        self.assertEqual(error.code, "scientific_input_unavailable")

    def test_unknown_site_selection_is_a_client_error(self):
        error = classify_analysis_exception(
            ValueError("Unknown archaeological site IDs: site_9")
        )
        self.assertEqual(error.status, 400)
        self.assertEqual(error.code, "invalid_request")

    def test_upstream_timeout_is_service_unavailable(self):
        error = classify_analysis_exception(
            urllib.error.URLError("timed out")
        )
        self.assertEqual(error.status, 503)
        self.assertEqual(error.code, "upstream_data_unavailable")

    def test_unexpected_error_remains_an_internal_server_error(self):
        error = classify_analysis_exception(RuntimeError("unexpected numerical bug"))
        self.assertEqual(error.status, 500)
        self.assertEqual(error.code, "internal_analysis_error")


if __name__ == "__main__":
    unittest.main()

import csv
import json
import math
import os
import re
import ssl
import sys
import urllib.request
from collections import defaultdict

EXT_DIR = "data/external_sources"

# 1. Guliya Ice Core (.txt) faylini avtomatik o'qish
def parse_noaa_guliya_decadal_text(text):
    """Parse the NOAA/WDS 2004-057 Guliya decadal series using its declared AD period."""
    period = re.search(
        r"PERIOD OF RECORD:\s*(\d{3,4})\s*-\s*(\d{3,4})\s*A\.D\.",
        text,
        flags=re.IGNORECASE,
    )
    if not period:
        raise ValueError("NOAA Guliya file has no recognised PERIOD OF RECORD metadata.")

    upper_year, lower_year = int(period.group(1)), int(period.group(2))
    if lower_year > upper_year:
        lower_year, upper_year = upper_year, lower_year

    lines = text.splitlines()
    data_marker = next(
        (index for index, line in enumerate(lines) if line.strip().lower() == "data:"),
        None,
    )
    if data_marker is None:
        raise ValueError("NOAA Guliya file is missing the DATA section.")

    rows = []
    row_pattern = re.compile(r"^\s*(\d{3,4})\s+(-?\d+(?:\.\d+)?)\b")
    for line in lines[data_marker + 1:]:
        match = row_pattern.match(line)
        if not match:
            continue
        year_ce, d18o = int(match.group(1)), float(match.group(2))
        if lower_year <= year_ce <= upper_year and math.isfinite(d18o):
            rows.append((year_ce, d18o))

    if not rows:
        raise ValueError("No Guliya decadal rows matched the declared AD period.")
    return rows


def load_guliya_ice():
    # The NOAA 2004-057 file explicitly declares a decadal AD series (1000-1990).
    # Other repository variants are not parsed until their own chronology schemas
    # are verified; guessing BP/CE from numerical magnitude is disabled.
    filename = "guliya_ice_2437_guliya-d18o.txt"
    path = os.path.join(EXT_DIR, filename)
    if not os.path.isfile(path):
        return {}

    with open(path, "r", encoding="utf-8", errors="replace") as stream:
        raw_text = stream.read()
    rows = parse_noaa_guliya_decadal_text(raw_text)
    mean_v = sum(value for _, value in rows) / len(rows)
    by_year = defaultdict(list)
    for year_ce, value in rows:
        by_year[year_ce].append(value - mean_v)
    return {
        year: round(sum(values) / len(values), 4)
        for year, values in sorted(by_year.items())
    }

# 2. NOAA Steinhilber 2012 solar TSI series (22-year averages)
def parse_noaa_steinhilber_tsi_text(text):
    """Parse NOAA 12894 using declared cal yr BP chronology and the named TSI column."""
    if not re.search(r"NOAA_Landing_Page:\\s*https://www\\.ncei\\.noaa\\.gov/access/paleo-search/study/12894", text):
        raise ValueError("File is not the expected NOAA Steinhilber study 12894.")
    time_unit = re.search(r"^#\\s*Time_Unit:\\s*(.+)$", text, flags=re.MULTILINE)
    first_year = re.search(r"^#\\s*First_Year:\\s*(-?\\d+)", text, flags=re.MULTILINE)
    last_year = re.search(r"^#\\s*Last_Year:\\s*(-?\\d+)", text, flags=re.MULTILINE)
    if not time_unit or time_unit.group(1).strip().lower() != "cal yr bp":
        raise ValueError("NOAA solar chronology is not declared as cal yr BP.")
    if not first_year or not last_year:
        raise ValueError("NOAA solar data are missing First_Year / Last_Year metadata.")

    upper_age, lower_age = int(first_year.group(1)), int(last_year.group(1))
    header_index = None
    headers = None
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line.strip().startswith("age_calBP"):
            headers = re.split(r"\\s+", line.strip())
            header_index = index
            break
    if headers is None or header_index is None:
        raise ValueError("NOAA solar TSI data header age_calBP was not found.")
    if "TSI" not in headers:
        raise ValueError("NOAA solar table does not contain a named TSI column.")

    age_index, tsi_index = headers.index("age_calBP"), headers.index("TSI")
    rows = []
    for line in lines[header_index + 1:]:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        columns = re.split(r"\\s+", stripped)
        if len(columns) <= max(age_index, tsi_index):
            continue
        try:
            age_cal_bp = float(columns[age_index])
            tsi_anomaly = float(columns[tsi_index])
        except ValueError:
            continue
        if not (math.isfinite(age_cal_bp) and math.isfinite(tsi_anomaly)):
            continue
        if not (min(lower_age, upper_age) <= age_cal_bp <= max(lower_age, upper_age)):
            continue
        # NOAA metadata declares calendar years BP; the BP reference epoch is 1950.
        year_ce = int(round(1950.0 - age_cal_bp))
        rows.append((year_ce, tsi_anomaly))

    if not rows:
        raise ValueError("NOAA Steinhilber file produced no valid TSI records.")
    return rows


def load_solar_tsi():
    # The NOAA 2012 file has explicit column names and cal yr BP chronology.
    # Other variants are ignored until their own units and schemas are verified.
    filename = "solar_tsi_steinhilber2012-noaa.txt"
    path = os.path.join(EXT_DIR, filename)
    if not os.path.isfile(path):
        return {}

    with open(path, "r", encoding="utf-8", errors="replace") as stream:
        raw_text = stream.read()
    rows = parse_noaa_steinhilber_tsi_text(raw_text)
    by_year = defaultdict(list)
    for year_ce, tsi_anomaly in rows:
        by_year[year_ce].append(tsi_anomaly)
    return {
        year: round(sum(values) / len(values), 3)
        for year, values in sorted(by_year.items())
    }

# 3. GloFAS Daryo oqimi bazasini olish (keshdan yoki API dan)
def read_discharge_cache(path):
    """Return only provenance-verified modelled discharge values from a cache file."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        metadata = data.get("_metadata", {}) if isinstance(data, dict) else {}
        if (
            metadata.get("source") != "open-meteo-flood-api"
            or metadata.get("provenance_class") != "MODELLED"
            or metadata.get("synthetic") is not False
            or metadata.get("variable") != "river_discharge"
        ):
            return []
        return read_discharge_payload(data)
    except (OSError, ValueError, TypeError, AttributeError):
        return []


def get_glofas_baseline(lat, lon):
    os.makedirs(EXT_DIR, exist_ok=True)
    presets = [
        (40.88, 71.45, "glofas_Axsikent_Sirdaryo.json"),
        (40.87, 69.00, "glofas_Qanqa_Ohangaron.json"),
        (39.75, 68.78, "glofas_Chilhujra_Tog.json"),
    ]
    target_json = os.path.join(EXT_DIR, f"glofas_{lat:.2f}_{lon:.2f}.json")
    for plat, plon, filename in presets:
        if abs(lat - plat) < 0.05 and abs(lon - plon) < 0.05:
            candidate = os.path.join(EXT_DIR, filename)
            if os.path.isfile(candidate):
                target_json = candidate
            break



    values = read_discharge_cache(target_json)
    if not values:
        url = (
            f"https://flood-api.open-meteo.com/v1/flood?"
            f"latitude={lat}&longitude={lon}&start_date=1984-01-01&end_date=2024-12-31"
            f"&daily=river_discharge"
        )
        request = urllib.request.Request(
            url, headers={"User-Agent": "UzPaC-Paleoclimate-Platform/1.0"}
        )
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except Exception as exc:
            raise RuntimeError(
                f"GloFAS/Open-Meteo Flood data unavailable at {lat:.3f}, {lon:.3f}; "
                "no synthetic discharge baseline was substituted."
            ) from exc

        values = read_discharge_payload(payload)
        if not values:
            raise RuntimeError(
                f"No valid river_discharge observations returned at {lat:.3f}, {lon:.3f}."
            )
        payload["_metadata"] = {
            "source": "open-meteo-flood-api",
            "provenance_class": "MODELLED",
            "variable": "river_discharge",
            "unit": "m3 s-1",
            "period": "1984-01-01/2024-12-31",
            "latitude": float(lat),
            "longitude": float(lon),
            "synthetic": False,
        }
        live_path = os.path.join(EXT_DIR, f"glofas_{lat:.2f}_{lon:.2f}_live.json")
        with open(live_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False)
        target_json = live_path

    if not values:
        values = read_discharge_cache(target_json)
    if not values:
        raise RuntimeError(f"No valid river discharge values in cache: {target_json}")
    return round(sum(values) / len(values), 2)


def read_discharge_payload(payload):
    if not isinstance(payload, dict):
        return []
    series = payload.get("daily", {}).get("river_discharge", [])
    values = []
    for value in series:
        try:
            number = float(value)
        except (TypeError, ValueError):
            continue
        if math.isfinite(number) and number >= 0:
            values.append(number)
    return values

# 4. FAO EcoCrop ekinlar mosligi (0-100 ball)
def evaluate_crops(air_t, precip_mm, river_q, base_q):
    # Sug'orish koeffitsienti (daryo oqimi yuqori bo'lsa sun'iy sug'orish yog'in yetishmovchiligini qoplaydi)
    irrig_bonus = min(35.0, (river_q / max(base_q, 1.0)) * 22.0)

    def score_crop(t_opt, p_req, needs_heavy_water=False):
        t_fit = max(0.0, 1.0 - abs(air_t - t_opt) / 11.0) * 50.0
        eff_water = precip_mm + (river_q * 1.4 if needs_heavy_water else irrig_bonus * 6.0)
        w_fit = min(eff_water / p_req, 1.0) * 50.0
        return round(min(100.0, t_fit + w_fit), 1)

    wheat = score_crop(16.5, 420.0, False)
    barley = score_crop(15.0, 350.0, False)
    rice = score_crop(22.0, 950.0, True)
    grape = score_crop(19.0, 460.0, False)
    best = max([("Bug'doy", wheat), ("Arpa", barley), ("Sholi", rice), ("Uzum", grape)], key=lambda x: x[1])
    return wheat, barley, rice, grape, f"{best[0]} ({best[1]})"

def interp_series(d_map, y):
    if not d_map:
        return 0.0
    ks = sorted(d_map.keys())
    if y in d_map:
        return d_map[y]
    if y <= ks[0]:
        return d_map[ks[0]]
    if y >= ks[-1]:
        return d_map[ks[-1]]
    for i in range(len(ks) - 1):
        y1, y2 = ks[i], ks[i + 1]
        if y1 <= y <= y2:
            return d_map[y1] + ((y - y1) / (y2 - y1)) * (d_map[y2] - d_map[y1])
    return 0.0

def build_integrated_external_proxy_cache(output_path="data/integrated_external_proxies.json"):
    """Build the combined proxy cache explicitly; importing this module has no side effects."""
    guliya_map = load_guliya_ice()
    solar_map = load_solar_tsi()
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump({
            "_metadata": {
                "synthetic": False,
                "description": "Parsed source proxy series; chronology and units must be checked per source.",
            },
            "guliya": guliya_map,
            "solar_tsi": solar_map,
        }, f, ensure_ascii=False, indent=2)
    print(
        f"Yuklangan tashqi proksilar: Guliya Ice = {len(guliya_map)} nuqta | "
        f"Solar TSI = {len(solar_map)} nuqta"
    )
    return output_path


if __name__ == "__main__":
    build_integrated_external_proxy_cache()


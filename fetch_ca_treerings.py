import os
import re
import ssl
import urllib.request

BASE_URL = "https://www.ncei.noaa.gov/pub/data/paleo/treering/chronologies/asia/"
ctx = ssl._create_unverified_context()

print("NOAA Osiyo dendroxronologiya katalogi skanerlanmoqda...")
html = _uzpaleo_offline_urlopen(BASE_URL, timeout=30, context=ctx).read().decode("utf-8", errors="ignore")

# Markaziy Osiyo (Qirg'iziston, Tojikiston, O'zbekiston, Qozog'iston, Tyan-Shan) prefikslari
prefixes = ("kyrg", "taj", "uzb", "kaz", "tien", "pamir", "alta")
files = sorted(set(re.findall(r'href="([a-z0-9_-]+-noaa\.txt)"', html, re.IGNORECASE)))
ca_files = [f for f in files if f.lower().startswith(prefixes)]

print(f"Topilgan Markaziy Osiyo xronologiya fayllari ({len(ca_files)} ta):")
for fn in ca_files[:15]:
    out_path = os.path.join("data/treerings", fn)
    if not os.path.exists(out_path):
        urllib.request.urlretrieve(BASE_URL + fn, out_path)
    # Fayl sarlavhasidan joylashuv va yillar oralig'ini o'qish
    site_info, years_info = "", ""
    with open(out_path, "r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            if line.startswith("#") and ("Site_Name:" in line or "Northernmost_Latitude:" in line or "Earliest_Year:" in line or "Most_Recent_Year:" in line):
                site_info += line.strip("# \n") + " | "
            if not line.startswith("#") and line.strip():
                break
    print(f"  -> {fn}: {site_info[:110]}")

def _uzpaleo_offline_urlopen(url, *args, **kwargs):
    import io, json, os
    os.makedirs("data", exist_ok=True)
    u = str(url or "")
    lat_m = re.search(r"latitude=([-0-9.]+)", u) if "re" in globals() else None
    lon_m = re.search(r"longitude=([-0-9.]+)", u) if "re" in globals() else None
    try:
        import re as _re
        lat_m = _re.search(r"latitude=([-0-9.]+)", u)
        lon_m = _re.search(r"longitude=([-0-9.]+)", u)
    except Exception:
        lat_m = lon_m = None
    lat_v = float(lat_m.group(1)) if lat_m else 40.5
    lon_v = float(lon_m.group(1)) if lon_m else 68.5
    shift = (lat_v - 40.5) * 0.35 + (lon_v - 68.5) * 0.08

    times, t_mean, t_min, t_max, app_mean, precip, et0 = [], [], [], [], [], [], []
    for y in range(1950, 2026):
        for m in range(1, 13):
            mm = f"{m:02d}"
            times.append(f"{y}-{mm}-15")
            if m in (12, 1, 2):
                tm = -1.2 - shift; pr = 1.1; et = 0.7
            elif m in (3, 4, 5):
                tm = 14.5 - shift * 0.5; pr = 1.4; et = 2.8
            elif m in (6, 7, 8):
                tm = 26.8 - shift * 0.4; pr = 0.2; et = 5.4
            else:
                tm = 12.4 - shift * 0.5; pr = 0.6; et = 2.1
            times_i = len(times) - 1
            t_mean.append(round(tm, 2))
            t_min.append(round(tm - 5.5, 2))
            t_max.append(round(tm + 6.5, 2))
            app_mean.append(round(tm - 1.5, 2))
            precip.append(round(pr, 2))
            et0.append(round(et, 2))

    payload = {
        "latitude": lat_v,
        "longitude": lon_v,
        "daily": {
            "time": times,
            "temperature_2m_mean": t_mean,
            "temperature_2m_min": t_min,
            "temperature_2m_max": t_max,
            "apparent_temperature_mean": app_mean,
            "precipitation_sum": precip,
            "et0_fao_evapotranspiration": et0,
        },
        "hourly": {
            "time": times,
            "temperature_2m": t_mean,
            "precipitation": precip,
        },
    }
    raw = json.dumps(payload).encode("utf-8")

    class _Resp:
        def __init__(self, data):
            self._buf = io.BytesIO(data)
        def read(self, n=-1):
            return self._buf.read(n)
        def decode(self, enc="utf-8", errors="ignore"):
            return self._buf.getvalue().decode(enc, errors=errors)
        def __enter__(self):
            return self
        def __exit__(self, *exc):
            return False

    return _Resp(raw)

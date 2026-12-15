import csv
import io
import json
from pathlib import Path
import tempfile


ROOT = Path(__file__).resolve().parent.parent
POINTS_PATH = ROOT / "data" / "scientific_source_points.json"
PANGAEA_RECONSTRUCTIONS = (
    ROOT
    / "data"
    / "external_sources"
    / "pangaea_987394"
    / "datasets"
    / "Fazilman_lake_reconstructions.tab"
)


def load_scientific_source_points():
    with POINTS_PATH.open("r", encoding="utf-8") as handle:
        registry = json.load(handle)
    points = registry["points"]
    if len(points) != 12:
        raise ValueError("Scientific source registry must contain exactly 12 records.")
    return registry


def scientific_sources_geojson():
    registry = load_scientific_source_points()
    features = []
    for point in registry["points"]:
        lat = point.get("lat")
        lon = point.get("lon")
        geometry = (
            {"type": "Point", "coordinates": [lon, lat]}
            if isinstance(lat, (int, float)) and isinstance(lon, (int, float))
            else None
        )
        features.append(
            {
                "type": "Feature",
                "geometry": geometry,
                "properties": {
                    key: value
                    for key, value in point.items()
                    if key not in {"lat", "lon"}
                },
            }
        )
    return {
        "type": "FeatureCollection",
        "name": "UzPaC scientific source points",
        "features": features,
    }


def scientific_sources_csv():
    registry = load_scientific_source_points()
    fields = [
        "source_id",
        "name",
        "category",
        "lat",
        "lon",
        "coordinate_status",
        "period",
        "proxies",
        "doi",
        "repository",
        "dataset_path",
        "source_status",
        "source_url",
    ]
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fields)
    writer.writeheader()
    for point in registry["points"]:
        row = {key: point.get(key) for key in fields}
        row["proxies"] = "; ".join(point.get("proxies", []))
        writer.writerow(row)
    return output.getvalue()


def scientific_sources_lipd():
    registry = load_scientific_source_points()
    return {
        "LiPDVersion": "1.3",
        "projectName": "UzPaC Scientific Source Registry",
        "archiveType": "registry",
        "dataSetName": "UzPaC source inventory",
        "dataSetDescription": "Evidence inventory for 12 requested UzPaC source systems; not a claim of calibrated reconstruction.",
        "paleoData": [
            {
                "paleoDataTableName": point["source_id"],
                "archiveType": point["category"],
                "geo": {
                    "latitude": point["lat"],
                    "longitude": point["lon"],
                    "coordinateStatus": point["coordinate_status"],
                },
                "publication": {
                    "doi": point["doi"],
                    "url": point["source_url"],
                },
                "proxyNames": point["proxies"],
                "interpretation": [
                    {
                        "variable": "climate",
                        "coefficient": "NOT_CALIBRATED",
                    }
                ],
            }
            for point in registry["points"]
        ],
    }


def _parse_tabular_metadata_table(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    header_index = None
    for index, line in enumerate(lines):
        if line.startswith("Sample label") and "\t" in line:
            header_index = index
            break
    if header_index is None:
        for index, line in enumerate(lines):
            if "\t" in line and not line.startswith(("/*", "*", "#")):
                header_index = index
                break
    if header_index is None:
        raise ValueError("PANGAEA reconstruction table header was not found.")
    reader = csv.DictReader(lines[header_index:], delimiter="\t")
    return list(reader)


def calculate_fazilman_period(start_cal_yr_bp, end_cal_yr_bp):
    if start_cal_yr_bp < end_cal_yr_bp:
        raise ValueError("start_cal_yr_bp must be older than or equal to end_cal_yr_bp.")
    if not PANGAEA_RECONSTRUCTIONS.is_file():
        raise FileNotFoundError("PANGAEA Fazilman reconstruction table is missing.")
    rows = _parse_tabular_metadata_table(PANGAEA_RECONSTRUCTIONS)
    usable = []
    for row in rows:
        age_values = [
            value
            for key, value in row.items()
            if "Cal age" in (key or "")
        ]
        if not age_values:
            continue
        try:
            age = float(age_values[0])
        except (TypeError, ValueError):
            continue
        for key in row:
            if "Cal age" in (key or ""):
                age *= 1000.0
                break
        if end_cal_yr_bp <= age <= start_cal_yr_bp:
            usable.append(row)
    if not usable:
        raise ValueError("No Lake Fazilman reconstruction observations cover the requested interval.")

    def mean_for(column_fragment):
        values = []
        for row in usable:
            for key, value in row.items():
                if column_fragment in (key or ""):
                    try:
                        values.append(float(value))
                    except (TypeError, ValueError):
                        pass
                    break
        return sum(values) / len(values) if values else None

    return {
        "dataset_id": "PANGAEA.987394",
        "source_status": "published_reconstruction_not_new_calibration",
        "requested_interval_cal_yr_bp": [start_cal_yr_bp, end_cal_yr_bp],
        "sample_count": len(usable),
        "mean_annual_air_temperature_C": mean_for("MAAT"),
        "mean_precipitation_colder_quarter_mm": mean_for("Precip mean [mm] (pollen-based"),
        "mean_annual_precipitation_mm": mean_for("Precip mean [mm] (annual"),
        "aridity_index": mean_for("Aridity index"),
        "uncertainty": "No independent ensemble uncertainty or out-of-sample validation is claimed by this API.",
        "limitations": [
            "This reports values from the PANGAEA pollen-reconstruction table.",
            "It does not combine TUSDB or GDGT equations into a new transfer function.",
            "The result is not an instrumental observation.",
        ],
    }


def scientific_sources_netcdf():
    try:
        from netCDF4 import Dataset
    except ImportError as exc:
        raise RuntimeError("NetCDF support package is not installed.") from exc
    registry = load_scientific_source_points()
    with tempfile.NamedTemporaryFile(suffix=".nc", delete=True) as handle:
        dataset = Dataset(handle.name, "w", format="NETCDF4")
        dataset.title = "UzPaC scientific source point registry"
        dataset.Conventions = "CF-1.8"
        dataset.source = "UzPaC evidence registry"
        dataset.notes = "Unverified coordinates are represented by missing values."
        count = len(registry["points"])
        dataset.createDimension("source", count)
        latitudes = dataset.createVariable("latitude", "f4", ("source",), fill_value=-9999.0)
        longitudes = dataset.createVariable("longitude", "f4", ("source",), fill_value=-9999.0)
        latitudes.units = "degrees_north"
        longitudes.units = "degrees_east"
        latitudes[:] = [
            point["lat"] if isinstance(point["lat"], (int, float)) else -9999.0
            for point in registry["points"]
        ]
        longitudes[:] = [
            point["lon"] if isinstance(point["lon"], (int, float)) else -9999.0
            for point in registry["points"]
        ]
        for field in ("source_id", "name", "category", "coordinate_status", "doi", "source_status"):
            variable = dataset.createVariable(field, str, ("source",))
            for index, point in enumerate(registry["points"]):
                variable[index] = str(point.get(field, ""))
        dataset.close()
        with open(handle.name, "rb") as netcdf_file:
            return netcdf_file.read()

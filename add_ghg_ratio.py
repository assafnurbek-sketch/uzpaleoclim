"""Attach a sourced atmospheric CO2 reconstruction to Holocene feature rows.

Expected input:
  holocene_features.csv: start_bp,end_bp,...
  data/external_sources/co2_reconstruction.csv:
      age_bp,co2_ppm,source,citation

No placeholder concentrations, constant extension, or zero defaults are allowed.
The output is withheld if any feature interval lacks source coverage.
"""
import csv
import math
from pathlib import Path


FEATURES_PATH = Path("holocene_features.csv")
CO2_PATH = Path("data/external_sources/co2_reconstruction.csv")
OUTPUT_PATH = Path("climate_with_ghg.csv")


def load_co2_records(path=CO2_PATH):
    if not path.is_file():
        raise FileNotFoundError(
            f"Source CO2 reconstruction not found: {path}. "
            "Do not substitute illustrative concentrations."
        )
    records = []
    with path.open("r", newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        required = {"age_bp", "co2_ppm", "source", "citation"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError("CO2 input must include age_bp, co2_ppm, source and citation columns.")
        for row in reader:
            age = float(row["age_bp"])
            concentration = float(row["co2_ppm"])
            if not math.isfinite(age) or not math.isfinite(concentration) or concentration <= 0:
                raise ValueError("CO2 input contains invalid age or concentration values.")
            if not row["source"].strip() or not row["citation"].strip():
                raise ValueError("Every CO2 record must include source and citation metadata.")
            records.append((age, concentration, row["source"].strip(), row["citation"].strip()))
    if len(records) < 2:
        raise ValueError("At least two sourced CO2 records are required.")
    return sorted(records, key=lambda item: item[0])


def attach_co2(features_path=FEATURES_PATH, co2_path=CO2_PATH, output_path=OUTPUT_PATH):
    records = load_co2_records(co2_path)
    if not features_path.is_file():
        raise FileNotFoundError(f"Feature input not found: {features_path}")
    output_rows = []
    with features_path.open("r", newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        raise ValueError("Feature input is empty.")
    previous = None
    for row in rows:
        start_bp = float(row["start_bp"])
        end_bp = float(row["end_bp"])
        lo, hi = sorted((start_bp, end_bp))
        selected = [record for record in records if lo <= record[0] <= hi]
        if not selected:
            raise ValueError(
                f"No sourced CO2 data cover feature interval {lo}..{hi} BP; "
                "gap filling is not enabled."
            )
        concentration = sum(record[1] for record in selected) / len(selected)
        result = dict(row)
        result["co2_ppm"] = round(concentration, 3)
        result["co2_source"] = "; ".join(sorted({record[2] for record in selected}))
        result["co2_citation"] = "; ".join(sorted({record[3] for record in selected}))
        if previous is not None:
            result["co2_concentration_ratio_to_previous_interval"] = round(concentration / previous, 5)
        else:
            result["co2_concentration_ratio_to_previous_interval"] = ""
        previous = concentration
        output_rows.append(result)

    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(output_rows[0].keys()))
        writer.writeheader()
        writer.writerows(output_rows)
    return output_path


if __name__ == "__main__":
    output = attach_co2()
    print(f"Saqlandi: {output}")

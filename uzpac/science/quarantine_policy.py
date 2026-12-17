"""Quarantine gate: legacy model data are not scientific inputs.
Re-enable only after provenance, independent validation and explicit review.
"""
from pathlib import PurePosixPath

QUARANTINED_CSV = frozenset([
    "results/ML_TOP3_Abdullabiytepa_II_300_400_CE.csv",
    "results/ML_TOP3_Afrosiyob_300_400_CE.csv",
    "results/ML_TOP3_Afrosiyob__Samarqand_0_400_CE.csv",
    "results/ML_TOP3_Afrosiyob__Samarqand_300_400_CE.csv",
    "results/ML_TOP3_Ajdohotepa_300_400_CE.csv",
    "results/ML_TOP3_Antiochia_in_Scythia_300_400_CE.csv",
    "results/ML_TOP3_Aqchatepa_300_400_CE.csv",
    "results/ML_TOP3_Axsikent_-300_2026_CE.csv",
    "results/ML_TOP3_Axsikent__Farg_ona_vodiysi_-300_2026_CE.csv",
    "results/ML_TOP3_Axsikent__Farg_ona_vodiysi_-300_2200_CE.csv",
    "results/ML_TOP3_Axsikent__Farg_ona_vodiysi_0_400_CE.csv",
    "results/ML_TOP3_Axsikent__Farg_ona_vodiysi_1_400_CE.csv",
    "results/ML_TOP3_Axsikent__Farg_ona_vodiysi_2000_2200_CE.csv",
    "results/ML_TOP3_Beshqoʻrgʻontepa_300_400_CE.csv",
    "results/ML_TOP3_Burquttepa_300_400_CE.csv",
    "results/ML_TOP3_Chilhujra__Ustrushona_0_400_CE.csv",
    "results/ML_TOP3_Chilhujra__Ustrushona_300_400_CE.csv",
    "results/ML_TOP3_Chilla_mozortepa_300_400_CE.csv",
    "results/ML_TOP3_Choshtepa_0_400_CE.csv",
    "results/ML_TOP3_Choshtepa__Samarqand_viloyati__Urgut_tumani_300_400_CE.csv",
    "results/ML_TOP3_Mizdaxkon__Xorazm_300_400_CE.csv",
    "results/ML_TOP3_Mizdaxkon__Xorazm___Nukus_-20_1200_CE.csv",
    "results/ML_TOP3_Poykent__Buxoro_vohasi_300_400_CE.csv",
    "results/ML_TOP3_Qanqa__Toshkent_vohasi_-300_2026_CE.csv",
    "results/ML_TOP3_Qanqa__Toshkent_vohasi_0_400_CE.csv",
    "results/ML_TOP3_Qanqa__Toshkent_vohasi_1_400_CE.csv",
    "results/ML_TOP3_Siypantosh_0_2000_CE.csv",
    "results/ML_TOP3_Siypantosh_300_400_CE.csv",
    "results/ML_TOP3_Zartepa_300_400_CE.csv",
    "results/SEASONAL_Abdullabiytepa_II_300_400_CE.csv",
    "results/SEASONAL_Afrosiyob_300_400_CE.csv",
    "results/SEASONAL_Afrosiyob__Samarqand_0_400_CE.csv",
    "results/SEASONAL_Afrosiyob__Samarqand_300_400_CE.csv",
    "results/SEASONAL_Ajdohotepa_300_400_CE.csv",
    "results/SEASONAL_Antiochia_in_Scythia_300_400_CE.csv",
    "results/SEASONAL_Aqchatepa_300_400_CE.csv",
    "results/SEASONAL_Axsikent_-300_2026_CE.csv",
    "results/SEASONAL_Axsikent__Farg_ona_vodiysi_-300_2026_CE.csv",
    "results/SEASONAL_Axsikent__Farg_ona_vodiysi_-300_2200_CE.csv",
    "results/SEASONAL_Axsikent__Farg_ona_vodiysi_0_400_CE.csv",
    "results/SEASONAL_Axsikent__Farg_ona_vodiysi_1_400_CE.csv",
    "results/SEASONAL_Axsikent__Farg_ona_vodiysi_2000_2200_CE.csv",
    "results/SEASONAL_Beshqoʻrgʻontepa_300_400_CE.csv",
    "results/SEASONAL_Burquttepa_300_400_CE.csv",
    "results/SEASONAL_Chilhujra__Ustrushona_0_400_CE.csv",
    "results/SEASONAL_Chilhujra__Ustrushona_300_400_CE.csv",
    "results/SEASONAL_Chilla_mozortepa_300_400_CE.csv",
    "results/SEASONAL_Choshtepa_0_400_CE.csv",
    "results/SEASONAL_Choshtepa__Samarqand_viloyati__Urgut_tumani_300_400_CE.csv",
    "results/SEASONAL_Mizdaxkon__Xorazm_300_400_CE.csv",
    "results/SEASONAL_Poykent__Buxoro_vohasi_300_400_CE.csv",
    "results/SEASONAL_Qanqa__Toshkent_vohasi_-300_2026_CE.csv",
    "results/SEASONAL_Qanqa__Toshkent_vohasi_0_400_CE.csv",
    "results/SEASONAL_Qanqa__Toshkent_vohasi_1_400_CE.csv",
    "results/SEASONAL_Siypantosh_0_2000_CE.csv",
    "results/SEASONAL_Siypantosh_300_400_CE.csv",
    "results/SEASONAL_Zartepa_300_400_CE.csv",
    "results/paleo_reconstruction_300_400_CE.csv",
    "results/series_220_1900_2025.csv"
])


def is_quarantined(name):
    p = PurePosixPath(str(name))
    # Block old outputs and paired HTML; keep unrelated verified inputs.
    if len(p.parts) != 2 or p.parts[0] != "results":
        return False
    return (p.suffix.lower() in {".csv", ".html"}
            and (str(p.with_suffix(".csv")) in QUARANTINED_CSV
                 or p.name.startswith(("ML_TOP3_", "SEASONAL_"))))


def require_legacy_pipeline_disabled():
    raise RuntimeError("QUARANTINED_UNVALIDATED_LEGACY_OUTPUT: scientific review required")

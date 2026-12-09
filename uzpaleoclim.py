"""
UzPaleoClim: O'zbekiston va Markaziy Osiyo arxeologik yodgorliklari uchun
ko'p proksili (Multi-Proxy) va Machine Learning paleoiqlim rekonstruksiya tizimi.
"""
import argparse
import os
from ml_paleo_ensemble import run_ml_reconstruction

UZB_PRESETS = {
    "axsikent":      {"name": "Axsikent (Farg'ona vodiysi)",  "lat": 40.88, "lon": 71.45},
    "qanqa":         {"name": "Qanqa (Toshkent vohasi)",      "lat": 40.87, "lon": 69.00},
    "chilhujra":     {"name": "Chilhujra (Ustrushona)",       "lat": 39.75, "lon": 68.78},
    "afrosiyob":     {"name": "Afrosiyob (Samarqand)",        "lat": 39.67, "lon": 66.99},
    "poykent":       {"name": "Poykent (Buxoro vohasi)",      "lat": 39.58, "lon": 64.01},
    "dalvarzintepa": {"name": "Dalvarzintepa (Surxondaryo)",  "lat": 38.22, "lon": 67.91},
    "sopollitepa":   {"name": "Sopollitepa (Sherobod)",       "lat": 37.65, "lon": 66.95},
    "mizdaxkon":     {"name": "Mizdaxkon (Xorazm / Nukus)",   "lat": 42.40, "lon": 59.38},
}

def main():
    parser = argparse.ArgumentParser(
        description="UzPaleoClim — O'zbekiston paleoiqlim va agroekologiya rekonstruksiya tizimi"
    )
    parser.add_argument("--site", type=str, help="Tayyor yodgorlik nomi (masalan: axsikent, qanqa, chilhujra, afrosiyob)")
    parser.add_argument("--lat", type=float, help="Kenglik (Latitude, masalan 40.88)")
    parser.add_argument("--lon", type=float, help="Uzunlik (Longitude, masalan 71.45)")
    parser.add_argument("--start", type=int, default=300, help="Boshlanish yili (CE, mil.avv. uchun manfiy)")
    parser.add_argument("--end", type=int, default=400, help="Tugash yili (CE)")
    parser.add_argument("--step", type=int, default=10, help="Qadam (yillarda)")
    parser.add_argument("--list-sites", action="store_true", help="O'zbekiston tayyor yodgorliklar ro'yxatini ko'rish")
    args = parser.parse_args()

    if args.list_sites:
        print("\nO'zbekiston tayyor arxeologik nuqtalari (--site):")
        for k, v in UZB_PRESETS.items():
            print(f"  - {k:15s}: {v['name']} ({v['lat']}°N, {v['lon']}°E)")
        return

    if args.site and args.site.lower() in UZB_PRESETS:
        preset = UZB_PRESETS[args.site.lower()]
        lat, lon, label = preset["lat"], preset["lon"], preset["name"]
    elif args.lat is not None and args.lon is not None:
        lat, lon = args.lat, args.lon
        label = args.site if args.site else f"Nuqta_{lat}_{lon}"
    else:
        print("Mavjud tayyor nuqtalar: " + ", ".join(UZB_PRESETS.keys()))
        choice = input("Yodgorlik nomini kiriting (yoki koordinata: lat, lon): ").strip()
        if choice.lower() in UZB_PRESETS:
            preset = UZB_PRESETS[choice.lower()]
            lat, lon, label = preset["lat"], preset["lon"], preset["name"]
        elif "," in choice:
            parts = [x.strip() for x in choice.split(",")]
            lat, lon = float(parts[0]), float(parts[1])
            label = input("Joy nomi: ").strip() or f"Nuqta_{lat}_{lon}"
        else:
            preset = UZB_PRESETS["axsikent"]
            lat, lon, label = preset["lat"], preset["lon"], preset["name"]
        args.start = int(input("Boshlanish yili (CE, masalan 300): ").strip() or "300")
        args.end = int(input("Tugash yili (CE, masalan 400): ").strip() or "400")
        args.step = int(input("Qadam (yillarda, masalan 10): ").strip() or "10")

    out_html = run_ml_reconstruction(lat, lon, args.start, args.end, args.step, label)
    os.system(f"open '{out_html}'")

if __name__ == "__main__":
    main()

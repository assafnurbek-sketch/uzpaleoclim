# UzPaleoClim — O'zbekiston va Markaziy Osiyo Paleoiqlim va Agroekologiya Tizimi

**UzPaleoClim** — arxeologik yodgorliklar va tarixiy vohalar uchun ko'p proksili (Multi-Proxy) va Machine Learning (Random Forest + Gradient Boosting + Gaussian Process) asosida o'tmishdagi iqlim, real his qilinadigan harorat (°C), daryo suv sarfi va qadimgi ekinlar hosildorligini rekonstruksiya qiluvchi ochiq manbali dasturiy majmua.

## Ishga tushirish
```bash
python3 uzpaleoclim.py --list-sites
python3 uzpaleoclim.py --site axsikent --start 300 --end 400 --step 10
python3 uzpaleoclim.py --site "Afrosiyob" --lat 39.67 --lon 66.99 --start 500 --end 800 --step 20


Bu `README.md` faylini yopib saqlaydi va darhol **Axsikent (`300–400 CE`)** uchun Top-3 ML ansambl rekonstruksiyasini ishga tushiradi[span_1](start_span)[span_1](end_span).

cat << 'END_README' > README.md
# UzPaleoClim — O'zbekiston Paleoiqlim va Agroekologiya Tizimi
O'zbekiston arxeologik yodgorliklari uchun ko'p proksili (Multi-Proxy) va Top-3 ML (Random Forest + Gradient Boosting + Gaussian Process) paleoiqlim rekonstruksiya tizimi.

## Ishga tushirish
python3 uzpaleoclim.py --list-sites
python3 uzpaleoclim.py --site axsikent --start 300 --end 400 --step 10
END_README

python3 uzpaleoclim.py --site axsikent --start 300 --end 400 --step 10


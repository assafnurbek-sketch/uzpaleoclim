import json
import os

with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

# 1. Import compare_sites
if "from compare_sites import run_multi_site_comparison" not in code:
    code = code.replace(
        "from seasonal_paleo import run_seasonal_paleo",
        "from seasonal_paleo import run_seasonal_paleo\nfrom compare_sites import run_multi_site_comparison"
    )

# 2. UI bo'limini qo'shish (outputArea dan keyin)
compare_ui = """  <div class="card">
    <h3 style="margin:0 0 8px 0; font-size:16px;">Vohalararo Qiyosiy Tahlil (Bir nechta yodgorlikni yonma-yon solishtirish)</h3>
    <p style="margin:0 0 10px 0; font-size:12.5px; color:#475569;">Solishtirmoqchi bo'lgan yodgorliklarni belgilang (yuqoridagi Boshlanish, Tugash va Qadam yillari qo'llaniladi):</p>
    <div id="compareCheckboxes" style="display:flex; flex-wrap:wrap; gap:10px; margin-bottom:12px;">
      <label style="display:flex;align-items:center;      <label style="display:flex;align-i0px;border:1px solid #cbd5e1;border-radius:7px;cursor:pointer;"><input type="checkbox" value="axsikent" checked style="width:auto;"> Axsikent</label>
      <label style="display:flex;align-items:center;gap:5px;background:#f8fafc;padding:6px 10px;border:1px solid #cbd5e1;border-radius:7px;cursor:pointer;"><input type="checkbox" value="qanqa" checked style="width:auto;"> Qanqa</label>
      <label style="display:flex;align-items:center;gap:5px;background:#f8fafc;padding:6px 10px;border:1px solid #cbd5e1;border-radius:7px;cursor:pointer;"><input type="checkbox" value="chilhujra" checked style="width:auto;"> Chilhujra</label>
      <label style="display:flex;align-items:center;gap:5px;background:#f8fafc;padding:6px 10px;border:1px solid #cbd5e1;border-radius:7px;cursor:pointer;"><input type="checkbox" value="afrosiyob" checked style="width:auto;"> Afrosiyob</label>
      <label style="display:flex;align-items:center;gap:5px;background:#f8fafc;padding:6px 10px;border:1px solid #cbd5e1;border-radius:7px;cursor:pointer;"><input type="checkbox" value="poykent" checked style="width:auto;"> Poykent</label>
      <label style="display:flex;align-items:center;gap:5px;background:#f8fafc;padding:6px 10px;border:1px solid #cbd5e1;border-radius:7px;cursor:pointer;"><input type="checkbox" value="dalvarzintepa" style="width:auto;"> Dalvarzintepa</label>
      <label style="display:flex;align-items:center;gap:5px;background:#f8fafc;padding:6px 10px;border:1px solid #cbd5e1;border-radius:7px;cursor:pointer;"><input type="checkbox" value="mizdaxkon" style="width:auto;"> Mizdaxkon</label>
    </div>
    <button onclick="runCompare()" id="cmpBtn" style="width:auto; background:#0f766e;">Tanlangan Yodgorliklarni Solishtirish</button>

    <div id="compareResultArea" style="display:none; margin-top:16px;">
      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
        <b id="cmpTitle" style="font-size:14.5px;"></b>
        <div id="cmpDownloads"></div>
      </div>
      <div style="display:grid; grid-template-columns:1fr 1fr; gap:14px; margin-bottom:14px;">
        <div class="chart-box">
          <div class="chart-title">Vohalararo Havo Harorati (°C) Qiyosiy Grafigi</div>
          <svg id="cmpTempSvg" viewBox="0 0 460 195" width="100%"></svg>
        </div>
        <div class="chart-box">
          <div class="chart-title">Vohalararo Yillik Yog'ingarchilik (mm) Qiyosiy Grafigi</div>
          <svg id="cmpPrecipSvg" viewBox="0 0 460 195" width="100%"></svg>
        </div>
      </div>
      <div style="overflow-x:auto;">
        <table>
          <thead>
            <tr>
              <th>Yodgorlik</th><th>Tuproq boniteti</th><th>O'rtacha Havo T</th><th>His qilinadigan T</th>
              <th>Qish Min .. Yoz Max</th><th>Yillik Yog'in</th><th>Daryo Oqimi</th><th>Dominant Ekin</th>
            </tr>
          </thead>
          <tbody id="cmpTableBody"></tbody>
        </table>
      </div>
    </div>
  </div>
</div>"""

if "compareCheckboxes" not in code:
    code = code.replace("  </div>\n</div>\n\n<script>", "  </div>\n" + compare_ui + "\n\n<script>")

# 3. JS funksiyasini qo'shish
compare_js = """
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
    let d = "";
    arr.forEach((val, i) => {
      const x = padL + i * xStep, y = yScale(val);
      d += (i === 0 ? "M" : "L") + x.toFixed(1) + "," + y.toFixed(1) + " ";
      paths += `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="2.7" fill="${c}"><title>${n} (${years[i]} CE): ${val}</title></circle>`;
    });
    paths += `<path d="${d}" fill="none" stroke="${c}" stroke-width="2"/>`;
    const lx = padL + (idx % 3) * 138;
    const ly = idx < 3 ? 10 : 21;
    legends += `<rect x="${lx}" y="${ly-5}" width="8" height="4" fill="${c}"/><text x="${lx+11}" y="${ly}" font-size="9.5" fill="#1e293b">${n.split(" ")[0]}</text>`;
  });

  const labelEvery = Math.max(1, Math.ceil(years.length / 7));
  years.forEach((yr, i) => {
    if (i % labelEvery === 0 || i === years.length - 1) {
      const x = padL + i * xStep;
      xLabels += `<text x="${x.toFixed(1)}" y="${h - 7}" font-size="9.5" fill="#475569" text-anchor="middle">${yr}</text>`;
    }
  });

  svg.innerHTML = `
    <line x1="${padL}" y1="${padT}" x2="${padL}" y2="${h-padB}" stroke="#cbd5e1"/>
    <line x1="${padL}" y1="${h-padB}" x2="${w-padR}" y2="${h-padB}" stroke="#cbd5e1"/>
    <text x="5" y="${padT+6}" font-size="10" fill="#64748b">${maxV.toFixed(1)}</text>
    <text x="5" y="${h-padB}" font-size="10" fill="#64748b">${minV.toFixed(1)}</text>
    ${paths}${legends}${xLabels}
  `;
}

async function runCompare() {
  const checked = Array.from(document.querySelectorAll("#compareCheckboxes input:checked")).map(cb => cb.value);
  if (checked.length < 2) { alert("Kamida 2 ta yodgorlikni tanlang."); return; }
  const btn = document.getElementById("cmpBtn");
  btn.disabled = true; btn.innerText = "Solishtirilmoqda...";
  const q = new URLSearchParams({
    sites: checked.join(","),
    start: document.getElementById("start").value,
    end: document.getElementById("end").value,
    step: document.getElementById("step").value
  });
  try {
    const resp = await fetch("/api/compare?" + q.toString());
    const data = await resp.json();
    document.getElementById("compareResultArea").style.display = "block";
    document.getElementById("cmpTitle").innerText = `${data.summary.length} ta Yodgorlik Qiyosiy Natijasi (${data.start}–${data.end} CE)`;
    document.getElementById("cmpDownloads").innerHTML = `
      <a class="btn-sec" style="background:#059669;" href="/download?file=${encodeURIComponent(data.csv)}">Qiyosiy CSV</a>
      <a class="btn-sec" style="background:#7c3aed;" href="/download?file=${encodeURIComponent(data.html)}" target="_blank">Qiyosiy HTML</a>
    `;
    document.getElementById("cmpTableBody").innerHTML = data.summary.map(r => `
      <tr>
        <td><b>${r.name}</b><br><small style="color:#64748b">${r.lat}°N, ${r.lon}°E</small></td>
        <td><b>${r.soil_score}</b> / 100</td>
        <td style="background:#fef2f2;"><b>${r.avg_T_C} °C</b></td>
        <td>${r.avg_Feels_C} °C</td>
        <td style="background:#eff6ff;">${r.qish_min_C}°C .. ${r.yoz_max_C}°C</td>
        <td style="background:#ecfdf5;"><b>${r.avg_P_mm} mm</b></td>
        <td>${r.avg_River_Q} m³/s</td>
        <td><b>${r.best_crop}</b></td>
      </tr>
    `).join("");
    drawMultiSeries("cmpTempSvg", data.series, "T");
    drawMultiSeries("cmpPrecipSvg", data.series, "P");
  } catch (e) {
    alert("Xatolik: " + e);
  } finally {
    btn.disabled = false; btn.innerText = "Tanlangan Yodgorliklarni Solishtirish";
  }
}
"""

if "async function runCompare()" not in code:
    code = code.replace("window.onload = () => runAll();", compare_js + "\nwindow.onload = () => runAll();")

# 4. Backend endpoint /api/compare qo'shish
compare_endpoint = """        elif parsed.path == "/api/compare":
            qs = urllib.parse.parse_qs(parsed.query)
            keys = qs.get("sites", ["axsikent,qanqa,chilhujra,afrosiyob,poykent"])[0].split(",")
            s_ce = int(qs.get("start", [300])[0])
            e_ce = int(qs.get("end", [400])[0])
            step = max(1, int(qs.get("step", [10])[0]))
            out_html, out_csv, summary, series = run_multi_site_comparison(keys, s_ce, e_ce, step)
            payload = json.dumps({
                "start": s_ce, "end": e_ce,
                "html": out_html, "csv": out_csv,
                "summary": summary, "series": series
            }, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(payload)
"""

if 'parsed.path == "/api/compare"' not in code:
    code = code.replace('        elif parsed.path == "/download":', compare_endpoint + '        elif parsed.path == "/download":')

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)

print("app_web.py ga Vohalararo Qiyosiy Tahlil bo'limi qo'shildi!")

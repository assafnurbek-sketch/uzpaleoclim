with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

pdf_btn = '<button type="button" onclick="exportAllResultsPdf()" style="width:auto; background:#be123c; padding:9px 16px;" data-t="btn_exp_pdf">PDF Qilib Eksport Qilish</button>'
target_btn = '<button type="button" onclick="downloadFullSessionJson()"'
if target_btn in code and "exportAllResultsPdf()" not in code:
    code = code.replace(target_btn, pdf_btn + "\n      " + target_btn, 1)

pdf_js = """
function exportAllResultsPdf() {
  const isEn = currentLang === "en";
  const hasSite = !!(lastAnalysisData && lastAnalysisData.ml_records && lastAnalysisData.ml_records.length);
  const hasCmp = !!(lastCompareData && lastCompareData.summary && lastCompareData.summary.length);
  const botHtml = document.getElementById("botOutputBox")?.innerHTML || "";
  const anomHtml = document.getElementById("anomalyListBox")?.innerHTML || "";

  if (!hasSite && !hasCmp) {
    alert(isEn ? "Run site analysis or comparison first before exporting PDF." : "PDF eksport qilishdan oldin kamida bitta tahlil yoki solishtirishni bajaring.");
    return;
  }

  let siteSection = "";
  if (hasSite) {
    const ml = lastAnalysisData.ml_records;
    const avgT = (ml.reduce((a, b) => a + b.Ensemble_T_C, 0) / ml.length).toFixed(2);
    const avgP = (ml.reduce((a, b) => a + b.Ensemble_P_mm, 0) / ml.length).toFixed(1);
    const avgQ = (ml.reduce((a, b) => a + b.River_Q_m3s, 0) / ml.length).toFixed(1);
    const rowsHtml = ml.slice(0, 25).map(r => `
      <tr>
        <td>${r.year_CE} CE</td>
        <td>${r.Ensemble_T_C.toFixed(2)} ±${r.Uncertainty_C.toFixed(2)}°C</td>
        <td>${r.Ensemble_Feels_C.toFixed(2)}°C</td>
        <td>${r.Ensemble_P_mm.toFixed(1)} mm</td>
        <td>${r.River_Q_m3s.toFixed(1)} m³/s</td>
        <td>${translateCrop(r.Best_Crop)}</td>
      </tr>
    `).join("");

    siteSection = `
      <h2>1. ${translateSiteName(lastAnalysisData.label)} (${lastAnalysisData.start}–${lastAnalysisData.end} CE)</h2>
      <p><b>${isEn ? "Coordinates:" : "Koordinatalar:"}</b> ${lastAnalysisData.lat}°N, ${lastAnalysisData.lon}°E |
      <b>${isEn ? "Soil Score:" : "Tuproq boniteti:"}</b> ${lastAnalysisData.soil_score}/100 |
      <b>${isEn ? "Mean T / Precip / Q:" : "O‘rtacha T / Yog‘in / Q:"}</b> ${avgT}°C | ${avgP} mm | ${avgQ} m³/s</p>
      <table>
        <thead>
          <tr><th>CE</th><th>Ensemble T (±σ)</th><th>Feels-Like</th><th>Precip</th><th>River Q</th><th>Crop</th></tr>
        </thead>
        <tbody>${rowsHtml}</tbody>
      </table>
    `;
  }

  let cmpSection = "";
  if (hasCmp) {
    const cmpRows = lastCompareData.summary.map(r => `
      <tr>
        <td>${translateSiteName(r.name)}</td>
        <td>${r.soil_score}/100</td>
        <td>${r.avg_T_C}°C</td>
        <td>${r.qish_min_C}° / ${r.qish_mean_C}°</td>
        <td>${r.yoz_mean_C}° / ${r.yoz_max_C}°</td>
        <td>${r.avg_P_mm} mm</td>
        <td>${r.avg_River_Q} m³/s</td>
        <td>${translateCrop(r.best_crop)}</td>
      </tr>
    `).join("");
    cmpSection = `
      <h2>2. ${isEn ? "Cross-Oasis Comparison" : "Vohalararo Qiyosiy Tahlil"} (${lastCompareData.start}–${lastCompareData.end} CE)</h2>
      <table>
        <thead>
          <tr><th>Site</th><th>Soil</th><th>Mean T</th><th>Winter (Min/Mean)</th><th>Summer (Mean/Max)</th><th>Precip</th><th>River Q</th><th>Best Crop</th></tr>
        </thead>
        <tbody>${cmpRows}</tbody>
      </table>
    `;
  }

  const extraSection = `
    <h2>3. ${isEn ? "Anomalies & Bot Analysis" : "Anomaliyalar va Bot Tahlili"}</h2>
    <div>${anomHtml}</div>
    <div style="margin-top:12px;">${botHtml}</div>
  `;

  const win = window.open("", "_blank");
  if (!win) {
    alert(isEn ? "Popup blocked. Allow pop-ups for localhost to export PDF." : "Brauzerda yangi oyna bloklangan. PDF uchun pop-upga ruxsat bering.");
    return;
  }

  win.document.write(`<!doctype html><html lang="${currentLang}"><head><meta charset="utf-8"><title>UzPaleoClim PDF Report</title>
<style>
  body { font-family: system-ui, -apple-system, sans-serif; color: #0f172a; margin: 24px; font-size: 12px; }
  h1 { font-size: 20px; margin: 0 0 6px 0; }
  h2 { font-size: 15px; margin: 20px 0 8px 0; border-bottom: 1px solid #cbd5e1; padding-bottom: 4px; }
  table { width: 100%; border-collapse: collapse; margin-top: 8px; }
  th, td { border: 1px solid #cbd5e1; padding: 6px 8px; text-align: center; }
  th { background: #f1f5f9; }
  .no-print { margin-bottom: 16px; }
  @media print { .no-print { display: none; } body { margin: 10px; } }
</style></head><body>
  <div class="no-print">
    <button onclick="window.print()" style="padding:8px 16px; font-weight:700; cursor:pointer;">${isEn ? "Save as PDF / Print" : "PDF Qilib Saqlash / Chop Etish"}</button>
  </div>
  <h1>UzPaleoClim — ${isEn ? "Analytical Report" : "Tahliliy Hisobot"}</h1>
  <div style="color:#64748b; margin-bottom:12px;">${new Date().toLocaleString()}</div>
  ${siteSection}
  ${cmpSection}
  ${extraSection}
</body></html>`);
  win.document.close();
  win.focus();
  setTimeout(() => { try { win.print(); } catch (e) {} }, 350);
}
"""

if "function exportAllResultsPdf()" not in code:
    code = code.replace("function downloadFullSessionJson()", pdf_js + "\nfunction downloadFullSessionJson()", 1)

code = code.replace(
    'btn_exp_json: "Barcha Natijalarni JSON Qilib Yuklash"',
    'btn_exp_pdf: "PDF Qilib Eksport Qilish",\n    btn_exp_json: "Barcha Natijalarni JSON Qilib Yuklash"'
)
code = code.replace(
    'btn_exp_json: "Download All Results as JSON"',
    'btn_exp_pdf: "Export as PDF",\n    btn_exp_json: "Download All Results as JSON"'
)

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)
print("OK: PDF eksport imkoniyati qo'shildi va server ishga tushdi!")

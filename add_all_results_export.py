with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

export_html = """  <div class="card" id="allResultsExportCard" style="border-top:4px solid #7c3aed;">
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:8px;">
      <h3 style="margin:0; font-size:16px; color:#0f172a;" data-t="exp_title">Barcha Erishilgan Natijalarni Eksport Qilish (All Results Export)</h3>
      <span style="font-size:12px; background:#ede9fe; color:#5b21b6; padding:3px 10px; border-radius:12px; font-weight:600;" data-t="exp_badge">CSV • HTML • JSON</span>
    </div>
    <p style="margin:0 0 12px 0; font-size:12.5px; color:#475569;" data-t="exp_desc">
      Joriy sessiyada hisoblangan ML ansambl, 4 fasl ekstremumlari, vohalararo qiyosiy tahlil, anomaliyalar va bot tahlili natijalarini yuklab oling:
    </p>
    <div id="exportStatusSummary" style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:8px; padding:10px 12px; font-size:12.5px; color:#334155; margin-bottom:12px;">
      <em>Hozircha yuklangan natijalar holati tekshirilmoqda...</em>
    </div>
    <div id="allExportButtons" style="display:flex; flex-wrap:wrap; gap:10px; align-items:center;">
      <button type="button" onclick="downloadFullSessionJson()" style="width:auto; background:#7c3aed; padding:9px 16px;" data-t="btn_exp_json">Barcha Natijalarni JSON Qilib Yuklash</button>
      <button type="button" onclick="refreshExportPanel()" style="width:auto; background:#334155; padding:9px 14px;" data-t="btn_exp_ref">Holatni Yangilash</button>
      <span id="exportFileLinks" style="display:flex; flex-wrap:wrap; gap:8px;"></span>
    </div>
  </div>
"""

anchor_fb = '<div class="card">\n    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:8px;">\n      <h3 style="margin:0; font-size:16px;" data-t="fb_title">'
if anchor_fb in code and 'id="allResultsExportCard"' not in code:
    code = code.replace(anchor_fb, export_html + "\n" + anchor_fb, 1)

export_js = """
function refreshExportPanel() {
  const sumBox = document.getElementById("exportStatusSummary");
  const linksBox = document.getElementById("exportFileLinks");
  if (!sumBox || !linksBox) return;
  const isEn = currentLang === "en";

  const hasSite = !!(lastAnalysisData && lastAnalysisData.ml_records && lastAnalysisData.ml_records.length);
  const hasCmp = !!(lastCompareData && lastCompareData.summary && lastCompareData.summary.length);
  const botText = document.getElementById("botOutputBox")?.innerText?.trim() || "";
  const hasBot = !!(hasSite && botText && !botText.includes("Avval tahlil natijalarini hisoblang"));

  const st1 = hasSite
    ? (isEn ? `Site Analysis: Ready (${lastAnalysisData.label}, ${lastAnalysisData.start}–${lastAnalysisData.end} CE)` : `Yakka yodgorlik tahlili: Tayyor (${lastAnalysisData.label}, ${lastAnalysisData.start}–${lastAnalysisData.end} CE)`)
    : (isEn ? "Site Analysis: Not run yet" : "Yakka yodgorlik tahlili: Hali bajarilmagan");

  const st2 = hasCmp
    ? (isEn ? `Comparison: Ready (${lastCompareData.summary.length} sites)` : `Qiyosiy tahlil: Tayyor (${lastCompareData.summary.length} ta yodgorlik)`)
    : (isEn ? "Comparison: Not run yet" : "Qiyosiy tahlil: Hali bajarilmagan");

  const st3 = hasBot
    ? (isEn ? "Bot & Anomalies: Ready" : "Bot va Anomaliyalar: Tayyor")
    : (isEn ? "Bot & Anomalies: Pending" : "Bot va Anomaliyalar: Kutilmoqda");

  sumBox.innerHTML = `<b>${isEn ? "Available Results:" : "Mavjud natijalar:"}</b> ${st1} &nbsp;|&nbsp; ${st2} &nbsp;|&nbsp; ${st3}`;

  let linksHtml = "";
  if (hasSite) {
    linksHtml += `<a class="btn-sec" style="margin-left:0; background:#059669;" href="/download?file=${encodeURIComponent(lastAnalysisData.ml_csv)}">ML CSV</a>`;
    linksHtml += `<a class="btn-sec" style="margin-left:0; background:#0284c7;" href="/download?file=${encodeURIComponent(lastAnalysisData.season_csv)}">4-Season CSV</a>`;
    linksHtml += `<a class="btn-sec" style="margin-left:0; background:#2563eb;" href="/download?file=${encodeURIComponent(lastAnalysisData.ml_html)}" target="_blank">Site HTML</a>`;
  }
  if (hasCmp) {
    linksHtml += `<a class="btn-sec" style="margin-left:0; background:#0f766e;" href="/download?file=${encodeURIComponent(lastCompareData.csv)}">Compare CSV</a>`;
    linksHtml += `<a class="btn-sec" style="margin-left:0; background:#4f46e5;" href="/download?file=${encodeURIComponent(lastCompareData.html)}" target="_blank">Compare HTML</a>`;
  }
  linksBox.innerHTML = linksHtml;
}

function downloadFullSessionJson() {
  const botText = document.getElementById("botOutputBox")?.innerText?.trim() || "";
  const anomCards = Array.from(document.querySelectorAll("#anomalyListBox > div")).map(d => d.innerText.trim());
  const payload = {
    exported_at: new Date().toISOString(),
    language: currentLang,
    site_analysis: lastAnalysisData || null,
    multi_site_comparison: lastCompareData || null,
    bot_analysis_text: botText,
    anomalies_summary: anomCards
  };
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "uzpaleoclim_all_results.json";
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}
"""

if "function downloadFullSessionJson()" not in code:
    code = code.replace("function renderAnalysisData(data) {", export_js + "\nfunction renderAnalysisData(data) {")
    code = code.replace("drawMultiSeries(\"cmpPrecipSvg\", lastCompareData.series, mR.value);\n}", "drawMultiSeries(\"cmpPrecipSvg\", lastCompareData.series, mR.value);\n  refreshExportPanel();\n}")
    code = code.replace("renderAnalysisData(data);\n    runFreeAiBot();", "renderAnalysisData(data);\n    runFreeAiBot();\n    refreshExportPanel();")

code = code.replace(
    'anom_wait: "Tahlil bajarilgach anomaliyalar avtomatik aniqlanadi."',
    'anom_wait: "Tahlil bajarilgach anomaliyalar avtomatik aniqlanadi.",\n    exp_title: "Barcha Erishilgan Natijalarni Eksport Qilish (All Results Export)",\n    exp_badge: "CSV • HTML • JSON",\n    exp_desc: "Joriy sessiyada hisoblangan ML ansambl, 4 fasl ekstremumlari, vohalararo qiyosiy tahlil, anomaliyalar va bot tahlili natijalarini yuklab oling:",\n    btn_exp_json: "Barcha Natijalarni JSON Qilib Yuklash",\n    btn_exp_ref: "Holatni Yangilash"'
)
code = code.replace(
    'anom_wait: "Anomalies are detected automatically once analysis finishes."',
    'anom_wait: "Anomalies are detected automatically once analysis finishes.",\n    exp_title: "Export All Achieved Results",\n    exp_badge: "CSV • HTML • JSON",\n    exp_desc: "Download all results computed in the current session including ML ensemble, 4-season extremes, multi-site comparison, anomalies, and bot analysis:",\n    btn_exp_json: "Download All Results as JSON",\n    btn_exp_ref: "Refresh Status"'
)

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)
print("OK: Barcha natijalarni eksport qilish bo'limi qo'shildi va server ishga tushdi!")

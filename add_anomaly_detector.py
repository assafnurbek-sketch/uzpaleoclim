with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

anom_html = """  <div class="card" id="anomalyDetectorCard" style="border-top:4px solid #dc2626;">
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:8px;">
      <h3 style="margin:0; font-size:16px; color:#0f172a;" data-t="anom_title">Alohida Iqlimiy va Gidrologik Anomaliyalar (Anomaly Detection)</h3>
      <span style="font-size:12px; background:#fee2e2; color:#991b1b; padding:3px 10px; border-radius:12px; font-weight:600;" data-t="anom_badge">Extremes &amp; Outliers</span>
    </div>
    <p style="margin:0 0 12px 0; font-size:12.5px; color:#475569;" data-t="anom_desc">
      Tanlangan yillar oralig‘ida kutilmagan sovuq qish, anomal issiq yoz, yog‘in yoki daryo oqimining keskin og‘ishi hamda ML noaniqligi yuqori bo‘lgan yillarni avtomatik ajratib ko‘rsatadi:
    </p>
    <div id="anomalyListBox" style="display:grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap:10px;">
      <div style="font-size:12.5px; color:#64748b; font-style:italic;" data-t="anom_wait">Tahlil bajarilgach anomaliyalar avtomatik aniqlanadi.</div>
    </div>
  </div>
"""

anchor_bot = '  <div class="card" id="aiArticleBotCard"'
if anchor_bot in code and 'id="anomalyDetectorCard"' not in code:
    code = code.replace(anchor_bot, anom_html + "\n" + anchor_bot, 1)

anom_js = """
function detectAndRenderAnomalies(data) {
  const box = document.getElementById("anomalyListBox");
  if (!box || !data || !data.ml_records || !data.ml_records.length) return;
  const ml = data.ml_records;
  const sn = data.season_records || [];
  const isEn = currentLang === "en";
  const anomalies = [];

  const mean = arr => arr.reduce((a, b) => a + b, 0) / Math.max(arr.length, 1);
  const std = (arr, m) => Math.sqrt(arr.reduce((a, b) => a + Math.pow(b - m, 2), 0) / Math.max(arr.length, 1));

  if (sn.length) {
    const wMins = sn.map(r => r.Qish_min);
    const wM = mean(wMins), wS = std(wMins, wM);
    const minWRow = sn.reduce((best, r) => r.Qish_min < best.Qish_min ? r : best, sn[0]);
    if (minWRow.Qish_min <= wM - 0.8 * wS || minWRow.Qish_min < -2.0) {
      anomalies.push({
        type: isEn ? "Unexpected Cold Winter" : "Kutilmagan Sovuq Qish",
        year: `${minWRow.year_CE} CE`,
        detail: isEn
          ? `Winter min reached ${minWRow.Qish_min}°C (season mean ${wM.toFixed(1)}°C).`
          : `Qish minimal harorati ${minWRow.Qish_min}°C ga tushgan (davr o‘rtachasi ${wM.toFixed(1)}°C).`,
        color: "#0284c7",
        bg: "#eff6ff"
      });
    }

    const yMaxs = sn.map(r => r.Yoz_max);
    const yM = mean(yMaxs), yS = std(yMaxs, yM);
    const maxYRow = sn.reduce((best, r) => r.Yoz_max > best.Yoz_max ? r : best, sn[0]);
    if (maxYRow.Yoz_max >= yM + 0.8 * yS || maxYRow.Yoz_max > 35.0) {
      anomalies.push({
        type: isEn ? "Extreme Hot Summer" : "Anomal Issiq Yoz",
        year: `${maxYRow.year_CE} CE`,
        detail: isEn
          ? `Summer max reached ${maxYRow.Yoz_max}°C (season mean ${yM.toFixed(1)}°C).`
          : `Yoz maksimal harorati ${maxYRow.Yoz_max}°C ga yetgan (davr o‘rtachasi ${yM.toFixed(1)}°C).`,
        color: "#dc2626",
        bg: "#fef2f2"
      });
    }
  }

  const ps = ml.map(r => r.Ensemble_P_mm);
  const pM = mean(ps), pS = std(ps, pM);
  const dryRow = ml.reduce((best, r) => r.Ensemble_P_mm < best.Ensemble_P_mm ? r : best, ml[0]);
  const wetRow = ml.reduce((best, r) => r.Ensemble_P_mm > best.Ensemble_P_mm ? r : best, ml[0]);

  if (pS > 0.2 && dryRow.Ensemble_P_mm <= pM - 0.9 * pS) {
    anomalies.push({
      type: isEn ? "Dry Precipitation Anomaly" : "Qurg‘oqchil Yog‘in Anomaliyasi",
      year: `${dryRow.year_CE} CE`,
      detail: isEn
        ? `Precipitation dropped to ${dryRow.Ensemble_P_mm.toFixed(1)} mm vs ${pM.toFixed(1)} mm mean.`
        : `Yog‘ingarchilik ${dryRow.Ensemble_P_mm.toFixed(1)} mm gacha pasaygan (o‘rtacha ${pM.toFixed(1)} mm).`,
      color: "#d97706",
      bg: "#fffbeb"
    });
  }
  if (pS > 0.2 && wetRow.Ensemble_P_mm >= pM + 0.9 * pS) {
    anomalies.push({
      type: isEn ? "High Moisture Anomaly" : "Yuqori Namlik Anomaliyasi",
      year: `${wetRow.year_CE} CE`,
      detail: isEn
        ? `Precipitation rose to ${wetRow.Ensemble_P_mm.toFixed(1)} mm vs ${pM.toFixed(1)} mm mean.`
        : `Yog‘ingarchilik ${wetRow.Ensemble_P_mm.toFixed(1)} mm gacha ko‘tarilgan (o‘rtacha ${pM.toFixed(1)} mm).`,
      color: "#2563eb",
      bg: "#eff6ff"
    });
  }

  const qs = ml.map(r => r.River_Q_m3s);
  const qM = mean(qs), qS = std(qs, qM);
  const lowQRow = ml.reduce((best, r) => r.River_Q_m3s < best.River_Q_m3s ? r : best, ml[0]);
  if (qS > 0.5 && lowQRow.River_Q_m3s <= qM - 0.9 * qS) {
    anomalies.push({
      type: isEn ? "Low River Discharge" : "Daryo Oqimining Keskin Kamayishi",
      year: `${lowQRow.year_CE} CE`,
      detail: isEn
        ? `River flow fell to ${lowQRow.River_Q_m3s.toFixed(1)} m³/s vs ${qM.toFixed(1)} m³/s mean.`
        : `Daryo oqimi ${lowQRow.River_Q_m3s.toFixed(1)} m³/s gacha kamaygan (o‘rtacha ${qM.toFixed(1)} m³/s).`,
      color: "#7c3aed",
      bg: "#f5f3ff"
    });
  }

  const uncRow = ml.reduce((best, r) => r.Uncertainty_C > best.Uncertainty_C ? r : best, ml[0]);
  if (uncRow.Uncertainty_C > 0.35) {
    anomalies.push({
      type: isEn ? "High ML Spread (±σ)" : "ML Ansamblda Yuqori Noaniqlik (±σ)",
      year: `${uncRow.year_CE} CE`,
      detail: isEn
        ? `Ensemble spread reached ±${uncRow.Uncertainty_C.toFixed(2)}°C (proxy/forcing shift).`
        : `Model tafovuti ±${uncRow.Uncertainty_C.toFixed(2)}°C ga yetgan (proksi/forse o‘zgarishi).`,
      color: "#0f766e",
      bg: "#f0fdfa"
    });
  }

  if (!anomalies.length) {
    box.innerHTML = `<div style="font-size:13px; color:#334155;">${isEn ? "No sharp anomalies exceeded thresholds in this period." : "Ushbu davrda keskin chegaradan chiqqan anomaliya aniqlanmadi."}</div>`;
    return;
  }

  box.innerHTML = anomalies.map(a => `
    <div style="background:${a.bg}; border:1px solid #e2e8f0; border-left:4px solid ${a.color}; border-radius:10px; padding:11px 13px;">
      <div style="display:flex; justify-content:space-between; align-items:center; gap:6px; margin-bottom:4px;">
        <b style="font-size:13px; color:#0f172a;">${a.type}</b>
        <span style="font-size:11.5px; font-weight:700; color:${a.color}; background:#fff; padding:2px 8px; border-radius:8px; border:1px solid #e2e8f0;">${a.year}</span>
      </div>
      <div style="font-size:12.5px; color:#334155; line-height:1.45;">${a.detail}</div>
    </div>
  `).join("");
}
"""

if "function detectAndRenderAnomalies(" not in code:
    code = code.replace("function renderAnalysisData(data) {", anom_js + "\nfunction renderAnalysisData(data) {")
    code = code.replace("lastAnalysisData = data;", "lastAnalysisData = data;\n  detectAndRenderAnomalies(data);")

code = code.replace(
    'anom_wait: "Tahlil bajarilgach anomaliyalar avtomatik aniqlanadi."',
    'anom_wait: "Tahlil bajarilgach anomaliyalar avtomatik aniqlanadi.",\n    anom_title: "Alohida Iqlimiy va Gidrologik Anomaliyalar (Anomaly Detection)",\n    anom_badge: "Extremes & Outliers",\n    anom_desc: "Tanlangan yillar oralig‘ida kutilmagan sovuq qish, anomal issiq yoz, yog‘in yoki daryo oqimining keskin og‘ishi hamda ML noaniqligi yuqori bo‘lgan yillarni avtomatik ajratib ko‘rsatadi:"'
)
code = code.replace(
    'anom_wait: "Anomalies are detected automatically once analysis finishes."',
    'anom_wait: "Anomalies are detected automatically once analysis finishes.",\n    anom_title: "Distinct Climatic & Hydrological Anomalies",\n    anom_badge: "Extremes & Outliers",\n    anom_desc: "Automatically highlights years with unexpected cold winters, extreme hot summers, sharp precipitation or river discharge shifts, and high ML spread:"'
)

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)
print("OK: Alohida anomaliyalarni ajratib ko'rsatadigan tizim qo'shildi!")

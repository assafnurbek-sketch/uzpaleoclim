with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

start_fn = code.find("function detectAndRenderAnomalies(data)")
end_fn = code.find("function renderAnalysisData(data)")

new_anom_fn = """function detectAndRenderAnomalies(data) {
  const box = document.getElementById("anomalyListBox");
  if (!box || !data || !data.ml_records || !data.ml_records.length) return;
  const ml = data.ml_records;
  const sn = data.season_records || [];
  const isEn = currentLang === "en";
  const anomalies = [];

  const mean = arr => arr.reduce((a, b) => a + b, 0) / Math.max(arr.length, 1);
  const std = (arr, m) => Math.sqrt(arr.reduce((a, b) => a + Math.pow(b - m, 2), 0) / Math.max(arr.length, 1));
  const findMlByYear = yr => ml.find(r => r.year_CE === yr) || ml[0];

  if (sn.length) {
    const wMins = sn.map(r => r.Qish_min);
    const wM = mean(wMins), wS = std(wMins, wM);
    const minWRow = sn.reduce((best, r) => r.Qish_min < best.Qish_min ? r : best, sn[0]);
    if (minWRow.Qish_min <= wM - 0.8 * wS || minWRow.Qish_min < -2.0) {
      const mRow = findMlByYear(minWRow.year_CE);
      anomalies.push({
        type: isEn ? "Unexpected Cold Winter" : "Kutilmagan Sovuq Qish",
        year: `${minWRow.year_CE} CE`,
        detail: isEn
          ? `Winter min reached ${minWRow.Qish_min}°C (season mean ${wM.toFixed(1)}°C).`
          : `Qish minimal harorati ${minWRow.Qish_min}°C ga tushgan (davr o‘rtachasi ${wM.toFixed(1)}°C).`,
        reason: isEn
          ? `Likely driven by cold air advection / cooling signal (ensemble mean T ${mRow.Ensemble_T_C.toFixed(2)}°C, spread ±${mRow.Uncertainty_C.toFixed(2)}°C).`
          : `Sovuq havo massalari kirib kelishi yoki termik proksi pasayishi bilan bog‘liq (shu yil ansambl T: ${mRow.Ensemble_T_C.toFixed(2)}°C, ±${mRow.Uncertainty_C.toFixed(2)}°C).`,
        color: "#0284c7",
        bg: "#eff6ff"
      });
    }

    const yMaxs = sn.map(r => r.Yoz_max);
    const yM = mean(yMaxs), yS = std(yMaxs, yM);
    const maxYRow = sn.reduce((best, r) => r.Yoz_max > best.Yoz_max ? r : best, sn[0]);
    if (maxYRow.Yoz_max >= yM + 0.8 * yS || maxYRow.Yoz_max > 35.0) {
      const mRow = findMlByYear(maxYRow.year_CE);
      anomalies.push({
        type: isEn ? "Extreme Hot Summer" : "Anomal Issiq Yoz",
        year: `${maxYRow.year_CE} CE`,
        detail: isEn
          ? `Summer max reached ${maxYRow.Yoz_max}°C (season mean ${yM.toFixed(1)}°C).`
          : `Yoz maksimal harorati ${maxYRow.Yoz_max}°C ga yetgan (davr o‘rtachasi ${yM.toFixed(1)}°C).`,
        reason: isEn
          ? `Associated with warm thermal regime and summer heat buildup (feels-like ${mRow.Ensemble_Feels_C.toFixed(2)}°C, precip ${mRow.Ensemble_P_mm.toFixed(1)} mm).`
          : `Yozgi radiatsion isish va nisbatan quruqroq sharoit bilan bog‘liq (his qilinadigan T: ${mRow.Ensemble_Feels_C.toFixed(2)}°C, yog‘in: ${mRow.Ensemble_P_mm.toFixed(1)} mm).`,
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
      reason: isEn
        ? `Reflects weaker moisture transport / drier speleothem-proxy signal and river flow of ${dryRow.River_Q_m3s.toFixed(1)} m³/s.`
        : `Namlik oqimining zaiflashuvi / quruqroq proksi signali bilan bog‘liq; shu yil daryo oqimi ${dryRow.River_Q_m3s.toFixed(1)} m³/s bo‘lgan.`,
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
      reason: isEn
        ? `Reflects stronger westerly moisture inflow / wetter proxy anomaly and river flow of ${wetRow.River_Q_m3s.toFixed(1)} m³/s.`
        : `Nam havo oqimining kuchayishi / namroq proksi signali bilan bog‘liq; shu yil daryo oqimi ${wetRow.River_Q_m3s.toFixed(1)} m³/s bo‘lgan.`,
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
      reason: isEn
        ? `Driven by lower basin precipitation (${lowQRow.Ensemble_P_mm.toFixed(1)} mm) and reduced upstream runoff.`
        : `Havzadagi kamroq yog‘ingarchilik (${lowQRow.Ensemble_P_mm.toFixed(1)} mm) va yuqori oqim suvining kamayishi bilan bog‘liq.`,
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
        ? `Ensemble spread reached ±${uncRow.Uncertainty_C.toFixed(2)}°C (RF/GBR/GPR dispersion).`
        : `Model tafovuti ±${uncRow.Uncertainty_C.toFixed(2)}°C ga yetgan (RF, GBR va GPR algoritmlari farqi).`,
      reason: isEn
        ? `Caused by stronger proxy/forcing variability in this year, increasing divergence among the Top-3 ML models.`
        : `Shu yildagi proksi yoki tashqi forse (quyosh/vulqon/namlik) signallarining keskin o‘zgarishi modellarda tafovutni oshirgan.`,
      color: "#0f766e",
      bg: "#f0fdfa"
    });
  }

  if (!anomalies.length) {
    box.innerHTML = `<div style="font-size:13px; color:#334155;">${isEn ? "No sharp anomalies exceeded thresholds in this period." : "Ushbu davrda keskin chegaradan chiqqan anomaliya aniqlanmadi."}</div>`;
    return;
  }

  const reasonLbl = isEn ? "Cause:" : "Sababi:";
  box.innerHTML = anomalies.map(a => `
    <div style="background:${a.bg}; border:1px solid #e2e8f0; border-left:4px solid ${a.color}; border-radius:10px; padding:11px 13px; display:flex; flex-direction:column; justify-content:space-between; gap:6px;">
      <div>
        <div style="display:flex; justify-content:space-between; align-items:center; gap:6px; margin-bottom:4px;">
          <b style="font-size:13px; color:#0f172a;">${a.type}</b>
          <span style="font-size:11.5px; font-weight:700; color:${a.color}; background:#fff; padding:2px 8px; border-radius:8px; border:1px solid #e2e8f0;">${a.year}</span>
        </div>
        <div style="font-size:12.5px; color:#334155; line-height:1.45;">${a.detail}</div>
      </div>
      <div style="font-size:12px; color:#1e293b; background:rgba(255,255,255,.75); padding:7px 9px; border-radius:7px; border:1px dashed #cbd5e1; line-height:1.4;">
        <b>${reasonLbl}</b> ${a.reason}
      </div>
    </div>
  `).join("");
}

"""

if start_fn != -1 and end_fn != -1:
    code = code[:start_fn] + new_anom_fn + code[end_fn:]

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)
print("OK: Anomaliya kartochkalariga sabab izohlari qo'shildi!")

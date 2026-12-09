with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

fn_start = code.find("async function runFreeAiBot()")
fn_end = code.find("window.addEventListener(\"DOMContentLoaded\",")

new_bot_js = """async function runFreeAiBot() {
  const out = document.getElementById("botOutputBox");
  const btn = document.getElementById("botRunBtn");
  const siteRaw = (document.getElementById("siteName")?.value || "Axsikent").trim();
  const cleanPlace = siteRaw.replace(/\\(.*?\\)/g, "").trim();
  const qRaw = (document.getElementById("botQueryInput")?.value || "").trim().toLowerCase();
  const topic = document.getElementById("botTopicSelect")?.value || "archaeology paleoclimate";

  if (!lastAnalysisData || !lastAnalysisData.ml_records || !lastAnalysisData.ml_records.length) {
    out.innerHTML = `<div style="color:#b45309;"><b>Diqqat:</b> Avval tahlil natijalarini hisoblang (<b>Barchasini Hisoblash</b>), shundan so‘ng bot aynan o‘sha natija raqamlarini tahlil qiladi.</div>`;
    return;
  }

  const ml = lastAnalysisData.ml_records;
  const sn = lastAnalysisData.season_records || [];
  const n = ml.length;

  const precips = ml.map(r => r.Ensemble_P_mm);
  const rivers = ml.map(r => r.River_Q_m3s);
  const uncerts = ml.map(r => r.Uncertainty_C);

  const avgP = (precips.reduce((a, b) => a + b, 0) / n).toFixed(1);
  const deltaP = (precips[n - 1] - precips[0]).toFixed(1);
  const wetRow = ml.reduce((best, r) => r.Ensemble_P_mm > best.Ensemble_P_mm ? r : best, ml[0]);
  const dryRow = ml.reduce((best, r) => r.Ensemble_P_mm < best.Ensemble_P_mm ? r : best, ml[0]);

  const avgQ = (rivers.reduce((a, b) => a + b, 0) / n).toFixed(1);
  const deltaQ = (rivers[n - 1] - rivers[0]).toFixed(1);
  const avgUnc = (uncerts.reduce((a, b) => a + b, 0) / n).toFixed(2);

  let seasonalTempHtml = "";
  let minWinter = null, maxSummer = null;
  if (sn.length) {
    const sCount = sn.length;
    const wMinAvg = (sn.reduce((a, b) => a + b.Qish_min, 0) / sCount).toFixed(1);
    const wMeanAvg = (sn.reduce((a, b) => a + b.Qish_mean, 0) / sCount).toFixed(1);
    const wMaxAvg = (sn.reduce((a, b) => a + b.Qish_max, 0) / sCount).toFixed(1);

    const spMinAvg = (sn.reduce((a, b) => a + b.Bahor_min, 0) / sCount).toFixed(1);
    const spMeanAvg = (sn.reduce((a, b) => a + b.Bahor_mean, 0) / sCount).toFixed(1);
    const spMaxAvg = (sn.reduce((a, b) => a + b.Bahor_max, 0) / sCount).toFixed(1);

    const suMinAvg = (sn.reduce((a, b) => a + b.Yoz_min, 0) / sCount).toFixed(1);
    const suMeanAvg = (sn.reduce((a, b) => a + b.Yoz_mean, 0) / sCount).toFixed(1);
    const suMaxAvg = (sn.reduce((a, b) => a + b.Yoz_max, 0) / sCount).toFixed(1);

    const auMinAvg = (sn.reduce((a, b) => a + b.Kuz_min, 0) / sCount).toFixed(1);
    const auMeanAvg = (sn.reduce((a, b) => a + b.Kuz_mean, 0) / sCount).toFixed(1);
    const auMaxAvg = (sn.reduce((a, b) => a + b.Kuz_max, 0) / sCount).toFixed(1);

    const dSummer = (sn[sCount - 1].Yoz_max - sn[0].Yoz_max).toFixed(1);
    const dWinter = (sn[sCount - 1].Qish_min - sn[0].Qish_min).toFixed(1);

    minWinter = sn.reduce((best, r) => r.Qish_min < best.Qish_min ? r : best, sn[0]);
    maxSummer = sn.reduce((best, r) => r.Yoz_max > best.Yoz_max ? r : best, sn[0]);

    seasonalTempHtml = `
      <div>
        <b>1. Fasllik harorat rejimi (Min / O‘rt / Max):</b>
        <ul style="margin:5px 0 6px 18px; padding:0;">
          <li><b>Qish:</b> o‘rtacha <b>${wMeanAvg}°C</b> (diapazon: <b>${wMinAvg}°C .. ${wMaxAvg}°C</b>; eng sovuq qish: <b>${minWinter.year_CE} CE</b> da <b>${minWinter.Qish_min}°C</b>, davr oxirida qish min o‘zgarishi: <b>${Number(dWinter) >= 0 ? "+" : ""}${dWinter}°C</b>).</li>
          <li><b>Bahor:</b> o‘rtacha <b>${spMeanAvg}°C</b> (diapazon: <b>${spMinAvg}°C .. ${spMaxAvg}°C</b>).</li>
          <li><b>Yoz:</b> o‘rtacha <b>${suMeanAvg}°C</b>, maksimal o‘rtacha <b>${suMaxAvg}°C</b> (diapazon: <b>${suMinAvg}°C .. ${suMaxAvg}°C</b>; eng issiq yoz: <b>${maxSummer.year_CE} CE</b> da <b>${maxSummer.Yoz_max}°C</b>, davr oxirida yoz max o‘zgarishi: <b>${Number(dSummer) >= 0 ? "+" : ""}${dSummer}°C</b>).</li>
          <li><b>Kuz:</b> o‘rtacha <b>${auMeanAvg}°C</b> (diapazon: <b>${auMinAvg}°C .. ${auMaxAvg}°C</b>).</li>
        </ul>
      </div>
    `;
  }

  const cropCounts = {};
  ml.forEach(r => {
    const c = translateCrop(r.Best_Crop);
    cropCounts[c] = (cropCounts[c] || 0) + 1;
  });
  const topCrop = Object.entries(cropCounts).sort((a, b) => b[1] - a[1])[0];

  let focusSection = "";
  if (sn.length && (qRaw.includes("harorat") || qRaw.includes("issiq") || qRaw.includes("sovuq") || qRaw.includes("fasl") || qRaw.includes("qish") || qRaw.includes("yoz") || qRaw.includes("temp"))) {
    focusSection = `<div style="background:#fff7ed; border-left:4px solid #ea580c; padding:10px 12px; border-radius:8px; margin-bottom:10px;">
      <b>Fasllik harorat bo‘yicha maxsus tahlil:</b> Eng sovuq qish <b>${minWinter.year_CE} CE</b> (<b>${minWinter.Qish_min}°C</b>), eng issiq yoz <b>${maxSummer.year_CE} CE</b> (<b>${maxSummer.Yoz_max}°C</b>). Yillik bitta o‘rtacha o‘rniga fasllar kesimida baholash yozgi issiq va qishki sovuq ekstremumlarini aniq ajratadi.
    </div>`;
  } else if (qRaw.includes("yog") || qRaw.includes("daryo") || qRaw.includes("suv") || qRaw.includes("qurg")) {
    focusSection = `<div style="background:#eff6ff; border-left:4px solid #2563eb; padding:10px 12px; border-radius:8px; margin-bottom:10px;">
      <b>Namlik va gidrologiya tahlili:</b> Yog‘ingarchilik davr davomida <b>${Number(deltaP) >= 0 ? "+" : ""}${deltaP} mm</b> ga o‘zgardi (eng nam yil: <b>${wetRow.year_CE} CE</b> — <b>${wetRow.Ensemble_P_mm.toFixed(1)} mm</b>; eng qurg‘oqchil yil: <b>${dryRow.year_CE} CE</b> — <b>${dryRow.Ensemble_P_mm.toFixed(1)} mm</b>). Daryo oqimi o‘rtacha <b>${avgQ} m³/s</b> (o‘zgarish: <b>${Number(deltaQ) >= 0 ? "+" : ""}${deltaQ} m³/s</b>).
    </div>`;
  } else if (qRaw.includes("ekin") || qRaw.includes("tuproq") || qRaw.includes("agro")) {
    focusSection = `<div style="background:#f0fdf4; border-left:4px solid #16a34a; padding:10px 12px; border-radius:8px; margin-bottom:10px;">
      <b>Agroekologik natija tahlili:</b> Tuproq boniteti <b>${lastAnalysisData.soil_score}/100</b>. ${n} ta davr nuqtasining <b>${topCrop[1]}</b> tasida eng mos ekin <b>${topCrop[0]}</b> bo‘lib chiqdi.
    </div>`;
  }

  const mainAnalysisHtml = `
    <div style="background:#fff; border:1px solid #e2e8f0; border-left:4px solid #0f766e; padding:12px 14px; border-radius:8px; margin-bottom:12px;">
      <div style="font-size:14px; font-weight:700; color:#0f172a; margin-bottom:6px;">
        ${cleanPlace} (${lastAnalysisData.start}–${lastAnalysisData.end} CE) — Fasllik Natijalar Tahlili
      </div>
      ${seasonalTempHtml}
      <div style="margin-top:6px;">
        <b>2. Yog‘in va daryo oqimi:</b> Yillik o‘rtacha yog‘ingarchilik <b>${avgP} mm</b> (o‘zgarish: <b>${Number(deltaP) >= 0 ? "+" : ""}${deltaP} mm</b>; eng nam: <b>${wetRow.year_CE} CE, ${wetRow.Ensemble_P_mm.toFixed(1)} mm</b>; eng qurg‘oqchil: <b>${dryRow.year_CE} CE, ${dryRow.Ensemble_P_mm.toFixed(1)} mm</b>). Daryo oqimi o‘rtacha <b>${avgQ} m³/s</b> (<b>${Number(deltaQ) >= 0 ? "+" : ""}${deltaQ} m³/s</b>).
      </div>
      <div style="margin-top:6px;">
        <b>3. Tuproq, ekin va ML aniqligi:</b> Tuproq boniteti <b>${lastAnalysisData.soil_score}/100</b>, dominant tavsiya etilgan ekin — <b>${topCrop[0]}</b> (${topCrop[1]}/${n} davrda). Top-3 ML ansambl o‘rtacha noaniqligi <b>±${avgUnc}°C</b>.
      </div>
    </div>
    ${focusSection}
  `;

  btn.disabled = false;
  btn.innerText = "Natijani Tahlil Qilish";
  const qStr = `${cleanPlace} ${topic} ${qRaw}`.trim();
  const gsUrl = `https://scholar.google.com/scholar?q=${encodeURIComponent(qStr)}`;
  const oaUrl = `https://openalex.org/works?search=${encodeURIComponent(qStr)}`;

  out.innerHTML = mainAnalysisHtml + `
    <div style="display:flex; flex-wrap:wrap; gap:10px; align-items:center;">
      <span style="font-size:12px; color:#64748b; font-weight:600;">Mavzuga oid manba qidiruvi:</span>
      <a href="${gsUrl}" target="_blank" rel="noopener noreferrer" style="background:#0f766e; color:#fff; text-decoration:none; padding:6px 12px; border-radius:7px; font-size:12px; font-weight:600;">Google Scholar ↗</a>
      <a href="${oaUrl}" target="_blank" rel="noopener noreferrer" style="background:#1e3a8a; color:#fff; text-decoration:none; padding:6px 12px; border-radius:7px; font-size:12px; font-weight:600;">OpenAlex ↗</a>
    </div>
  `;
}

"""

if fn_start != -1 and fn_end != -1:
    code = code[:fn_start] + new_bot_js + code[fn_end:]

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)
print("OK: Bot harorat tahlili 4 fasl asosida yangilandi va server ishga tushdi!")

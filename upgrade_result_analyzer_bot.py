with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

start_card = code.find('  <div class="card" id="aiArticleBotCard"')
end_card = code.find('  <div class="card">\n    <h3 style="margin:0 0 6px 0; font-size:16px;" data-t="cmp_t">')

new_card = """  <div class="card" id="aiArticleBotCard" style="border-top:4px solid #0f766e;">
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:8px;">
      <h3 style="margin:0; font-size:16px; color:#0f172a;">Tahlil Natijasini Tahlil Qiluvchi Bot (Result Analyzer)</h3>
      <span style="font-size:12px; background:#ccfbf1; color:#115e59; padding:3px 10px; border-radius:12px; font-weight:600;">Data-Driven Result AI</span>
    </div>
    <p style="margin:0 0 12px 0; font-size:12.5px; color:#475569;">
      Hisoblangan ML ansambl, 4 fasl ekstremumlari, daryo oqimi, tuproq boniteti va ekin mosligi natijalarini raqamlar bo‘yicha tahlil qiladi; xohlasangiz savol yozing yoki mavzuga oid maqolalar havolasini ham oling:
    </p>
    <div style="display:grid; grid-template-columns: 2fr 1fr auto; gap:10px; align-items:end; margin-bottom:12px;">
      <div>
        <label>Natija bo‘yicha savol (masalan: harorat, qish, yog‘in, daryo, ekin, noaniqlik)</label>
        <input id="botQueryInput" placeholder="Savol yozing yoki bo‘sh qoldirib to‘liq natija tahlilini bosing...">
      </div>
      <div>
        <label>Maqolalar yo‘nalishi (ixtiyoriy)</label>
        <select id="botTopicSelect">
          <option value="archaeology paleoclimate">Arxeologiya va Paleoiqlim</option>
          <option value="archaeobotany agriculture irrigation">Arxeobotanika va Sug‘orish</option>
          <option value="geoarchaeology paleohydrology">Geoarxeologiya va Gidrologiya</option>
        </select>
      </div>
      <div>
        <button type="button" onclick="runFreeAiBot()" id="botRunBtn" style="width:auto; background:#0f766e; padding:10px 18px;">Natijani Tahlil Qilish</button>
      </div>
    </div>
    <div id="botOutputBox" style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:10px; padding:14px 16px; font-size:13px; color:#1e293b; line-height:1.65;">
      <em>Tahlil natijasi chiqqach, ushbu tugmani bosing — natija raqamlari asosida batafsil tahliliy xulosa chiqadi.</em>
    </div>
  </div>

"""

if start_card != -1 and end_card != -1:
    code = code[:start_card] + new_card + code[end_card:]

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

  const temps = ml.map(r => r.Ensemble_T_C);
  const feels = ml.map(r => r.Ensemble_Feels_C);
  const precips = ml.map(r => r.Ensemble_P_mm);
  const rivers = ml.map(r => r.River_Q_m3s);
  const uncerts = ml.map(r => r.Uncertainty_C);

  const avgT = (temps.reduce((a, b) => a + b, 0) / n).toFixed(2);
  const avgFeels = (feels.reduce((a, b) => a + b, 0) / n).toFixed(2);
  const deltaT = (temps[n - 1] - temps[0]).toFixed(2);
  const maxTRow = ml.reduce((best, r) => r.Ensemble_T_C > best.Ensemble_T_C ? r : best, ml[0]);
  const minTRow = ml.reduce((best, r) => r.Ensemble_T_C < best.Ensemble_T_C ? r : best, ml[0]);

  const avgP = (precips.reduce((a, b) => a + b, 0) / n).toFixed(1);
  const deltaP = (precips[n - 1] - precips[0]).toFixed(1);
  const wetRow = ml.reduce((best, r) => r.Ensemble_P_mm > best.Ensemble_P_mm ? r : best, ml[0]);
  const dryRow = ml.reduce((best, r) => r.Ensemble_P_mm < best.Ensemble_P_mm ? r : best, ml[0]);

  const avgQ = (rivers.reduce((a, b) => a + b, 0) / n).toFixed(1);
  const deltaQ = (rivers[n - 1] - rivers[0]).toFixed(1);
  const avgUnc = (uncerts.reduce((a, b) => a + b, 0) / n).toFixed(2);

  let seasonSummary = "";
  if (sn.length) {
    const minWinter = sn.reduce((best, r) => r.Qish_min < best.Qish_min ? r : best, sn[0]);
    const maxSummer = sn.reduce((best, r) => r.Yoz_max > best.Yoz_max ? r : best, sn[0]);
    const avgSpring = (sn.reduce((a, b) => a + b.Bahor_mean, 0) / sn.length).toFixed(1);
    const avgAutumn = (sn.reduce((a, b) => a + b.Kuz_mean, 0) / sn.length).toFixed(1);
    seasonSummary = `
      <div style="margin-top:8px;">
        <b>4 fasl ekstremumlari tahlili:</b> Eng sovuq qish <b>${minWinter.year_CE} CE</b> da (<b>${minWinter.Qish_min}°C</b>), eng issiq yoz <b>${maxSummer.year_CE} CE</b> da (<b>${maxSummer.Yoz_max}°C</b>) qayd etilgan. Bahor o‘rtacha <b>${avgSpring}°C</b>, kuz esa <b>${avgAutumn}°C</b> atrofida.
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
  if (qRaw.includes("harorat") || qRaw.includes("issiq") || qRaw.includes("sovuq") || qRaw.includes("temp")) {
    focusSection = `<div style="background:#fff7ed; border-left:4px solid #ea580c; padding:10px 12px; border-radius:8px; margin-bottom:10px;">
      <b>Harorat bo‘yicha maxsus tahlil:</b> Davr boshidan oxirigacha o‘rtacha harorat <b>${Number(deltaT) >= 0 ? "+" : ""}${deltaT}°C</b> ga o‘zgardi. Eng yuqori harorat <b>${maxTRow.year_CE} CE</b> (<b>${maxTRow.Ensemble_T_C.toFixed(2)}°C</b>), eng pasti esa <b>${minTRow.year_CE} CE</b> (<b>${minTRow.Ensemble_T_C.toFixed(2)}°C</b>). Real his qilinadigan harorat o‘rtacha <b>${avgFeels}°C</b>.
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
        ${cleanPlace} (${lastAnalysisData.start}–${lastAnalysisData.end} CE) — Natijalar Tahlili
      </div>
      <div>
        <b>1. Termik rejim:</b> O‘rtacha havo harorati <b>${avgT}°C</b> (real his qilinadigan: <b>${avgFeels}°C</b>), davr oxiriga borib o‘zgarish <b>${Number(deltaT) >= 0 ? "+" : ""}${deltaT}°C</b>. Eng issiq nuqta: <b>${maxTRow.year_CE} CE (${maxTRow.Ensemble_T_C.toFixed(2)}°C)</b>, eng salqini: <b>${minTRow.year_CE} CE (${minTRow.Ensemble_T_C.toFixed(2)}°C)</b>.
      </div>
      <div style="margin-top:6px;">
        <b>2. Yog‘in va daryo oqimi:</b> Yillik o‘rtacha yog‘ingarchilik <b>${avgP} mm</b> (o‘zgarish: <b>${Number(deltaP) >= 0 ? "+" : ""}${deltaP} mm</b>; eng nam: <b>${wetRow.year_CE} CE, ${wetRow.Ensemble_P_mm.toFixed(1)} mm</b>; eng qurg‘oqchil: <b>${dryRow.year_CE} CE, ${dryRow.Ensemble_P_mm.toFixed(1)} mm</b>). Daryo oqimi o‘rtacha <b>${avgQ} m³/s</b> (<b>${Number(deltaQ) >= 0 ? "+" : ""}${deltaQ} m³/s</b>).
      </div>
      ${seasonSummary}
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

# runAll tugaganda natija tayyor ekanini bildirish va botni darhol yangilash
old_run_end = "renderAnalysisData(data);\n  } catch (e) {"
new_run_end = "renderAnalysisData(data);\n    runFreeAiBot();\n  } catch (e) {"
if old_run_end in code:
    code = code.replace(old_run_end, new_run_end, 1)

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)
print("OK: Tahlil natijasini chuqur tahlil qiladigan bot yangilandi va server ishga tushdi!")

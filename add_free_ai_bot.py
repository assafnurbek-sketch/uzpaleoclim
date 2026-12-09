with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

bot_html = """  <div class="card" id="aiArticleBotCard" style="border-top:4px solid #1d4ed8;">
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:8px;">
      <h3 style="margin:0; font-size:16px; color:#0f172a;">AI Tahlil &amp; Ilmiy Maqolalar Boti (Bepul)</h3>
      <span style="font-size:12px; background:#dbeafe; color:#1e40af; padding:3px 10px; border-radius:12px; font-weight:600;">OpenAlex + Local Paleo AI</span>
    </div>
    <p style="margin:0 0 12px 0; font-size:12.5px; color:#475569;">
      Tanlangan yodgorlik va hisob-kitob natijalari asosida qisqa tahliliy xulosa tuzadi hamda shu joy va paleoiqlim/arxeologiya mavzusidagi maqolalarga havolalar beradi:
    </p>
    <div style="display:grid; grid-template-columns: 2fr 1fr auto; gap:10px; align-items:end; margin-bottom:12px;">
      <div>
        <label>Savol yoki qo‘shimcha kalit so‘z (ixtiyoriy)</label>
        <input id="botQueryInput" placeholder="Masalan: ceramics, irrigation, pollen, Fergana, Sogd...">
      </div>
      <div>
        <label>Mavzu yo‘nalishi</label>
        <select id="botTopicSelect">
          <option value="archaeology paleoclimate">Arxeologiya va Paleoiqlim</option>
          <option value="archaeobotany agriculture irrigation">Arxeobotanika, Dehqonchilik va Sug‘orish</option>
          <option value="geoarchaeology paleohydrology">Geoarxeologiya va Gidrologiya</option>
        </select>
      </div>
      <div>
        <button type="button" onclick="runFreeAiBot()" id="botRunBtn" style="width:auto; background:#1d4ed8; padding:10px 18px;">Tahlil va Maqolalar</button>
      </div>
    </div>
    <div id="botOutputBox" style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:10px; padding:14px 16px; font-size:13px; color:#1e293b; line-height:1.6;">
      <em>Tahlil natijasi chiqqach, ushbu tugmani bosing yoki avtomatik tahlil va maqolalar ro‘yxatini ko‘ring.</em>
    </div>
  </div>
"""

anchor_cmp = '<div class="card">\n    <h3 style="margin:0 0 6px 0; font-size:16px;" data-t="cmp_t">'
if anchor_cmp in code and 'id="aiArticleBotCard"' not in code:
    code = code.replace(anchor_cmp, bot_html + "\n" + anchor_cmp, 1)

bot_js = """
async function runFreeAiBot() {
  const out = document.getElementById("botOutputBox");
  const btn = document.getElementById("botRunBtn");
  const siteRaw = (document.getElementById("siteName")?.value || "Axsikent").trim();
  const cleanPlace = siteRaw.replace(/\\(.*?\\)/g, "").trim();
  const extraQ = (document.getElementById("botQueryInput")?.value || "").trim();
  const topic = document.getElementById("botTopicSelect")?.value || "archaeology paleoclimate";

  let summaryNote = "";
  if (lastAnalysisData && lastAnalysisData.ml_records && lastAnalysisData.ml_records.length) {
    const ml = lastAnalysisData.ml_records;
    const avgT = (ml.reduce((a, b) => a + b.Ensemble_T_C, 0) / ml.length).toFixed(2);
    const avgP = (ml.reduce((a, b) => a + b.Ensemble_P_mm, 0) / ml.length).toFixed(1);
    const avgQ = (ml.reduce((a, b) => a + b.River_Q_m3s, 0) / ml.length).toFixed(1);
    const crop = translateCrop(ml[0].Best_Crop);
    summaryNote = `
      <div style="background:#fff; border-left:4px solid #0f766e; padding:10px 12px; border-radius:8px; margin-bottom:12px;">
        <b>${cleanPlace} (${lastAnalysisData.start}–${lastAnalysisData.end} CE) qisqa tahlili:</b>
        O‘rtacha havo harorati <b>${avgT}°C</b>, yillik yog‘in <b>${avgP} mm</b>, daryo oqimi <b>${avgQ} m³/s</b>, tuproq boniteti <b>${lastAnalysisData.soil_score}/100</b>, eng mos ekin: <b>${crop}</b>.
        ${extraQ ? `<br><b>Qo‘shimcha so‘rov:</b> ${extraQ}` : ""}
      </div>
    `;
  }

  btn.disabled = true;
  btn.innerText = "Qidirilmoqda...";
  const qStr = `${cleanPlace} ${topic} ${extraQ}`.trim();
  const gsUrl = `https://scholar.google.com/scholar?q=${encodeURIComponent(qStr)}`;
  const oaSearchUrl = `https://openalex.org/works?search=${encodeURIComponent(qStr)}`;

  let articlesHtml = "";
  try {
    const apiUrl = `https://api.openalex.org/works?search=${encodeURIComponent(qStr)}&per-page=5`;
    const resp = await fetch(apiUrl);
    const data = await resp.json();
    const results = data.results || [];
    if (results.length) {
      articlesHtml = `<div style="margin-bottom:8px;"><b>Topilgan ilmiy maqolalar (OpenAlex):</b></div><ul style="margin:0 0 12px 18px; padding:0;">` +
        results.map(w => {
          const title = w.title || "Untitled";
          const yr = w.publication_year || "";
          const link = (w.primary_location && w.primary_location.landing_page_url) || w.id;
          return `<li style="margin-bottom:6px;"><a href="${link}" target="_blank" rel="noopener noreferrer" style="color:#1d4ed8; font-weight:600; text-decoration:none;">${title}</a> ${yr ? `<span style="color:#64748b;">(${yr})</span>` : ""}</li>`;
        }).join("") + `</ul>`;
    } else {
      articlesHtml = `<div style="color:#64748b; margin-bottom:10px;">To‘g‘ridan-to‘g‘ri natija kam chiqdi — quyidagi tezkor qidiruv havolalaridan foydalaning:</div>`;
    }
  } catch (e) {
    articlesHtml = `<div style="color:#64748b; margin-bottom:10px;">Tarmoq orqali avtomatik ro‘yxat yuklanmadi, quyidagi havolalar orqali darhol qidirishingiz mumkin:</div>`;
  }

  out.innerHTML = summaryNote + articlesHtml + `
    <div style="display:flex; flex-wrap:wrap; gap:10px;">
      <a href="${gsUrl}" target="_blank" rel="noopener noreferrer" style="background:#0f766e; color:#fff; text-decoration:none; padding:8px 14px; border-radius:8px; font-size:12.5px; font-weight:600;">Google Scholar qidiruvi ↗</a>
      <a href="${oaSearchUrl}" target="_blank" rel="noopener noreferrer" style="background:#1e3a8a; color:#fff; text-decoration:none; padding:8px 14px; border-radius:8px; font-size:12.5px; font-weight:600;">OpenAlex bazasida ochish ↗</a>
    </div>
  `;
  btn.disabled = false;
  btn.innerText = "Tahlil va Maqolalar";
}
"""

if "function runFreeAiBot()" not in code:
    code = code.replace("window.addEventListener(\"DOMContentLoaded\",", bot_js + "\nwindow.addEventListener(\"DOMContentLoaded\",")

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)
print("OK: Bepul AI Tahlil va Maqolalar boti tahlil oynasiga qo'shildi!")

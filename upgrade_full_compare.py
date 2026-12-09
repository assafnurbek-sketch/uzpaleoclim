with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

start_cmp = code.find('  <div class="card">\n    <h3 style="margin:0 0 8px 0; font-size:16px;">Vohalararo Qiyosiy Tahlil')
end_cmp = code.find('<script>')

new_cmp_ui = """  <div class="card">
    <h3 style="margin:0 0 6px 0; font-size:16px;">Vohalararo Qiyosiy Tahlil (Barcha yodgorliklar ro'yxati va barcha aspektlar bo'yicha)</h3>
    <p style="margin:0 0 12px 0; font-size:12.5px; color:#475569;">Yuqoridagi ro'yxat kabi istalgan yodgorlikni tanlab qo'shing (Boshlanish, Tugash va Qadam yillari yuqoridagi paneldan olinadi):</p>

    <div style="display:grid; grid-template-columns: 2fr 1fr 1fr; gap:10px; align-items:end; margin-bottom:12px;">
      <div>
        <label>Yodgorlikni tanlang (To'liq ro'yxat)</label>
        <select id="cmpSiteSelect">
          __OPTIONS_HTML__
        </select>
      </div>
      <div>
        <button type="button" onclick="addSiteToCompare()" style="background:#334155;">+ Ro'yxatga qo'shish</button>
      </div>
      <div>
        <button type="button" onclick="runCompare()" id="cmpBtn" style="background:#0f766e;">Tanlanganlarni Solishtirish</button>
      </div>
    </div>

    <div id="selectedChips" style="display:flex; flex-wrap:wrap; gap:8px; margin-bottom:12px;"></div>

    <div id="compareResultArea" style="display:none; margin-top:16px; border-top:1px solid #e2e8f0; padding-top:14px;">
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; margin-bottom:12px;">
        <b id="cmpTitle" style="font-size:15px;"></b>
        <div style="display:flex; align-items:center; gap:8px;">
          <label style="margin:0;">1-Grafik aspekti:</label>
          <select id="metricLeft" onchange="redrawCompareCharts()" style="width:auto;">
            <option value="T">O'rtacha Havo Harorati (°C)</option>
            <option value="Feels">Real his qilinadigan T (°C)</option>
            <option value="YozMax">Yozgi Maksimal T (°C)</option>
            <option value="QishMin">Qishki Minimal T (°C)</option>
            <option value="BahorMean">Bahorgi O'rtacha T (°C)</option>
            <option value="KuzMean">Kuzgi O'rtacha T (°C)</option>
          </select>
          <label style="margin:0;">2-Grafik aspekti:</label>
          <select id="metricRight" onchange="redrawCompareCharts()" style="width:auto;">
            <option value="P">Yillik Yog'ingarchilik (mm)</option>
            <option value="Q">Daryo Suv Sarfi (m³/s)</option>
            <option value="YozMax">Yozgi Maksimal T (°C)</option>
            <option value="QishMin">Qishki Minimal T (°C)</option>
          </select>
          <span id="cmpDownloads"></span>
        </div>
      </div>

      <div style="display:grid; grid-template-columns:1fr 1fr; gap:14px; margin-bottom:14px;">
        <div class="chart-box">
          <div class="chart-title" id="cmpLeftTitle">1-Aspekt Qiyosiy Grafigi</div>
          <svg id="cmpTempSvg" viewBox="0 0 460 195" width="100%"></svg>
        </div>
        <div class="chart-box">
          <div class="chart-title" id="cmpRightTitle">2-Aspekt Qiyosiy Grafigi</div>
          <svg id="cmpPrecipSvg" viewBox="0 0 460 195" width="100%"></svg>
        </div>
      </div>

      <div style="overflow-x:auto;">
        <table>
          <thead>
            <tr>
              <th>Yodgorlik</th><th>Tuproq boniteti</th><th>O'rtacha Havo T</th><th>His qilinadigan T</th>
              <th>Qish (Min / O'rt)</th><th>Bahor O'rt</th><th>Yoz (O'rt / Max)</th><th>Kuz O'rt</th>
              <th>Yillik Yog'in</th><th>Daryo Oqimi</th><th>Dominant Ekin</th>
            </tr>
          </thead>
          <tbody id="cmpTableBody"></tbody>
        </table>
      </div>
    </div>
  </div>
</div>

"""

code = code[:start_cmp] + new_cmp_ui + code[end_cmp:]

old_run_cmp = code[code.find("async function runCompare()"):code.find('document.querySelectorAll("input")')]
new_run_cmp = """let selectedCompareKeys = ["site_0", "site_1", "site_2", "site_3", "site_4"];
let lastCompareSeries = null;

function renderCompareChips() {
  const box = document.getElementById("selectedChips");
  box.innerHTML = selectedCompareKeys.map(k => {
    const label = PRESETS[k] ? PRESETS[k].name : k;
    return `<span style="background:#e0f2fe;color:#0369a1;padding:5px 10px;border-radius:16px;font-size:12px;font-weight:600;display:inline-flex;align-items:center;gap:6px;">
      ${label} <b onclick="removeCompareKey('${k}')" style="cursor:pointer;color:#be123c;">×</b>
    </span>`;
  }).join("");
}

function addSiteToCompare() {
  const k = document.getElementById("cmpSiteSelect").value;
  if (k && k !== "custom" && !selectedCompareKeys.includes(k)) {
    selectedCompareKeys.push(k);
    renderCompareChips();
  }
}

function removeCompareKey(k) {
  selectedCompareKeys = selectedCompareKeys.filter(x => x !== k);
  renderCompareChips();
}

function redrawCompareCharts() {
  if (!lastCompareSeries) return;
  const mL = document.getElementById("metricLeft");
  const mR = document.getElementById("metricRight");
  document.getElementById("cmpLeftTitle").innerText = mL.options[mL.selectedIndex].text + " — Vohalararo";
  document.getElementById("cmpRightTitle").innerText = mR.options[mR.selectedIndex].text + " — Vohalararo";
  drawMultiSeries("cmpTempSvg", lastCompareSeries, mL.value);
  drawMultiSeries("cmpPrecipSvg", lastCompareSeries, mR.value);
}

async function runCompare() {
  if (selectedCompareKeys.length < 2) { alert("Kamida 2 ta yodgorlikni ro'yxatga qo'shing."); return; }
  const btn = document.getElementById("cmpBtn");
  btn.disabled = true; btn.innerText = "Solishtirilmoqda...";
  const q = new URLSearchParams({
    sites: selectedCompareKeys.join(","),
    start: document.getElementById("start").value,
    end: document.getElementById("end").value,
    step: document.getElementById("step").value
  });
  try {
    const resp = await fetch("/api/compare?" + q.toString());
    const data = await resp.json();
    lastCompareSeries = data.series;
    document.getElementById("compareResultArea").style.display = "block";
    document.getElementById("cmpTitle").innerText = `${data.summary.length} ta Yodgorlik Qiyosiy Natijasi (${data.start}–${data.end} CE)`;
    document.getElementById("cmpDownloads").innerHTML = `
      <a class="btn-sec" style="background:#059669;" href="/download?file=${encodeURIComponent(data.csv)}">CSV</a>
      <a class="btn-sec" style="background:#7c3aed;" href="/download?file=${encodeURIComponent(data.html)}" target="_blank">HTML</a>
    `;
    document.getElementById("cmpTableBody").innerHTML = data.summary.map(r => `
      <tr>
        <td><b>${r.name}</b><br><small style="color:#64748b">${r.lat}°N, ${r.lon}°E</small></td>
        <td><b>${r.soil_score}</b>/100</td>
        <td style="background:#fef2f2;"><b>${r.avg_T_C}°C</b></td>
        <td>${r.avg_Feels_C}°C</td>
        <td style="background:#eff6ff;">${r.qish_min_C}° / <b>${r.qish_mean_C}°</b></td>
        <td style="background:#f0fdf4;">${r.bahor_mean_C}°C</td>
        <td style="background:#fff1f2;"><b>${r.yoz_mean_C}°</b> / ${r.yoz_max_C}°</td>
        <td style="background:#fffbeb;">${r.kuz_mean_C}°C</td>
        <td style="background:#ecfdf5;"><b>${r.avg_P_mm} mm</b></td>
        <td><b>${r.avg_River_Q} m³/s</b></td>
        <td><b>${r.best_crop}</b></td>
      </tr>
    `).join("");
    redrawCompareCharts();
  } catch (e) {
    alert("Xatolik: " + e);
  } finally {
    btn.disabled = false; btn.innerText = "Tanlanganlarni Solishtirish";
  }
}

"""

code = code.replace(old_run_cmp, new_run_cmp)
code = code.replace("window.onload = () => runAll();", "window.onload = () => { renderCompareChips(); runAll(); };")

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)
print("✓ Barcha aspektlar va to'liq yodgorliklar menyusi qiyosiy tahlilga ulandi!")

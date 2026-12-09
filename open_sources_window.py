with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

old_open_src = """function openSourcesView() {
  document.getElementById("welcomeView").style.display = "none";
  document.getElementById("sourceSingleView").style.display = "none";
  document.getElementById("analysisView").style.display = "none";
  document.getElementById("sourcesView").style.display = "block";
  renderSourcesCards();
  window.scrollTo({ top: 0, behavior: "smooth" });
}"""

new_open_src = """function openSourcesView() {
  const newWin = window.open("", "_blank");
  if (newWin) {
    const cardsHtml = OPEN_SOURCES_DATA.map((s, idx) => {
      const loc = s[currentLang] || s.uz;
      const linksHtml = s.links.map(l =>
        `<a href="${l.url}" target="_blank" rel="noopener noreferrer" style="display:inline-block; margin:6px 8px 0 0; background:${s.color}; color:#fff; text-decoration:none; padding:8px 14px; border-radius:8px; font-size:12.5px; font-weight:600;">${l.label}</a>`
      ).join("");
      return `<div style="background:#f8fafc; border:1px solid #e2e8f0; border-left:4px solid ${s.color}; border-radius:10px; padding:16px 18px; margin-bottom:14px;">
        <span style="display:inline-block; font-size:11px; font-weight:700; color:#1e40af; background:#dbeafe; padding:2px 8px; border-radius:6px; margin-bottom:6px;">${loc.tag}</span>
        <h3 style="margin:4px 0 8px 0; font-size:16px; color:#0f172a;">${loc.title}</h3>
        <p style="margin:0 0 8px 0; font-size:13.5px; color:#334155; line-height:1.55;">${loc.desc}</p>
        <div style="background:#fff; border:1px solid #e2e8f0; border-radius:8px; padding:10px 12px; font-size:12.5px; color:#1e293b; margin-bottom:8px;">
          <b>${currentLang === "en" ? "Role in UzPaleoClim:" : "UzPaleoClim tizimidagi vazifasi:"}</b> ${loc.role}
        </div>
        <div>${linksHtml}</div>
      </div>`;
    }).join("");

    newWin.document.write(`<!doctype html><html lang="${currentLang}"><head><meta charset="utf-8"><title>UzPaleoClim — Open Data Sources</title>
<style>body{font-family:system-ui,-apple-system,sans-serif;background:#f1f5f9;color:#0f172a;margin:0;padding:24px}.box{max-width:1040px;margin:auto;background:#fff;padding:26px 30px;border-radius:14px;box-shadow:0 4px 18px rgba(15,23,42,.08)}h1{margin:0 0 8px 0;font-size:22px}.sub{margin:0 0 20px 0;color:#475569;font-size:13.5px}</style></head>
<body><div class="box">
<h1>${currentLang === "en" ? "Open Scientific Data Sources (Direct Links)" : "Foydalanilgan Ochiq Ilmiy Ma’lumot Manbalari (Direct Links)"}</h1>
<p class="sub">${currentLang === "en" ? "Detailed scientific methodology and direct repository links for all 7 open sources used in UzPaleoClim." : "UzPaleoClim platformasida foydalanilgan 7 ta ochiq manbaning batafsil tavsifi va to‘g‘ridan-to‘g‘ri havolalari."}</p>
${cardsHtml}
</div></body></html>`);
    newWin.document.close();
    return;
  }
  document.getElementById("welcomeView").style.display = "none";
  document.getElementById("sourceSingleView").style.display = "none";
  document.getElementById("analysisView").style.display = "none";
  document.getElementById("sourcesView").style.display = "block";
  renderSourcesCards();
  window.scrollTo({ top: 0, behavior: "smooth" });
}"""

if old_open_src in code:
    code = code.replace(old_open_src, new_open_src)

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)
print("OK: Ochiq manbalar tugmasi bosilganda yangi oyna ochiladigan qilindi!")

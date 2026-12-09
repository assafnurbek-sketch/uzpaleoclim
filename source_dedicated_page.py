with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

# 1. sourcesView ichidagi pastga ochiladigan sourceDetailBox ni olib tashlash
old_detail_box = code[code.find('    <div id="sourceDetailBox"'):code.find('  </div>\n</div>\n\n<div class="container" id="analysisView"')]
code = code.replace(old_detail_box, "")

# 2. Alohida to'liq sahifa (sourceSingleView) qo'shish
single_view_html = """<div id="sourceSingleView" style="display:none; max-width:1040px; margin:28px auto;">
  <div class="header" id="ssHeader" style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;">
    <div>
      <span id="ssTag" style="display:inline-block; background:rgba(255,255,255,.18); padding:4px 10px; border-radius:12px; font-size:12px; font-weight:600; margin-bottom:6px;"></span>
      <h1 id="ssTitle" style="margin:0; font-size:22px;"></h1>
    </div>
    <div style="display:flex; gap:10px;">
      <button class="back-btn" onclick="openSourcesView()">← Barcha manbalarga qaytish</button>
      <button class="hero-btn" style="padding:8px 16px; font-size:13px;" onclick="openAnalysis()">Tahlil Platformasi →</button>
    </div>
  </div>

  <div class="card" style="padding:26px 28px;">
    <h3 style="margin:0 0 10px 0; font-size:16px; color:#0f172a;">Ilmiy Tavsif va Metodologiya</h3>
    <p id="ssDesc" style="margin:0 0 18px 0; font-size:14.5px; color:#334155; line-height:1.7;"></p>

    <div style="background:#f8fafc; border:1px solid #e2e8f0; border-left:5px solid #1d4ed8; border-radius:10px; padding:16px 18px; margin-bottom:20px;" id="ssRoleBox">
      <div style="font-size:12.5px; font-weight:700; color:#475569; margin-bottom:4px;">UZPALEOCLIM TIZIMIDAGI VAZIFASI VA QO‘LLANILISHI</div>
      <div id="ssRole" style="font-size:14px; color:#0f172a; line-height:1.6;"></div>
    </div>

    <h3 style="margin:0 0 10px 0; font-size:15.5px; color:#0f172a;">Rasmiy Ilmiy Arxiv va To‘g‘ridan-to‘g‘ri Havolalar (Direct Links)</h3>
    <div id="ssLinks" style="display:flex; flex-wrap:wrap; gap:12px;"></div>
  </div>
</div>

"""

code = code.replace('<div class="container" id="analysisView" style="display:none;">', single_view_html + '<div class="container" id="analysisView" style="display:none;">')

# 3. showSourceDetail funksiyasini yangi oynani ochadigan qilib yangilash
old_show_fn = code[code.find("function showSourceDetail(idx)"):code.find("function openSourcesView()")]
new_show_fn = """function showSourceDetail(idx) {
  const s = OPEN_SOURCES_DATA[idx];
  if (!s) return;
  document.getElementById("welcomeView").style.display = "none";
  document.getElementById("sourcesView").style.display = "none";
  document.getElementById("analysisView").style.display = "none";
  document.getElementById("sourceSingleView").style.display = "block";

  document.getElementById("ssTag").innerText = s.tag;
  document.getElementById("ssTitle").innerText = s.title;
  document.getElementById("ssDesc").innerText = s.desc;
  document.getElementById("ssRole").innerText = s.role;
  document.getElementById("ssRoleBox").style.borderLeftColor = s.color;
  document.getElementById("ssLinks").innerHTML = s.links.map(l => `
    <a href="${l.url}" target="_blank" rel="noopener noreferrer"
       style="display:inline-flex; align-items:center; gap:8px; background:${s.color}; color:#fff; text-decoration:none; padding:11px 18px; border-radius:9px; font-size:13.5px; font-weight:600; box-shadow:0 3px 10px rgba(15,23,42,.12);">
      ${l.label}
    </a>
  `).join("");
  window.scrollTo({ top: 0, behavior: "smooth" });
}

"""
code = code.replace(old_show_fn, new_show_fn)

# 4. Boshqa oynalarga o'tganda sourceSingleView ni yopish
code = code.replace(
    'document.getElementById("sourcesView").style.display = "block";',
    'document.getElementById("sourceSingleView").style.display = "none";\n  document.getElementById("sourcesView").style.display = "block";'
)
code = code.replace(
    'document.getElementById("analysisView").style.display = "block";',
    'document.getElementById("sourceSingleView").style.display = "none";\n  document.getElementById("analysisView").style.display = "block";'
)
code = code.replace(
    'document.getElementById("welcomeView").style.display = "block";',
    'document.getElementById("sourceSingleView").style.display = "none";\n  document.getElementById("welcomeView").style.display = "block";'
)

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)
print("OK: Har bir manba bosilganda alohida yangi oyna ochiladigan qilindi!")

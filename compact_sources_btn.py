with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

old_btn = '<button class="hero-btn" onclick="openAnalysis()">Tahlil Platformasiga O‘tish →</button>'
new_btns = '''<div style="display:flex; flex-wrap:wrap; gap:12px; align-items:center;">
      <button class="hero-btn" onclick="openAnalysis()">Tahlil Platformasiga O‘tish →</button>
      <button type="button" id="toggleSrcBtn" onclick="toggleSources()" style="width:auto; background:rgba(255,255,255,.16); border:1px solid rgba(255,255,255,.35); color:#fff; font-size:14.5px; font-weight:600; padding:13px 22px; border-radius:10px;">Ochiq Ma’lumot Manbalari (7 ta) ▾</button>
    </div>'''

code = code.replace(old_btn, new_btns)
code = code.replace('<div class="src-section">', '<div class="src-section" id="sourcesSection" style="display:none;">')

toggle_js = """function toggleSources() {
  const sec = document.getElementById("sourcesSection");
  const btn = document.getElementById("toggleSrcBtn");
  const isHidden = sec.style.display === "none";
  sec.style.display = isHidden ? "block" : "none";
  btn.innerText = isHidden ? "Ochiq Ma’lumot Manbalari (7 ta) ▴" : "Ochiq Ma’lumot Manbalari (7 ta) ▾";
  if (isHidden) sec.scrollIntoView({ behavior: "smooth", block: "nearest" });
}
"""

code = code.replace("let initializedAnalysis = false;", toggle_js + "let initializedAnalysis = false;")

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)
print("OK: Ochiq manbalar bo'limi yuqoridagi tugma bilan birlashtirildi!")

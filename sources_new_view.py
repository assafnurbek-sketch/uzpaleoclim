with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

# 1. Tugma matni va funksiyasini yangilash
code = code.replace(
    'onclick="toggleSources()"',
    'onclick="openSourcesView()"'
).replace(
    'Ochiq Ma’lumot Manbalari (7 ta) ▾',
    'Ochiq Ma’lumot Manbalari (7 ta) →'
)

# 2. sourcesSection ni welcomeView ichidan chiqarib, mustaqil sourcesView oynasiga aylantirish
start_src = code.find('  <div class="src-section" id="sourcesSection" style="display:none;">')
end_src = code.find('<div class="container" id="analysisView" style="display:none;">')

if start_src != -1 and end_src != -1:
    old_block = code[start_src:end_src]
    inner_grid = old_block[old_block.find('<div class="src-grid">'):old_block.rfind('</div>\n</div>')]
    new_sources_view = f"""</div>

<div id="sourcesView" style="display:none; max-width:1160px; margin:28px auto;">
  <div class="header" style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;">
    <div>
      <h1>Foydalanilgan Ochiq Ilmiy Ma’lumot Manbalari (Open Data Sources)</h1>
      <p>UzPaleoClim platformasidagi barcha paleoiqlim, gidrologik va agroekologik modellar asoslangan xalqaro ochiq arxivlar</p>
    </div>
    <div style="display:flex; gap:10px;">
      <button class="back-btn" onclick="showWelcome()">← Bosh sahifa</button>
      <button class="hero-btn" style="padding:8px 16px; font-size:13px;" onclick="openAnalysis()">Tahlil Platformasi →</button>
    </div>
  </div>
  <div class="card">
    {inner_grid}
  </div>
</div>

"""
    code = code[:start_src] + new_sources_view + code[end_src:]

# 3. Navigatsiya JS funksiyalarini yangilash
old_toggle = code[code.find("function toggleSources()"):code.find("let initializedAnalysis = false;")]
new_nav = """function openSourcesView() {
  document.getElementById("welcomeView").style.display = "none";
  document.getElementById("analysisView").style.display = "none";
  document.getElementById("sourcesView").style.display = "block";
  window.scrollTo({ top: 0, behavior: "smooth" });
}
"""
code = code.replace(old_toggle, new_nav)

code = code.replace(
    'document.getElementById("welcomeView").style.display = "none";\n  document.getElementById("analysisView").style.display = "block";',
    'document.getElementById("welcomeView").style.display = "none";\n  document.getElementById("sourcesView").style.display = "none";\n  document.getElementById("analysisView").style.display = "block";'
)
code = code.replace(
    'document.getElementById("analysisView").style.display = "none";\n  document.getElementById("welcomeView").style.display = "block";',
    'document.getElementById("analysisView").style.display = "none";\n  document.getElementById("sourcesView").style.display = "none";\n  document.getElementById("welcomeView").style.display = "block";'
)

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)
print("OK: Ochiq manbalar tugmasi alohida yangi oynaga ulandi!")

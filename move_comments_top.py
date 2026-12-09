with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

start_fb = code.find('  <div class="card" style="margin-top:22px;">\n    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:8px;">\n      <h3 style="margin:0; font-size:17px; color:#0f172a;" data-t="wfb_title">')
end_fb = code.find('</div>\n\n<div id="sourcesView"')

if start_fb != -1 and end_fb != -1:
    fb_block = code[start_fb:end_fb].replace('style="margin-top:22px;"', 'style="margin-top:16px; border-top:4px solid #0f766e;"')
    code = code[:start_fb] + code[end_fb:]

    hero_end_marker = """      <button type="button" onclick="openSourcesView()" style="width:auto; background:rgba(255,255,255,.16); border:1px solid rgba(255,255,255,.35); color:#fff; font-size:14.5px; font-weight:600; padding:13px 22px; border-radius:10px;" data-t="btn_sources">Ochiq Ma’lumot Manbalari (7 ta) →</button>
    </div>
  </div>"""

    if hero_end_marker in code:
        code = code.replace(hero_end_marker, hero_end_marker + "\n\n" + fb_block)

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)
print("OK: Komment va izohlar bo'limi sahifaning yuqori qismiga ko'chirildi!")

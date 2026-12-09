with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

footer_html = """<div style="margin-top:20px; padding:14px 18px; background:#fff; border:1px solid #e2e8f0; border-radius:12px; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; font-size:12.5px; color:#475569;">
  <div>
    <b style="color:#0f172a;" data-t="auth_lbl">Muallif / Tadqiqotchi:</b> <span style="color:#1e293b; font-weight:600;">Jamshidjon Kholdorov</span>
    <span style="margin:0 8px; color:#cbd5e1;">•</span>
    <span data-t="auth_role">Arxeometriya, Paleoiqlim va Agroekologiya (O‘quv-Amaliyot Loyihasi)</span>
  </div>
  <div style="font-size:12px; color:#64748b;" data-t="auth_note">UzPaleoClim • Open-Source Research &amp; Educational Practice</div>
</div>"""

code = code.replace(
    '<div id="wFbList" style="margin-top:16px; display:flex; flex-direction:column; gap:10px;"></div>\n  </div>\n</div>',
    '<div id="wFbList" style="margin-top:16px; display:flex; flex-direction:column; gap:10px;"></div>\n  </div>\n\n' + footer_html + '\n</div>'
)

code = code.replace(
    'ph_fbtext: "Ma’lumotlarni boyitish bo‘yicha fikr va takliflaringizni shu yerga yozing..."',
    'ph_fbtext: "Ma’lumotlarni boyitish bo‘yicha fikr va takliflaringizni shu yerga yozing...",\n    auth_lbl: "Muallif / Tadqiqotchi:",\n    auth_role: "Arxeometriya, Paleoiqlim va Agroekologiya (O‘quv-Amaliyot Loyihasi)",\n    auth_note: "UzPaleoClim • Ochiq Ilmiy va O‘quv-Amaliyot Platformasi"'
)

code = code.replace(
    'ph_fbtext: "Write your suggestions to enrich the dataset here..."',
    'ph_fbtext: "Write your suggestions to enrich the dataset here...",\n    auth_lbl: "Author / Researcher:",\n    auth_role: "Archaeometry, Paleoclimate & Agroecology (Educational Practice)",\n    auth_note: "UzPaleoClim • Open-Source Research & Educational Practice"'
)

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)
print("OK: Mualliflik ma'lumoti sahifaga qo'shildi!")

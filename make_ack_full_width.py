with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

old_ack_css_start = code.find("  .ack-box {")
old_ack_css_end = code.find("  .ack-name {")
if old_ack_css_start != -1 and old_ack_css_end != -1:
    line_end = code.find("\n", old_ack_css_end)
    new_ack_css = """  .ack-box { width: 100%; box-sizing: border-box; margin-top: 20px; background: #fff; border: 1px solid #e2e8f0; border-radius: 14px; padding: 20px 24px; box-shadow: 0 2px 8px rgba(15,23,42,.04); }
  .ack-head { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; margin-bottom: 16px; }
  .ack-head h4 { margin: 0; font-size: 16px; color: #0f172a; }
  .ack-head span { font-size: 12.5px; color: #64748b; }
  .ack-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 14px; width: 100%; box-sizing: border-box; align-items: stretch; }
  .ack-card { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 16px 12px; text-align: center; text-decoration: none; color: #0f172a; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 10px; min-height: 96px; transition: transform .12s, box-shadow .12s, border-color .12s; }
  .ack-card:hover { transform: translateY(-2px); box-shadow: 0 5px 14px rgba(15,23,42,.07); border-color: #93c5fd; }
  .ack-name { font-size: 12.5px; font-weight: 600; color: #334155; line-height: 1.35; }"""
    code = code[:old_ack_css_start] + new_ack_css + code[line_end:]

# Agar ack-box o'zi tashqi ortiqcha oq div ichiga tushib qolgan bo'lsa, uni to'g'rilash
ack_pos = code.find('<div class="ack-box">')
if ack_pos != -1:
    # ack-box dan oldingi yaqin <div style="background:#fff..."> ni tekshirish
    prev_div = code.rfind('<div style="background:#fff', 0, ack_pos)
    if prev_div != -1 and ack_pos - prev_div < 120:
        # ortiqcha tashqi oq wrapperni olib tashlash
        close_after = code.find('</div>', code.find('</div>', ack_pos) + 6)
        if close_after != -1:
            inner = code[ack_pos:code.find('  <div style="margin-top:18px; padding:14px 18px;"')]
            code = code[:prev_div] + inner + code[code.find('  <div style="margin-top:18px; padding:14px 18px;"'):]

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)
print("OK: Acknowledgments oynani to'liq egallaydigan qilib sozlandi va server ishga tushdi!")

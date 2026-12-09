with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

start_fb = code.find('  <div class="card" style="margin-top:16px; border-top:4px solid #0f766e;">')
end_fb = code.find('</div>\n\n<div id="sourcesView"')

if start_fb != -1 and end_fb != -1:
    fb_block = code[start_fb:end_fb].replace('style="margin-top:16px; border-top:4px solid #0f766e;"', 'style="margin-top:22px;"')
    code = code[:start_fb] + code[end_fb:]

    feat_end = """    <div class="feat-card">
      <h4 data-t="f4_t">4. Ochiq Yodgorliklar Bazasi &amp; Qiyoslash</h4>
      <p data-t="f4_d">OpenStreetMap va Wikidata’dan yuklangan O‘zbekiston yodgorliklari ro‘yxatidan bir nechta vohani tanlab, barcha iqlimiy va agroekologik ko‘rsatkichlarni yonma-yon solishtiradi.</p>
    </div>
  </div>"""

    if feat_end in code:
        code = code.replace(feat_end, feat_end + "\n\n" + fb_block)

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)
print("OK: Komment va izohlar bo'limi sahifaning pastki qismiga qaytarildi!")

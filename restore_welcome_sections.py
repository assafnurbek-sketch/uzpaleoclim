with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

start_w = code.find('<div id="welcomeView">')
end_w = code.find('<div id="sourcesView"')

if start_w != -1 and end_w != -1:
    restored_welcome = """<div id="welcomeView">
  <div style="background:#fffbeb; border:1px solid #fde68a; border-left:5px solid #f59e0b; border-radius:10px; padding:12px 16px; margin-bottom:16px; font-size:13px; color:#78350f; display:flex; align-items:center; gap:10px;">
    <span style="font-size:18px;">🎓</span>
    <div><b data-t="notice_lbl">O‘quv-Amaliyot Loyihasi Eslatmasi:</b> <span data-t="notice_txt">Ushbu veb-platforma arxeometriya, paleoiqlim va agroekologiya yo‘nalishidagi o‘quv-amaliyot (ilmiy-tadqiqot mashg‘uloti) doirasida ishlab chiqilgan bo‘lib, ma’lumotlar bazasini yanada boyitish uchun taklif va mulohazalar ochiq.</span></div>
  </div>

  <div class="hero">
    <div class="hero-badge" data-t="badge">O‘zbekiston Arxeologiyasi va Paleoiqlim Tadqiqotlari Uchun</div>
    <h1 data-t="hero_title">UzPaleoClim — O‘zbekiston Yodgorliklari Uchun Paleoiqlim va Agroekologiya Platformasi</h1>
    <p data-t="hero_desc">Ushbu ilmiy-tahliliy tizim Markaziy Osiyo paleoiqlim arxivlari (g‘or speleotemlari, Tyan-Shan daraxt halqalari, Guliya muz o‘zagi, quyosh va vulqon faolligi) hamda sun’iy intellekt ansambli yordamida O‘zbekistonning qadimgi shahriston va manzilgohlari uchun yillik va 4 fasllik iqlim, suv resurslari hamda qishloq xo‘jaligi hosildorligini qayta tiklaydi.</p>
    <div style="display:flex; flex-wrap:wrap; gap:12px; align-items:center;">
      <button class="hero-btn" onclick="openAnalysis()" data-t="btn_launch">Tahlil Platformasiga O‘tish →</button>
      <button type="button" onclick="openSourcesView()" style="width:auto; background:rgba(255,255,255,.16); border:1px solid rgba(255,255,255,.35); color:#fff; font-size:14.5px; font-weight:600; padding:13px 22px; border-radius:10px;" data-t="btn_sources">Ochiq Ma’lumot Manbalari (7 ta) →</button>
    </div>
  </div>

  <div class="feat-grid">
    <div class="feat-card">
      <h4 data-t="f1_t">1. Multi-Proxy &amp; Top-3 ML Ansambl</h4>
      <p data-t="f1_d">Random Forest, Gradient Boosting va Gaussian Process algoritmlari asosida o‘rtacha havo harorati (±σ aniqlik bilan) va real his qilinadigan haroratni hisoblaydi.</p>
    </div>
    <div class="feat-card">
      <h4 data-t="f2_t">2. 4 Fasl Extremum Rekonstruksiyasi</h4>
      <p data-t="f2_d">ERA5-Land bazasi asosida Qish, Bahor, Yoz va Kuz fasllari uchun minimal (T_min), o‘rtacha va maksimal (T_max) harorat hamda issiq/sovuq to‘lqinlarni modellashtiradi.</p>
    </div>
    <div class="feat-card">
      <h4 data-t="f3_t">3. Self-Healing Tuproq &amp; Daryo Havzasi</h4>
      <p data-t="f3_d">ISRIC SoilGrids 2.0 tuproq boniteti (0–100) va GloFAS daryo suv sarfi (m³/s) hamda FAO EcoCrop bo‘yicha bug‘doy, arpa, tariq va paxta mosligini baholaydi.</p>
    </div>
    <div class="feat-card">
      <h4 data-t="f4_t">4. Ochiq Yodgorliklar Bazasi &amp; Qiyoslash</h4>
      <p data-t="f4_d">OpenStreetMap va Wikidata’dan yuklangan O‘zbekiston yodgorliklari ro‘yxatidan bir nechta vohani tanlab, barcha iqlimiy va agroekologik ko‘rsatkichlarni yonma-yon solishtiradi.</p>
    </div>
  </div>

  <div class="card" style="margin-top:22px;">
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:8px;">
      <h3 style="margin:0; font-size:17px; color:#0f172a;" data-t="wfb_title">Komment va Izohlar (Ma’lumotlarni Boyitish Bo‘yicha Takliflar)</h3>
      <span style="font-size:12px; background:#fef3c7; color:#92400e; padding:3px 10px; border-radius:12px; font-weight:600;" data-t="wfb_badge">O‘quv-Amaliyot Platformasi</span>
    </div>
    <p style="margin:0 0 12px 0; font-size:13px; color:#475569;" data-t="wfb_desc">Ushbu o‘quv-amaliyot loyihasi bo‘yicha fikrlaringiz, yangi yodgorlik koordinatalari yoki ma’lumotlarni boyitish bo‘yicha komment yozib qoldiring:</p>
    <div style="display:grid; grid-template-columns: 1fr 1fr; gap:10px; margin-bottom:10px;">
      <div>
        <label data-t="lbl_author">Ismingiz / Lavozimingiz</label>
        <input id="wFbAuthor" placeholder="Ismingizni kiriting...">
      </div>
      <div>
        <label data-t="lbl_wcat">Mavzu / Yo‘nalish</label>
        <select id="wFbCategory">
          <option value="Umumiy komment / Fikr" data-t="cat_w1">Umumiy komment va baholash</option>
          <option value="Yangi yodgorlik qo‘shish" data-t="cat_w2">Yangi arxeologik yodgorlik qo‘shish</option>
          <option value="Paleoiqlim va Proksi ma’lumotlar" data-t="cat_w3">Paleoiqlim va arxeobotanik ma’lumotlar</option>
          <option value="Texnik va ilmiy taklif" data-t="cat_w4">Texnik va ilmiy taklif</option>
        </select>
      </div>
    </div>
    <div style="margin-bottom:10px;">
      <label data-t="lbl_wtext">Komment / Izoh matni</label>
      <textarea id="wFbText" rows="3" placeholder="Kommentingizni shu yerga yozing..."></textarea>
    </div>
    <button type="button" onclick="submitWelcomeFeedback()" id="wFbBtn" style="width:auto; background:#0f766e; padding:10px 20px;" data-t="btn_wfb">Komment Qoldirish</button>
    <div id="wFbList" style="margin-top:16px; display:flex; flex-direction:column; gap:10px;"></div>
  </div>

  <div style="margin-top:18px; padding:14px 18px; background:#fff; border:1px solid #e2e8f0; border-radius:12px; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; font-size:12.5px; color:#475569;">
    <div>
      <b style="color:#0f172a;" data-t="auth_lbl">Muallif / Tadqiqotchi:</b> <span style="color:#1e293b; font-weight:600;">Jamshidjon Kholdorov</span>
      <span style="margin:0 8px; color:#cbd5e1;">•</span>
      <span data-t="auth_role">Arxeometriya, Paleoiqlim va Agroekologiya (O‘quv-Amaliyot Loyihasi)</span>
    </div>
    <div style="font-size:12px; color:#64748b;" data-t="auth_note">UzPaleoClim • Ochiq Ilmiy va O‘quv-Amaliyot Platformasi</div>
  </div>
</div>

"""
    code = code[:start_w] + restored_welcome + code[end_w:]

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)
print("OK: Izohlar bo'limi, kartochkalar va muallif ma'lumoti qayta tiklandi!")

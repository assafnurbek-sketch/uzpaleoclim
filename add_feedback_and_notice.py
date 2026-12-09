with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

# 1. O'quv amaliyot banneri (welcomeView va analysisView uchun)
notice_html = """<div style="background:#fffbeb; border:1px solid #fde68a; border-left:5px solid #f59e0b; border-radius:10px; padding:12px 16px; margin-bottom:16px; font-size:13px; color:#78350f; display:flex; align-items:center; gap:10px;">
  <span style="font-size:18px;">🎓</span>
  <div>
    <b>O‘quv-Amaliyot Loyihasi Eslatmasi:</b> Ushbu veb-platforma arxeometriya, paleoiqlim va agroekologiya yo‘nalishidagi <b>o‘quv-amaliyot (ilmiy-tadqiqot mashg‘uloti)</b> doirasida ishlab chiqilgan bo‘lib, ma’lumotlar bazasini yanada boyitish uchun taklif va mulohazalar ochiq.
  </div>
</div>
"""

code = code.replace('<div id="welcomeView">\n  <div class="hero">', '<div id="welcomeView">\n  ' + notice_html + '  <div class="hero">')
code = code.replace('<div class="container" id="analysisView" style="display:none;">\n  <div class="header"', '<div class="container" id="analysisView" style="display:none;">\n  ' + notice_html + '  <div class="header"')

# 2. Izohlar va takliflar bo'limi (analysisView oxiriga va welcomeView ostiga ham qo'shish)
feedback_ui = """  <div class="card" id="feedbackSection">
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:8px;">
      <h3 style="margin:0; font-size:16px; color:#0f172a;">Ma’lumotlarni Boyitish Bo‘yicha Takliflar va Izohlar</h3>
      <span style="font-size:12px; background:#fef3c7; color:#92400e; padding:3px 10px; border-radius:12px; font-weight:600;">O‘quv-Amaliyot Hamkorligi</span>
    </div>
    <p style="margin:0 0 14px 0; font-size:13px; color:#475569;">
      Yangi arxeologik yodgorlik koordinatalari, mahalliy tuproq/gidrologiya ma’lumotlari yoki platformani takomillashtirish bo‘yicha takliflaringizni qoldiring (barcha izohlar bazada saqlanadi):
    </p>

    <div style="display:grid; grid-template-columns: 1fr 1fr; gap:10px; margin-bottom:10px;">
      <div>
        <label>Ismingiz / Lavozimingiz</label>
        <input id="fbAuthor" placeholder="Masalan: Tadqiqotchi / Talaba">
      </div>
      <div>
        <label>Taklif yo‘nalishi</label>
        <select id="fbCategory">
          <option value="Yangi yodgorlik qo‘shish">Yangi arxeologik yodgorlik koordinatasi</option>
          <option value="Paleoiqlim va Proksi ma’lumotlar">Paleoiqlim / Daraxt halqalari / Palinologiya</option>
          <option value="Tuproq va Daryo havzasi">Tuproq boniteti va Suv resurslari</option>
          <option value="Interfeys va Tahlil metodikasi">Interfeys va Tahlil metodikasi bo‘yicha taklif</option>
        </select>
      </div>
    </div>

    <div style="margin-bottom:10px;">
      <label>Taklif yoki izoh matni</label>
      <textarea id="fbText" rows="3" placeholder="Ma’lumotlarni boyitish bo‘yicha fikr va takliflaringizni shu yerga yozing..." style="width:100%; padding:9px 10px; border:1px solid #cbd5e1; border-radius:8px; font-size:13px; font-family:inherit; box-sizing:border-box;"></textarea>
    </div>

    <button type="button" onclick="submitFeedback()" id="fbBtn" style="width:auto; background:#1d4ed8; padding:9px 18px;">Taklifni Saqlash</button>

    <div id="fbList" style="margin-top:16px; display:flex; flex-direction:column; gap:10px;"></div>
  </div>
</div>"""

# analysisView yopilishidan oldin joylashtirish
target_close = """      <div style="overflow-x:auto;">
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
</div>"""

code = code.replace(target_close, target_close[:-6] + "\n" + feedback_ui)

# 3. Frontend JS funksiyalari (loadFeedback va submitFeedback)
fb_js = """
async function loadFeedback() {
  try {
    const resp = await fetch("/api/feedback");
    const items = await resp.json();
    const box = document.getElementById("fbList");
    if (!box) return;
    if (!items.length) {
      box.innerHTML = '<div style="font-size:12.5px; color:#64748b; font-style:italic;">Hozircha takliflar kiritilmagan. Birinchi bo‘lib fikr qoldiring!</div>';
      return;
    }
    box.innerHTML = items.map(it => `
      <div style="background:#f8fafc; border:1px solid #e2e8f0; border-left:4px solid #0f766e; border-radius:8px; padding:11px 14px;">
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:4px; flex-wrap:wrap; gap:6px;">
          <div><b style="font-size:13px; color:#0f172a;">${it.author}</b> <span style="font-size:11px; background:#e0f2fe; color:#0369a1; padding:2px 8px; border-radius:10px; margin-left:6px;">${it.category}</span></div>
          <span style="font-size:11.5px; color:#64748b;">${it.created_at}</span>
        </div>
        <div style="font-size:13px; color:#334155; line-height:1.5; white-space:pre-wrap;">${it.text}</div>
      </div>
    `).join("");
  } catch (e) {}
}

async function submitFeedback() {
  const author = (document.getElementById("fbAuthor").value || "Anonim tadqiqotchi").trim();
  const category = document.getElementById("fbCategory").value;
  const text = document.getElementById("fbText").value.trim();
  if (!text) { alert("Iltimos, taklif yoki izoh matnini kiriting."); return; }

  const btn = document.getElementById("fbBtn");
  btn.disabled = true; btn.innerText = "Saqlanmoqda...";
  try {
    const resp = await fetch("/api/feedback", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ author, category, text })
    });
    if (resp.ok) {
      document.getElementById("fbText").value = "";
      await loadFeedback();
    }
  } catch (e) {
    alert("Saqlashda xatolik: " + e);
  } finally {
    btn.disabled = false; btn.innerText = "Taklifni Saqlash";
  }
}
"""

code = code.replace("function openAnalysis() {", fb_js + "\nfunction openAnalysis() {")
code = code.replace("renderCompareChips();\n    runAll();", "renderCompareChips();\n    loadFeedback();\n    runAll();")

# 4. Backend GET va POST /api/feedback endpointlari
backend_fb_get = """        elif parsed.path == "/api/feedback":
            os.makedirs("data", exist_ok=True)
            fb_path = "data/suggestions.json"
            items = []
            if os.path.exists(fb_path):
                with open(fb_path, "r", encoding="utf-8") as f:
                    items = json.load(f)
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps(items, ensure_ascii=False).encode("utf-8"))
"""

backend_fb_post = """
    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/feedback":
            import datetime
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            os.makedirs("data", exist_ok=True)
            fb_path = "data/suggestions.json"
            items = []
            if os.path.exists(fb_path):
                with open(fb_path, "r", encoding="utf-8") as f:
                    items = json.load(f)
            entry = {
                "author": str(body.get("author", "Anonim"))[:80],
                "category": str(body.get("category", "Umumiy"))[:80],
                "text": str(body.get("text", ""))[:1500],
                "created_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
            }
            items.insert(0, entry)
            with open(fb_path, "w", encoding="utf-8") as f:
                json.dump(items, f, ensure_ascii=False, indent=2)
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps({"ok": True}, ensure_ascii=False).encode("utf-8"))
"""

code = code.replace('        elif parsed.path == "/download":', backend_fb_get + '        elif parsed.path == "/download":')
code = code.replace('if __name__ == "__main__":', backend_fb_post + '\nif __name__ == "__main__":')

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)
print("OK: O'quv-amaliyot eslatmasi va doimiy saqlanuvchi takliflar bo'limi qo'shildi!")

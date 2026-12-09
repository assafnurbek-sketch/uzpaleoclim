with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

welcome_comment_ui = """  <div class="card" style="margin-top:22px;">
    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:8px;">
      <h3 style="margin:0; font-size:17px; color:#0f172a;">Komment va Izohlar (Ma’lumotlarni Boyitish Bo‘yicha Takliflar)</h3>
      <span style="font-size:12px; background:#fef3c7; color:#92400e; padding:3px 10px; border-radius:12px; font-weight:600;">O‘quv-Amaliyot Platformasi</span>
    </div>
    <p style="margin:0 0 12px 0; font-size:13px; color:#475569;">
      Ushbu o‘quv-amaliyot loyihasi bo‘yicha fikrlaringiz, yangi yodgorlik koordinatalari yoki ma’lumotlarni boyitish bo‘yicha komment yozib qoldiring:
    </p>

    <div style="display:grid; grid-template-columns: 1fr 1fr; gap:10px; margin-bottom:10px;">
      <div>
        <label>Ismingiz / Lavozimingiz</label>
        <input id="wFbAuthor" placeholder="Ismingizni kiriting...">
      </div>
      <div>
        <label>Mavzu / Yo‘nalish</label>
        <select id="wFbCategory">
          <option value="Umumiy komment / Fikr">Umumiy komment va baholash</option>
          <option value="Yangi yodgorlik qo‘shish">Yangi arxeologik yodgorlik qo‘shish</option>
          <option value="Paleoiqlim va Proksi ma’lumotlar">Paleoiqlim va arxeobotanik ma’lumotlar</option>
          <option value="Texnik va ilmiy taklif">Texnik va ilmiy taklif</option>
        </select>
      </div>
    </div>

    <div style="margin-bottom:10px;">
      <label>Komment / Izoh matni</label>
      <textarea id="wFbText" rows="3" placeholder="Kommentingizni shu yerga yozing..." style="width:100%; padding:9px 10px; border:1px solid #cbd5e1; border-radius:8px; font-size:13px; font-family:inherit; box-sizing:border-box;"></textarea>
    </div>

    <button type="button" onclick="submitWelcomeFeedback()" id="wFbBtn" style="width:auto; background:#0f766e; padding:10px 20px;">Komment Qoldirish</button>

    <div id="wFbList" style="margin-top:16px; display:flex; flex-direction:column; gap:10px;"></div>
  </div>
</div>"""

target_end_welcome = """    <div class="feat-card">
      <h4>4. Ochiq Yodgorliklar Bazasi &amp; Qiyoslash</h4>
      <p>OpenStreetMap va Wikidata’dan yuklangan O‘zbekiston yodgorliklari ro‘yxatidan bir nechta vohani tanlab, barcha iqlimiy va agroekologik ko‘rsatkichlarni yonma-yon solishtiradi.</p>
    </div>
  </div>
</div>"""

code = code.replace(target_end_welcome, target_end_welcome[:-6] + "\n" + welcome_comment_ui)

# loadFeedback ikkala ro'yxatni (fbList va wFbList) birga yangilaydigan qilish
old_load_fb = """    const box = document.getElementById("fbList");
    if (!box) return;
    if (!items.length) {
      box.innerHTML = '<div style="font-size:12.5px; color:#64748b; font-style:italic;">Hozircha takliflar kiritilmagan. Birinchi bo‘lib fikr qoldiring!</div>';
      return;
    }
    box.innerHTML = items.map(it => `"""

new_load_fb = """    const boxes = [document.getElementById("fbList"), document.getElementById("wFbList")].filter(Boolean);
    if (!boxes.length) return;
    if (!items.length) {
      boxes.forEach(b => b.innerHTML = '<div style="font-size:12.5px; color:#64748b; font-style:italic;">Hozircha kommentlar yozilmagan. Birinchi bo‘lib fikr qoldiring!</div>');
      return;
    }
    const htmlStr = items.map(it => `"""

code = code.replace(old_load_fb, new_load_fb)
code = code.replace('    `).join("");\n  } catch (e) {}', '    `).join("");\n    boxes.forEach(b => b.innerHTML = htmlStr);\n  } catch (e) {}')

welcome_submit_js = """
async function submitWelcomeFeedback() {
  const author = (document.getElementById("wFbAuthor").value || "Anonim foydalanuvchi").trim();
  const category = document.getElementById("wFbCategory").value;
  const text = document.getElementById("wFbText").value.trim();
  if (!text) { alert("Iltimos, komment matnini kiriting."); return; }

  const btn = document.getElementById("wFbBtn");
  btn.disabled = true; btn.innerText = "Saqlanmoqda...";
  try {
    const resp = await fetch("/api/feedback", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ author, category, text })
    });
    if (resp.ok) {
      document.getElementById("wFbText").value = "";
      await loadFeedback();
    }
  } catch (e) {
    alert("Saqlashda xatolik: " + e);
  } finally {
    btn.disabled = false; btn.innerText = "Komment Qoldirish";
  }
}

window.addEventListener("DOMContentLoaded", () => { loadFeedback(); });
"""

code = code.replace("async function submitFeedback() {", welcome_submit_js + "\nasync function submitFeedback() {")

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)
print("OK: Bosh sahifaga ham komment va izoh yozish qismi qo'shildi!")

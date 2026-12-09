with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

# Agar add_direct_pdf_download.py buzilgan matn qo'shgan bo'lsa, uni olib tashlash
start_helper = code.find("\ndef _escape_pdf_text(s):")
end_helper = code.find("\nclass Handler(")
if start_helper != -1 and end_helper != -1:
    code = code[:start_helper] + code[end_helper:]

start_route = code.find('if self.path == "/api/export_pdf":')
end_route = code.find('if self.path == "/api/feedback":')
if start_route != -1 and end_route != -1:
    code = code[:start_route] + code[end_route:]

# JS exportAllResultsPdf ni xavfsiz window.print hisobotiga qaytarish
js_s = code.find("async function exportAllResultsPdf()")
js_e = code.find("function downloadFullSessionJson()")
if js_s != -1 and js_e != -1:
    safe_pdf_js = """function exportAllResultsPdf() {
  const isEn = currentLang === "en";
  const hasSite = !!(lastAnalysisData && lastAnalysisData.ml_records && lastAnalysisData.ml_records.length);
  const hasCmp = !!(lastCompareData && lastCompareData.summary && lastCompareData.summary.length);
  const botHtml = document.getElementById("botOutputBox")?.innerHTML || "";
  const anomHtml = document.getElementById("anomalyListBox")?.innerHTML || "";
  if (!hasSite && !hasCmp) {
    alert(isEn ? "Run site analysis or comparison first." : "Avval kamida bitta tahlil yoki solishtirishni bajaring.");
    return;
  }
  const win = window.open("", "_blank");
  if (!win) return;
  win.document.write(`<!doctype html><html><head><meta charset="utf-8"><title>UzPaleoClim Report</title>
  <style>body{font-family:system-ui,sans-serif;margin:24px;color:#0f172a}h1{font-size:20px}pre{white-space:pre-wrap;background:#f8fafc;padding:12px;border-radius:8px}</style></head>
  <body><h1>UzPaleoClim Report</h1><div>${anomHtml}</div><div style="margin-top:12px">${botHtml}</div>
  <pre>${JSON.stringify({ site: hasSite ? lastAnalysisData.label : null, compare: hasCmp ? lastCompareData.summary : null }, null, 2)}</pre></body></html>`);
  win.document.close();
  win.focus();
  setTimeout(() => { try { win.print(); } catch (e) {} }, 250);
}

"""
    code = code[:js_s] + safe_pdf_js + code[js_e:]

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)
print("OK: Buzilgan qism tozalandi.")

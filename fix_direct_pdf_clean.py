with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

helper_code = '''
def _pdf_safe_str(val):
    s = "".join(ch if 32 <= ord(ch) < 127 else "-" for ch in str(val))
    return s.replace("\\\\", "\\\\\\\\").replace("(", "\\\\(").replace(")", "\\\\)")

def _make_pdf_bytes(lines):
    wrapped = []
    for ln in lines:
        t = str(ln)
        while len(t) > 92:
            wrapped.append(t[:92])
            t = t[92:]
        wrapped.append(t)

    per_page = 45
    pages = [wrapped[i:i + per_page] for i in range(0, max(len(wrapped), 1), per_page)]

    objs = []
    objs.append(b"1 0 obj\\n<< /Type /Catalog /Pages 2 0 R >>\\nendobj\\n")
    page_ids = []
    cont_ids = []
    oid = 4
    for _ in pages:
        page_ids.append(oid)
        cont_ids.append(oid + 1)
        oid += 2

    kids = " ".join(f"{p} 0 R" for p in page_ids)
    objs.append(f"2 0 obj\\n<< /Type /Pages /Kids [ {kids} ] /Count {len(page_ids)} >>\\nendobj\\n".encode("ascii"))
    objs.append(b"3 0 obj\\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\\nendobj\\n")

    for idx, plines in enumerate(pages):
        pid = page_ids[idx]
        cid = cont_ids[idx]
        s_list = ["BT", "/F1 10 Tf", "40 760 Td", "15 TL"]
        for l in plines:
            s_list.append(f"({_pdf_safe_str(l)}) Tj T*")
        s_list.append("ET")
        s_bytes = "\\n".join(s_list).encode("ascii", errors="replace")

        objs.append(
            f"{pid} 0 obj\\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {cid} 0 R >>\\nendobj\\n".encode("ascii")
        )
        objs.append(
            f"{cid} 0 obj\\n<< /Length {len(s_bytes)} >>\\nstream\\n".encode("ascii")
            + s_bytes
            + b"\\nendstream\\nendobj\\n"
        )

    out = bytearray(b"%PDF-1.4\\n")
    offsets = [0]
    for o in objs:
        offsets.append(len(out))
        out.extend(o)

    xref_at = len(out)
    out.extend(f"xref\\n0 {len(offsets)}\\n".encode("ascii"))
    out.extend(b"0000000000 65535 f \\n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \\n".encode("ascii"))

    out.extend(
        f"trailer\\n<< /Size {len(offsets)} /Root 1 0 R >>\\nstartxref\\n{xref_at}\\n%%EOF\\n".encode("ascii")
    )
    return bytes(out)
'''

if "def _make_pdf_bytes(" not in code:
    code = code.replace("class Handler(", helper_code + "\nclass Handler(", 1)

if 'if self.path == "/api/export_pdf":' not in code:
    target = 'if self.path == "/api/feedback":'
    branch = '''if self.path == "/api/export_pdf":
            lines = ["UzPaleoClim - Analytical Report"]
            site = payload.get("site_analysis") or {}
            if site and site.get("ml_records"):
                ml = site["ml_records"]
                avg_t = sum(r.get("Ensemble_T_C", 0) for r in ml) / len(ml)
                avg_p = sum(r.get("Ensemble_P_mm", 0) for r in ml) / len(ml)
                avg_q = sum(r.get("River_Q_m3s", 0) for r in ml) / len(ml)
                lines.append(f"Site: {site.get('label', '')} ({site.get('start', '')}-{site.get('end', '')} CE)")
                lines.append(f"Coords: {site.get('lat', '')}N, {site.get('lon', '')}E | Soil: {site.get('soil_score', '')}/100")
                lines.append(f"Mean T: {avg_t:.2f} C | Mean Precip: {avg_p:.1f} mm | Mean River Q: {avg_q:.1f} m3/s")
                for r in ml[:35]:
                    lines.append(
                        f"{r.get('year_CE')} CE | T:{r.get('Ensemble_T_C', 0):.2f}(+-{r.get('Uncertainty_C', 0):.2f}) | "
                        f"Feels:{r.get('Ensemble_Feels_C', 0):.2f} | P:{r.get('Ensemble_P_mm', 0):.1f}mm | "
                        f"Q:{r.get('River_Q_m3s', 0):.1f}m3/s | {r.get('Best_Crop', '')}"
                    )
            cmp_data = payload.get("multi_site_comparison") or {}
            if cmp_data and cmp_data.get("summary"):
                lines.append("")
                lines.append("Cross-Oasis Comparison:")
                for row in cmp_data["summary"]:
                    lines.append(
                        f"- {row.get('name')}: Soil {row.get('soil_score')}/100, T {row.get('avg_T_C')}C, "
                        f"P {row.get('avg_P_mm')}mm, Q {row.get('avg_River_Q')}m3/s, Crop {row.get('best_crop')}"
                    )
            for item in (payload.get("anomalies_summary") or []):
                lines.append("")
                lines.append(f"[Anomaly] {item}")
            bot_txt = (payload.get("bot_analysis_text") or "").strip()
            if bot_txt:
                lines.append("")
                lines.append("[Bot Analysis]")
                for ln in bot_txt.splitlines():
                    if ln.strip():
                        lines.append(ln.strip())

            pdf_bytes = _make_pdf_bytes(lines)
            self.send_response(200)
            self.send_header("Content-Type", "application/pdf")
            self.send_header("Content-Disposition", 'attachment; filename="uzpaleoclim_report.pdf"')
            self.send_header("Content-Length", str(len(pdf_bytes)))
            self.end_headers()
            self.wfile.write(pdf_bytes)
            return
        '''
    if target in code:
        code = code.replace(target, branch + target, 1)

s_idx = code.find("function exportAllResultsPdf()")
e_idx = code.find("function downloadFullSessionJson()")
direct_js = '''async function exportAllResultsPdf() {
  const isEn = currentLang === "en";
  const hasSite = !!(lastAnalysisData && lastAnalysisData.ml_records && lastAnalysisData.ml_records.length);
  const hasCmp = !!(lastCompareData && lastCompareData.summary && lastCompareData.summary.length);
  if (!hasSite && !hasCmp) {
    alert(isEn ? "Run site analysis or comparison first." : "Avval kamida bitta tahlil yoki solishtirishni bajaring.");
    return;
  }
  const botText = document.getElementById("botOutputBox")?.innerText?.trim() || "";
  const anomCards = Array.from(document.querySelectorAll("#anomalyListBox > div")).map(d => d.innerText.trim());
  const resp = await fetch("/api/export_pdf", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      site_analysis: lastAnalysisData || null,
      multi_site_comparison: lastCompareData || null,
      bot_analysis_text: botText,
      anomalies_summary: anomCards
    })
  });
  if (!resp.ok) {
    alert(isEn ? "PDF download failed." : "PDF faylni yuklab olishda xatolik yuz berdi.");
    return;
  }
  const blob = await resp.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "uzpaleoclim_report.pdf";
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

'''
if s_idx != -1 and e_idx != -1:
    code = code[:s_idx] + direct_js + code[e_idx:]

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)
print("OK: Print oynasisiz to'g'ridan-to'g'ri PDF yuklab olish ulandi!")

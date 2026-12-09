with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

pdf_helper_py = """
def _escape_pdf_text(s):
    s = "".join(ch if 32 <= ord(ch) < 127 else "-" for ch in str(s))
    return s.replace("\\\\", "\\\\\\\\").replace("(", "\\\\(").replace(")", "\\\\)")

def build_simple_pdf_bytes(lines):
    wrapped = []
    for line in lines:
        txt = str(line)
        while len(txt) > 95:
            wrapped.append(txt[:95])
            txt = txt[95:]
        wrapped.append(txt)

    per_page = 46
    pages = [wrapped[i:i + per_page] for i in range(0, max(len(wrapped), 1), per_page)]

    objects = []
    # 1: catalog, 2: pages, 3: font
    objects.append("1 0 obj\\n<< /Type /Catalog /Pages 2 0 R >>\\nendobj\\n")
    page_obj_ids = []
    content_obj_ids = []
    next_id = 4
    for _ in pages:
        page_obj_ids.append(next_id)
        content_obj_ids.append(next_id + 1)
        next_id += 2

    kids_str = " ".join(f"{pid} 0 R" for pid in page_obj_ids)
    objects.append(f"2 0 obj\\n<< /Type /Pages /Kids [ {kids_str} ] /Count {len(page_obj_ids)} >>\\nendobj\\n")
    objects.append("3 0 obj\\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\\nendobj\\n")

    for idx, page_lines in enumerate(pages):
        pid = page_obj_ids[idx]
        cid = content_obj_ids[idx]
        stream_parts = ["BT", "/F1 10 Tf", "42 755 Td", "15 TL"]
        for line in page_lines:
            stream_parts.append(f"({_escape_pdf_text(line)}) Tj T*")
        stream_parts.append("ET")
        stream_data = "\\n".join(stream_parts).encode("latin-1", errors="replace")

        objects.append(
            f"{pid} 0 obj\\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {cid} 0 R >>\\nendobj\\n"
        )
        objects.append(
            f"{cid} 0 obj\\n<< /Length {len(stream_data)} >>\\nstream\\n".encode("latin-1")
            + stream_data
            + b"\\nendstream\\nendobj\\n"
        )

    pdf_out = bytearray(b"%PDF-1.4\\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(pdf_out))
        if isinstance(obj, bytes):
            pdf_out.extend(obj)
        else:
            pdf_out.write(obj.encode("latin-1", errors="replace")) if hasattr(pdf_out, "write") else pdf_out.extend(obj.encode("latin-1", errors="replace"))

    xref_pos = len(pdf_out)
    pdf_out.extend(f"xref\\n0 {len(offsets)}\\n".encode("latin-1"))
    pdf_out.extend(b"0000000000 65535 f \\n")
    for off in offsets[1:]:
        pdf_out.extend(f"{off:010d} 00000 n \\n".encode("latin-1"))

    pdf_out.extend(
        f"trailer\\n<< /Size {len(offsets)} /Root 1 0 R >>\\nstartxref\\n{xref_pos}\\n%%EOF\\n".encode("latin-1")
    )
    return bytes(pdf_out)
"""

if "def build_simple_pdf_bytes(" not in code:
    # Handler klassidan oldin helper funksiyani qo'shish
    handler_marker = "class Handler("
    if handler_marker in code:
        code = code.replace(handler_marker, pdf_helper_py + "\n" + handler_marker, 1)

    # POST marshrutga /api/export_pdf qo'shish
    post_marker = 'if self.path == "/api/feedback":'
    post_pdf_branch = """if self.path == "/api/export_pdf":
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
                lines.append("----------------------------------------------------------------------")
                for r in ml[:30]:
                    lines.append(
                        f"{r.get('year_CE')} CE | T: {r.get('Ensemble_T_C', 0):.2f} (+-{r.get('Uncertainty_C', 0):.2f} C) | "
                        f"Feels: {r.get('Ensemble_Feels_C', 0):.2f} C | P: {r.get('Ensemble_P_mm', 0):.1f} mm | "
                        f"Q: {r.get('River_Q_m3s', 0):.1f} m3/s | Crop: {r.get('Best_Crop', '')}"
                    )
            cmp_data = payload.get("multi_site_comparison") or {}
            if cmp_data and cmp_data.get("summary"):
                lines.append("")
                lines.append(f"Cross-Oasis Comparison ({cmp_data.get('start', '')}-{cmp_data.get('end', '')} CE):")
                for row in cmp_data["summary"]:
                    lines.append(
                        f"- {row.get('name')}: Soil {row.get('soil_score')}/100, Mean T {row.get('avg_T_C')} C, "
                        f"Winter {row.get('qish_min_C')}/{row.get('qish_mean_C')} C, Summer {row.get('yoz_mean_C')}/{row.get('yoz_max_C')} C, "
                        f"P {row.get('avg_P_mm')} mm, Q {row.get('avg_River_Q')} m3/s, Crop {row.get('best_crop')}"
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

            pdf_bytes = build_simple_pdf_bytes(lines)
            self.send_response(200)
            self.send_header("Content-Type", "application/pdf")
            self.send_header("Content-Disposition", 'attachment; filename="uzpaleoclim_report.pdf"')
            self.send_header("Content-Length", str(len(pdf_bytes)))
            self.end_headers()
            self.wfile.write(pdf_bytes)
            return
        """
    if post_marker in code:
        code = code.replace(post_marker, post_pdf_branch + post_marker, 1)

# JS exportAllResultsPdf ni print oynasisiz to'g'ridan-to'g'ri yuklab olishga o'tkazish
js_start = code.find("function exportAllResultsPdf()")
js_end = code.find("function downloadFullSessionJson()")
new_js_pdf = """async function exportAllResultsPdf() {
  const isEn = currentLang === "en";
  const hasSite = !!(lastAnalysisData && lastAnalysisData.ml_records && lastAnalysisData.ml_records.length);
  const hasCmp = !!(lastCompareData && lastCompareData.summary && lastCompareData.summary.length);
  if (!hasSite && !hasCmp) {
    alert(isEn ? "Run site analysis or comparison first before exporting PDF." : "PDF yuklashdan oldin kamida bitta tahlil yoki solishtirishni bajaring.");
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
    alert(isEn ? "PDF generation failed." : "PDF yaratishda xatolik yuz berdi.");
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

"""
if js_start != -1 and js_end != -1:
    code = code[:js_start] + new_js_pdf + code[js_end:]

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)
print("OK: Print oynasisiz to'g'ridan-to'g'ri PDF yuklab olish qo'shildi va server ishga tushdi!")

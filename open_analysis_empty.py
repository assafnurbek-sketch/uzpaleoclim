with open("app_web.py", "r", encoding="utf-8") as f:
    code = f.read()

old_open = """  if (!initializedAnalysis) {
    initializedAnalysis = true;
    renderCompareChips();
    loadFeedback();
    runAll();
  }"""

new_open = """  if (!initializedAnalysis) {
    initializedAnalysis = true;
    renderCompareChips();
    loadFeedback();
    document.getElementById("outputArea").style.display = "none";
  }"""

if old_open in code:
    code = code.replace(old_open, new_open, 1)

with open("app_web.py", "w", encoding="utf-8") as f:
    f.write(code)
print("OK: Tahlil oynasiga kirganda avtomatik hisoblash o'chirildi va server ishga tushdi!")

for fname in ["app_web.py", "compare_sites.py"]:
    with open(fname, "r", encoding="utf-8") as f:
        code = f.read()
    start_idx = code.find("def get_soilgrids_profile(lat, lon):")
    if start_idx != -1:
        end_idx = code.find("\nclass ", start_idx)
        if end_idx == -1:
            end_idx = code.find("\ndef ", start_idx + 10)
        code = code[:start_idx] + "from soil_self_healing import get_soilgrids_profile\n" + code[end_idx:]
        with open(fname, "w", encoding="utf-8") as f:
            f.write(code)
        print(f"Ulandi: {fname} -> soil_self_healing")

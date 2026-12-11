#!/usr/bin/env python3
"""Syntax-check inline JavaScript in the served and standalone HTML documents."""
from __future__ import annotations

import ast
import re
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT_RE = re.compile(r"<script\\b[^>]*>([\\s\\S]*?)</script\\s*>", re.IGNORECASE)


def html_page_from_python(path: Path) -> str:
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            if any(isinstance(target, ast.Name) and target.id == "HTML_PAGE" for target in node.targets):
                value = ast.literal_eval(node.value)
                if isinstance(value, str):
                    return value
    raise RuntimeError(f"HTML_PAGE string assignment not found in {path}")


def check_script(label: str, source: str) -> list[str]:
    source = source.strip()
    if not source:
        return []
    with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8") as handle:
        handle.write(source)
        handle.flush()
        result = subprocess.run(
            ["node", "--check", handle.name],
            capture_output=True,
            text=True,
            check=False,
        )
    if result.returncode == 0:
        return []
    return [f"{label}:\\n{result.stderr.strip()}"]


def check_html(label: str, html: str) -> list[str]:
    errors: list[str] = []
    scripts = SCRIPT_RE.findall(html)
    if not scripts:
        errors.append(f"{label}: no inline script blocks were found")
    for index, script in enumerate(scripts, start=1):
        errors.extend(check_script(f"{label} inline script #{index}", script))
    return errors


def main() -> int:
    node = subprocess.run(["node", "--version"], capture_output=True, text=True)
    if node.returncode != 0:
        print("Node.js is required for JavaScript syntax tests.", file=sys.stderr)
        return 2

    app_html = html_page_from_python(ROOT / "app_web.py")
    frontend_html = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    errors = check_html("app_web.py HTML_PAGE", app_html)
    errors.extend(check_html("frontend/index.html", frontend_html))
    errors.extend(check_script(
        "frontend/uzp_sidebar.js",
        (ROOT / "frontend" / "uzp_sidebar.js").read_text(encoding="utf-8"),
    ))

    if errors:
        print("\\n\\n".join(errors), file=sys.stderr)
        return 1
    print(
        f"JavaScript syntax OK: {len(SCRIPT_RE.findall(app_html))} served HTML scripts, "
        f"{len(SCRIPT_RE.findall(frontend_html))} frontend HTML scripts, "
        "and sidebar JavaScript."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

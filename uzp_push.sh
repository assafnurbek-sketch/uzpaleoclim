#!/usr/bin/env bash
set -euo pipefail

MSG="${1:-Update UzPaleoClim}"
cd "$HOME/paleo_climate"

if [ -z "${GH_TOKEN:-}" ] && [ -f "$HOME/.zshrc" ]; then
  TOKEN_LINE="$(grep -E '^export GH_TOKEN=' "$HOME/.zshrc" | tail -n 1 || true)"
  if [ -n "$TOKEN_LINE" ]; then
    eval "$TOKEN_LINE"
  fi
fi

python3 -m py_compile app_web.py
git add -A

if ! git diff --cached --quiet; then
  git commit -m "$MSG"
else
  echo "Yangi commit talab qilinmaydigan holat (working tree clean or already committed)."
fi

if [ -n "${GH_TOKEN:-}" ]; then
  git push "https://assafnurbek-sketch:${GH_TOKEN}@github.com/assafnurbek-sketch/uzpaleoclim.git" main
else
  echo "XATO: GH_TOKEN topilmadi. Avval export GH_TOKEN=\"...\" qiling."
  exit 1
fi

echo "PUSH_OK -> $MSG"

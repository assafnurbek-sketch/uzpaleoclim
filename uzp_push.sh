#!/usr/bin/env bash
set -euo pipefail

MSG="${1:-Update UzPaleoClim}"
cd "$HOME/paleo_climate"

python3 -m py_compile app_web.py
git status -s
git add -A

if git diff --cached --quiet; then
  echo "Yangi o'zgarish topilmadi (nothing to commit)."
  exit 0
fi

git commit -m "$MSG"

if [ -n "${GH_TOKEN:-}" ]; then
  git push "https://assafnurbek-sketch:${GH_TOKEN}@github.com/assafnurbek-sketch/uzpaleoclim.git" main
else
  git push origin main
fi

echo "PUSH_OK -> $MSG"

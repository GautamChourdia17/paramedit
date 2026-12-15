#!/usr/bin/env bash
set -euo pipefail

echo "ParamEdit setup — Linux"
echo "Developer: Param Web Solutions"

if command -v apt-get >/dev/null 2>&1; then
  sudo apt-get update
  sudo apt-get install -y ffmpeg pandoc python3-pip python3-venv || true
elif command -v dnf >/dev/null 2>&1; then
  sudo dnf install -y ffmpeg pandoc python3-pip || true
else
  echo "Install ffmpeg (and optionally pandoc) with your package manager."
fi

python3 -m pip install --upgrade pip
python3 -m pip install 'paramedit[image,pdf,document,spreadsheet,presentation,web]'

echo "Local web UI: paramedit web  (optional: cd web/frontend && npm install && npm run dev)"
paramedit doctor || python3 -m paramedit doctor
echo "Done. One Skill. Unlimited Editing."

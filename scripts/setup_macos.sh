#!/usr/bin/env bash
set -euo pipefail

echo "ParamEdit setup — macOS (Apple Silicon friendly)"
echo "Developer: Param Web Solutions"

if ! command -v brew >/dev/null 2>&1; then
  echo "Homebrew not found. Install from https://brew.sh then re-run."
  exit 1
fi

brew install ffmpeg || true
brew install pandoc || true

python3 -m pip install --upgrade pip
python3 -m pip install 'paramedit[image,pdf,document,spreadsheet,presentation,web]'

echo
echo "Optional AI extras (heavier):"
echo "  pip install 'paramedit[image-ai,audio-ai,mcp]'"
echo
echo "Local web UI:"
echo "  paramedit web"
echo "  cd web/frontend && npm install && npm run dev"
echo
paramedit doctor || python3 -m paramedit doctor
echo "Done. One Skill. Unlimited Editing."

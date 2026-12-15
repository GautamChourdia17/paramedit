#!/usr/bin/env bash
# Install ParamEdit as a Claude Code project skill (directory name must match skill name).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TARGET="${1:-.claude/skills/paramedit}"

mkdir -p "$(dirname "$TARGET")"
rm -rf "$TARGET"
mkdir -p "$TARGET"

# Skill package: SKILL.md + progressive refs + scripts pointer.
cp "$ROOT/SKILL.md" "$TARGET/"
cp -R "$ROOT/references" "$TARGET/"
cp -R "$ROOT/scripts" "$TARGET/"
# Include package metadata for local editable installs from skill tree if desired.
cp "$ROOT/pyproject.toml" "$TARGET/" 2>/dev/null || true
cp "$ROOT/LICENSE" "$TARGET/" 2>/dev/null || true

echo "Installed Claude skill to: $TARGET"
echo "Also install the engine: pip install -e \"$ROOT[image,pdf,document,spreadsheet,presentation]\""

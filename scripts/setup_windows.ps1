Write-Host "ParamEdit setup — Windows"
Write-Host "Developer: Param Web Solutions"

if (Get-Command choco -ErrorAction SilentlyContinue) {
  choco install ffmpeg pandoc -y
} elseif (Get-Command winget -ErrorAction SilentlyContinue) {
  winget install --id Gyan.FFmpeg -e --accept-package-agreements --accept-source-agreements
} else {
  Write-Host "Install FFmpeg manually and ensure it is on PATH."
}

python -m pip install --upgrade pip
python -m pip install "paramedit[image,pdf,document,spreadsheet,presentation,web]"

Write-Host "Local web UI: paramedit web  (optional: cd web/frontend; npm install; npm run dev)"
paramedit doctor
Write-Host "Done. One Skill. Unlimited Editing."

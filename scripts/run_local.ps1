param(
  [switch]$Reinstall
)

$ErrorActionPreference = "Stop"

Set-Location $PSScriptRoot\..

if (-not (Test-Path ".venv")) {
  python -m venv .venv
}

& .\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
if ($Reinstall) {
  pip uninstall -y -r requirements.txt | Out-Null
}
pip install -r requirements.txt

python -m streamlit run streamlit_app.py


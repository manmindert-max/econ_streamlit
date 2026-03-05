$ErrorActionPreference = "Stop"

Set-Location $PSScriptRoot\..

python -m py_compile `
  .\streamlit_app.py `
  .\oil_gas_econ.py `
  .\econ_engine.py `
  .\econ_workbook.py `
  .\validate_against_example.py `
  .\validate_against_1m_capex_model.py

python .\validate_against_example.py
python .\validate_against_1m_capex_model.py

Write-Host "Checks OK"


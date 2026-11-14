$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
try {
    $appPython = if (Test-Path -LiteralPath '.venv\Scripts\python.exe') {
        (Resolve-Path -LiteralPath '.venv\Scripts\python.exe').Path
    } else { 'python' }
    & $appPython -m streamlit run app.py --server.address 127.0.0.1
} finally { Pop-Location }

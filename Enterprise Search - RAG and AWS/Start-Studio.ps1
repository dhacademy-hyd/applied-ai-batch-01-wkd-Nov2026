[CmdletBinding()]
param([ValidateSet("mock","openrouter")][string]$Provider)

$ErrorActionPreference = "Stop"
$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
$backend = Join-Path $PSScriptRoot "backend"
$frontend = Join-Path $PSScriptRoot "frontend"
if (-not (Test-Path -LiteralPath $python) -or -not (Test-Path -LiteralPath (Join-Path $frontend "node_modules\vite"))) {
    throw "Complete the Windows installation in README.md before starting the studio."
}
if ($Provider) { $env:COPILOT_PROVIDER = $Provider }
Push-Location $backend
try {
    & $python -m copilot.index
    if ($LASTEXITCODE -ne 0) { throw "Ingestion failed. Check the provider and backend configuration." }
    $api = Start-Process -FilePath $python -ArgumentList "-m","uvicorn","copilot.api:app","--host","127.0.0.1","--port","8000" -WorkingDirectory $backend -WindowStyle Hidden -PassThru
    try {
        $ready = $false
        for ($attempt = 0; $attempt -lt 60; $attempt++) {
            if ($api.HasExited) { throw "FastAPI stopped at startup. Check port 8000 or run it in a separate terminal." }
            try {
                $null = Invoke-RestMethod "http://127.0.0.1:8000/api/workspace" -TimeoutSec 2
                $ready = $true
                break
            } catch { Start-Sleep -Milliseconds 500 }
        }
        if (-not $ready) { throw "FastAPI did not become ready on port 8000." }
        Set-Location $frontend
        npm.cmd run dev -- --port 5173 --strictPort
    } finally {
        if (-not $api.HasExited) { Stop-Process -Id $api.Id }
    }
} finally {
    Pop-Location
}

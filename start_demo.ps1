# Clean demo start: fresh database, backend running, six sample incidents loaded.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue) {
    throw "Port 8000 is already in use. Close the old server window first."
}

Remove-Item sentinel.db -ErrorAction SilentlyContinue
$py = Join-Path $PSScriptRoot "venv\Scripts\python.exe"

Start-Process $py -ArgumentList "-m", "uvicorn", "backend.app.main:app", "--port", "8000" -WorkingDirectory $PSScriptRoot

$ready = $false
for ($i = 0; $i -lt 30; $i++) {
    try {
        Invoke-RestMethod http://127.0.0.1:8000/health | Out-Null
        $ready = $true
        break
    } catch {
        Start-Sleep -Seconds 1
    }
}
if (-not $ready) { throw "Backend did not start within 30 seconds." }

& $py -m pipeline.loop
Write-Host "Demo ready: http://127.0.0.1:8000/docs  (backend runs in the other window)"
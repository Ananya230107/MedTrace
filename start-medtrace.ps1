$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root

$backend = Start-Process -FilePath ".\.venv\Scripts\python.exe" `
    -ArgumentList "-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory $root `
    -PassThru

Set-Location (Join-Path $root "frontend")
$frontend = Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run", "dev", "--", "--host", "127.0.0.1" `
    -WorkingDirectory (Join-Path $root "frontend") `
    -PassThru

Start-Sleep -Seconds 3
Start-Process "http://127.0.0.1:5173/"

Write-Host "MedTrace frontend: http://127.0.0.1:5173/"
Write-Host "MedTrace backend:  http://127.0.0.1:8000/docs"
Write-Host "Press Ctrl+C to stop this launcher."

try {
    Wait-Process -Id $backend.Id, $frontend.Id
}
finally {
    Stop-Process -Id $backend.Id -ErrorAction SilentlyContinue
    Stop-Process -Id $frontend.Id -ErrorAction SilentlyContinue
}

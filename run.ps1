param([switch]$NoReload)
$ErrorActionPreference = 'Stop'
$python = Join-Path $PSScriptRoot 'crawler\env\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Python environment missing. See readme.md.'
}
try {
    $response = Invoke-WebRequest 'http://127.0.0.1:8000/api/products?limit=1' -TimeoutSec 3
    if ($response.StatusCode -eq 200) {
        Write-Host 'Mira Fashion is running at http://127.0.0.1:8000/. Restart the server if newly added API routes return Not Found.'
        return
    }
}
catch {
    # The server is not responding. Uvicorn will report a port conflict if another app owns it.
}
Push-Location -LiteralPath $PSScriptRoot
try {
    $options = @('-m', 'uvicorn', 'backend.app.main:app', '--host', '127.0.0.1', '--port', '8000')
    if (-not $NoReload) { $options += @('--reload', '--reload-dir', 'backend/app') }
    & $python @options
}
finally {
    Pop-Location
}

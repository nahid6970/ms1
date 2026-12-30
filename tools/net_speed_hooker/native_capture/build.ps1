$ErrorActionPreference = "Stop"
Push-Location $PSScriptRoot
try {
    cargo build --release
    $dll = Join-Path $PSScriptRoot "target\release\netguard_capture.dll"
    if (Test-Path $dll) {
        Write-Host "[OK] Built $dll" -ForegroundColor Green
    } else {
        Write-Error "Build finished but DLL not found at $dll"
    }
} finally {
    Pop-Location
}
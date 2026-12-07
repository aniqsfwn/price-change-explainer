# Builds dist\PriceChangeExplainer (PyInstaller) and build\PriceChangeExplainer-Setup-<version>.exe (Inno Setup).
# Run from the repository root on Windows:  powershell -ExecutionPolicy Bypass -File installer\build.ps1
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)

if (-not (Test-Path .venv\Scripts\python.exe)) { python -m venv .venv }
.venv\Scripts\python -m pip install -q -r requirements-build.txt
.venv\Scripts\python -m PyInstaller installer\pce.spec --distpath dist --workpath build\pyinstaller --noconfirm

$iscc = @(
    "$env:LOCALAPPDATA\Programs\Inno Setup 7\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe",
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 7\ISCC.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { throw "Inno Setup (ISCC.exe) not found. Install it from https://jrsoftware.org/isdl.php" }
& $iscc installer\setup.iss
if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed" }

# The installer must never carry a key or a .env file.
$leaks = Get-ChildItem dist -Recurse -File | Where-Object { $_.Name -eq ".env" -or $_.Name -eq "settings.json" }
if ($leaks) { throw "Secret-looking files in the build: $($leaks.FullName -join ', ')" }
Write-Host "Installer: build\PriceChangeExplainer-Setup-*.exe"

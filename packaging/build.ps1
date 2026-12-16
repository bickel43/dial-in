<#
  Builds the Windows installer: dist\Dial-in-Setup-<version>.exe and a portable zip.
  Needs: Python 3.10+, Node 20+, and Inno Setup 6 or 7 (https://jrsoftware.org/isinfo.php) for the installer.
  Run from anywhere:  powershell -ExecutionPolicy Bypass -File packaging\build.ps1
  Options: -SkipUi (use the committed app\web build), -NoInstaller (exe + zip only), -Iscc <path to ISCC.exe>
#>
param([switch]$SkipUi, [switch]$NoInstaller, [string]$Iscc = "", [string]$AppUrl = "")
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Push-Location $Root
try {
    $Version = (python packaging\version_info.py).Trim()
    Write-Host "Dial-in $Version" -ForegroundColor Cyan

    if (-not $SkipUi) {
        Write-Host "Building the interface..."
        Push-Location ui
        npm ci --no-audit --no-fund; if ($LASTEXITCODE) { throw "npm ci failed" }
        npm run build; if ($LASTEXITCODE) { throw "UI build failed" }
        Pop-Location
    }

    $Venv = Join-Path $Root ".build-venv"
    if (-not (Test-Path "$Venv\Scripts\python.exe")) { python -m venv $Venv }
    & "$Venv\Scripts\python.exe" -m pip install -q -r packaging\requirements-build.txt
    if (-not (Test-Path packaging\dial-in.ico)) { & "$Venv\Scripts\python.exe" packaging\make_icon.py }

    Write-Host "Bundling the app..."
    & "$Venv\Scripts\pyinstaller.exe" --noconfirm --clean --distpath dist --workpath build packaging\dial-in.spec
    if ($LASTEXITCODE) { throw "PyInstaller failed" }

    $Zip = "dist\Dial-in-$Version-portable.zip"
    if (Test-Path $Zip) { Remove-Item $Zip }
    Compress-Archive -Path dist\Dial-in -DestinationPath $Zip
    Write-Host "Portable build: $Zip"

    if ($NoInstaller) { return }
    if (-not $Iscc) {
        $cands = foreach ($v in 7, 6) { "${env:ProgramFiles(x86)}\Inno Setup $v\ISCC.exe"; "$env:ProgramFiles\Inno Setup $v\ISCC.exe"; "$env:LOCALAPPDATA\Programs\Inno Setup $v\ISCC.exe" }
        $Iscc = $cands | Where-Object { Test-Path $_ } | Select-Object -First 1
        if (-not $Iscc) { $Iscc = (Get-Command iscc -ErrorAction SilentlyContinue).Source }
    }
    if (-not $Iscc) { throw "Inno Setup not found. Install it from https://jrsoftware.org/isdl.php, pass -Iscc, or use -NoInstaller." }
    Write-Host "Building the installer..."
    & $Iscc /Q "/DAppVersion=$Version" "/DAppURL=$AppUrl" packaging\installer.iss
    if ($LASTEXITCODE) { throw "Inno Setup failed" }
    Write-Host "Installer: dist\Dial-in-Setup-$Version.exe" -ForegroundColor Green
}
finally { Pop-Location }

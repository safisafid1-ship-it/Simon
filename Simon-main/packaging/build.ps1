# بناء SimMon.exe ثم SimMon_Setup.exe على Windows (PowerShell).
# المتطلبات: Python 3.12 (64-bit) + Inno Setup 6 (iscc.exe). مترجم C يحمّله Nuitka تلقائياً (MinGW64).
param(
  [string]$Version = "1.0.0",
  [ValidateSet("nuitka", "pyinstaller")][string]$Tool = "nuitka",
  [switch]$SkipInstaller
)
$ErrorActionPreference = "Stop"
function Exec([scriptblock]$cmd) { & $cmd; if ($LASTEXITCODE -ne 0) { throw "فشل الأمر: $cmd" } }

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$Venv = Join-Path $Root ".buildenv"
if (-not (Test-Path $Venv)) { Exec { python -m venv $Venv } }
$Py = Join-Path $Venv "Scripts\python.exe"
Exec { & $Py -m pip install --upgrade pip }
Exec { & $Py -m pip install -r requirements.txt }
Exec { & $Py -m pip install -r packaging\requirements-build.txt }

Write-Host "== اختبارات المصدر =="
Exec { & $Py -m unittest discover -s tests }

$Dist = Join-Path $Root "dist\SimMon"
if (Test-Path $Dist) { Remove-Item $Dist -Recurse -Force }
$env:PYTHONPATH = $Root

if ($Tool -eq "nuitka") {
  Write-Host "== Nuitka (standalone) =="
  $icon = @()
  if (Test-Path "packaging\simmon.ico") { $icon = @("--windows-icon-from-ico=packaging\simmon.ico") }
  Exec { & $Py -m nuitka --standalone --assume-yes-for-downloads --mingw64 `
      --output-dir=build\nuitka --output-filename=SimMon.exe `
      --windows-console-mode=force `
      --include-package=simmon --include-package=huawei_lte_api `
      --include-package=serial --include-package=openpyxl `
      --include-data-dir=packaging\defaults\config=defaults\config `
      --company-name=SimMon --product-name=SimMon `
      --file-version="$Version.0" --product-version="$Version.0" `
      @icon packaging\simmon_app.py }
  New-Item -ItemType Directory -Force -Path (Split-Path $Dist) | Out-Null
  Copy-Item "build\nuitka\simmon_app.dist" $Dist -Recurse
} else {
  Write-Host "== PyInstaller (احتياطي) =="
  Exec { & $Py -m PyInstaller --noconfirm --distpath dist --workpath build\pyi packaging\simmon.spec }
}

if (-not (Test-Path (Join-Path $Dist "SimMon.exe"))) { throw "SimMon.exe لم يُنتَج" }
if ($SkipInstaller) { Write-Host "تم: $Dist\SimMon.exe"; exit 0 }

Write-Host "== Inno Setup =="
$iscc = (Get-Command iscc.exe -ErrorAction SilentlyContinue).Source
if (-not $iscc) { $iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" }
if (-not (Test-Path $iscc)) { throw "Inno Setup 6 غير مثبت" }
Exec { & $iscc "/DAppVersion=$Version" "/DDistDir=$Dist" "/O$Root\dist" packaging\SimMon.iss }
Write-Host "تم: dist\SimMon_Setup.exe"

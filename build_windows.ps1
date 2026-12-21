# build_windows.ps1 - build Fokus.exe dan taruh di download\windows\
# Jalankan dari PowerShell:  .\build_windows.ps1
Set-Location $PSScriptRoot

Write-Host '== Install dependencies =='
python -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'pip gagal' }

Write-Host '== Bikin ikon =='
python tools/make_icon.py
if ($LASTEXITCODE -ne 0) { throw 'make_icon gagal' }

Write-Host '== Build pakai PyInstaller =='
python -m PyInstaller main.spec --noconfirm --clean
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller gagal' }

New-Item -ItemType Directory -Force download\windows | Out-Null
Copy-Item dist\Fokus.exe download\windows\Fokus.exe -Force

$mb = [math]::Round((Get-Item download\windows\Fokus.exe).Length / 1MB, 1)
Write-Host ''
Write-Host "Selesai. download\windows\Fokus.exe ($mb MB)"


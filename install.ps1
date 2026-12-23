# Installs Santa Peek for the current user. No admin rights needed.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$dir = Join-Path $env:LOCALAPPDATA 'SantaPeek'
$exe = Join-Path $dir 'SantaPeek.exe'
New-Item -ItemType Directory -Force $dir | Out-Null
Get-Process SantaPeek -ErrorAction SilentlyContinue | Stop-Process -Force
Invoke-WebRequest 'https://github.com/deviengeorge/santa-peek/releases/latest/download/SantaPeek.exe' -OutFile $exe -UseBasicParsing
$link = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Programs')) 'Santa Peek.lnk'))
$link.TargetPath = $exe
$link.Save()
Start-Process $exe
Write-Host "Santa Peek installed. Find it in the Start menu."

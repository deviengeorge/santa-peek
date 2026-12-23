# Installs Santa Peek for the current user. No admin rights needed.
# If Python with PySide6 and pycairo is already here, only the source is downloaded.
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$repo = 'https://github.com/deviengeorge/santa-peek'
$dir = Join-Path $env:LOCALAPPDATA 'SantaPeek'
New-Item -ItemType Directory -Force $dir | Out-Null
Get-Process SantaPeek -ErrorAction SilentlyContinue | Stop-Process -Force

function Find-Python {
    $check = "import sys, cairo, PySide6.QtWidgets; assert sys.version_info >= (3, 9); print(sys.executable)"
    foreach ($name in 'py', 'python', 'python3') {
        if (-not (Get-Command $name -ErrorAction SilentlyContinue)) { continue }
        try {
            $found = & { $ErrorActionPreference = 'SilentlyContinue'; & $name -c $check 2>$null }
            if ($LASTEXITCODE -eq 0 -and $found) {
                $windowless = Join-Path (Split-Path $found) 'pythonw.exe'  # no console window
                if (Test-Path $windowless) { return $windowless }
            }
        } catch { }
    }
}

$python = Find-Python
$link = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Programs')) 'Santa Peek.lnk'))
if ($python) {
    Write-Host "Found Python with the needed libraries: downloading only Santa Peek."
    $zip = Join-Path $dir 'source.zip'
    Invoke-WebRequest "$repo/archive/refs/heads/main.zip" -OutFile $zip -UseBasicParsing
    Expand-Archive $zip $dir -Force
    Remove-Item $zip
    $app = Join-Path $dir 'santa-peek-main\winapp.py'
    $link.TargetPath = $python
    $link.Arguments = "`"$app`""
} else {
    Write-Host "Downloading Santa Peek with everything it needs (about 40 MB)."
    $exe = Join-Path $dir 'SantaPeek.exe'
    Invoke-WebRequest "$repo/releases/latest/download/SantaPeek.exe" -OutFile $exe -UseBasicParsing
    $link.TargetPath = $exe
    $link.Arguments = ''
}
$link.Save()
if (-not $env:SANTA_NO_START) {
    if ($link.Arguments) { Start-Process $link.TargetPath $link.Arguments } else { Start-Process $link.TargetPath }
}
Write-Host "Santa Peek installed. Find it in the Start menu."

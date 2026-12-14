$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
# PyInstaller replaces the output directory. Protect any local changes.
if (Test-Path -LiteralPath 'dist/BuguPlayer/source') {
    foreach ($item in Get-ChildItem -LiteralPath 'dist/BuguPlayer/source' -Force) {
        $original = Join-Path 'app/source' $item.Name
        if ($item.PSIsContainer -or -not (Test-Path -LiteralPath $original -PathType Leaf) -or
            (Get-FileHash -LiteralPath $item.FullName).Hash -ne (Get-FileHash -LiteralPath $original).Hash) {
            throw "Build directory contains a modified library. Back it up before rebuilding."
        }
    }
}
if (-not (Test-Path env/Scripts/python.exe)) {
    python -m venv env
}
$python = '.\env\Scripts\python.exe'
& $python -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Installation failed" }
& $python -m PyInstaller --noconfirm --onedir --windowed --uac-admin --name BuguPlayer --icon app/bugu.ico --add-data 'app/ui;ui' --hidden-import webview.platforms.edgechromium --hidden-import webview.platforms.winforms --collect-all pythonnet --add-data 'app/bugu.ico;.' app/main.py
if ($LASTEXITCODE -ne 0) { throw "Build failed" }
& $python -B package.py
if ($LASTEXITCODE -ne 0) { throw "Packaging failed" }

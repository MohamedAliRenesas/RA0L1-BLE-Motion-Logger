# Builds "RA0L1 Motion Viewer.exe" into release\: one file with Python, Qt and the
# viewer inside, for people who don't want to set up Python.
#
#   powershell -ExecutionPolicy Bypass -File tools\build_exe.ps1
#
# Needs the .venv with requirements.txt installed (it includes PyInstaller).
# Rebuild after every code change, or the .exe keeps running the old code.
# PyInstaller's working files go to %TEMP%\ra0l1_viewer_build, not into this folder.

# No $ErrorActionPreference = "Stop": Windows PowerShell 5.1 would treat PyInstaller's
# normal progress messages (written to stderr) as errors. Each step's exit code is
# checked instead.
$root = Split-Path -Parent $PSScriptRoot      # gui_script (this script is in tools\)
$py = Join-Path $root ".venv\Scripts\python.exe"
$name = "RA0L1 Motion Viewer"
$work = Join-Path $env:TEMP "ra0l1_viewer_build"
$ico = Join-Path $work "chip.ico"
$built = Join-Path $work "dist\$name.exe"
$release = Join-Path $root "release"
$target = Join-Path $release "$name.exe"

if (-not (Test-Path $py)) {
    throw "No .venv at $py. Set it up first (see GUI_README.md)."
}

# Work from gui_script whatever the caller's current folder is: pytest picks its root
# folder from the current one, and the tests import the viewer's modules from it.
Push-Location $root
try {
    Write-Host "1/4 Running tests"
    & $py -m pytest -q --rootdir $root tests
    if ($LASTEXITCODE -ne 0) { throw "Tests failed; not building." }

    Write-Host "2/4 Drawing the icon"
    & $py tools\make_icon.py $ico
    if ($LASTEXITCODE -ne 0) { throw "make_icon.py failed." }

    Write-Host "3/4 Building with PyInstaller (takes a minute or two)"
    # --onefile:  a single .exe; it unpacks itself to a temp folder on each start
    # --windowed: no console window (so --help and option errors print nothing)
    & $py -m PyInstaller --noconfirm --clean --log-level WARN `
        --onefile --windowed --name $name --icon $ico `
        --paths $root --workpath $work --specpath $work --distpath (Join-Path $work "dist") `
        app.py
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed." }

    Write-Host "4/4 Copying the .exe into release\"
    try {
        New-Item -ItemType Directory -Path $release -Force -ErrorAction Stop | Out-Null
        Copy-Item -Path $built -Destination $target -Force -ErrorAction Stop
    }
    catch {
        throw "Could not replace $target. Is the viewer still open? Close it and run this again."
    }
}
finally {
    Pop-Location
}

$exe = Get-Item $target
Write-Host ("Built {0} ({1:N0} MB)" -f $exe.FullName, ($exe.Length / 1MB))

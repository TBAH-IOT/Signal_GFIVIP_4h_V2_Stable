param([string]$Python = 'python')
$ErrorActionPreference = 'Stop'
$taskVenv = Join-Path $PSScriptRoot '.venv'
$taskPython = Join-Path $taskVenv 'Scripts/python.exe'
if (-not (Test-Path -LiteralPath $taskPython)) {
    & $Python -m venv $taskVenv
    if ($LASTEXITCODE -ne 0) { throw 'Cannot create Python environment; use Python 3.11-3.13.' }
}
& $taskPython -m pip install -r (Join-Path $PSScriptRoot 'requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
& $taskPython (Join-Path $PSScriptRoot 'verify_release.py')
if ($LASTEXITCODE -ne 0) { throw 'Release verification failed.' }
Write-Host 'Ready. Run .\Run.ps1'

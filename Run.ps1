$ErrorActionPreference = 'Stop'
$taskPython = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $taskPython)) { throw 'Run .\Install.ps1 first.' }
& $taskPython (Join-Path $PSScriptRoot 'run_backtest.py') @args
exit $LASTEXITCODE

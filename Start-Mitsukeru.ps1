$ErrorActionPreference='Stop'
$packageRoot=$PSScriptRoot
$python=Join-Path $packageRoot 'runtime\python\python.exe'
& $python -B (Join-Path $packageRoot 'launch.py')

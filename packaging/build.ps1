param([string]$Python = "python")
$ErrorActionPreference='Stop'
$Python = (Get-Command $Python).Source
Push-Location (Join-Path $PSScriptRoot '..')
try {
    & $Python src/models.py
    if($LASTEXITCODE){throw 'Models unavailable'}
    & ./packaging/freeze.ps1 -Python $Python
    & $Python packaging/assets.py
    if($LASTEXITCODE){throw 'Staging failed'}
    & $Python packaging/archive.py
    if($LASTEXITCODE){throw 'Bundling failed'}
} finally { Pop-Location }

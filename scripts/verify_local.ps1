[CmdletBinding()]
param(
    [string]$WriteupPath = "artifacts/ctf-smoke-writeup.md",
    [switch]$SkipTests
)

$ErrorActionPreference = "Stop"

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$AgentRoot = Join-Path $RepoRoot "asimon-agent"
$CairnSrc = Join-Path $AgentRoot "cairn/src"

if (-not (Test-Path $AgentRoot)) {
    throw "asimon-agent directory not found: $AgentRoot"
}

if ([System.IO.Path]::IsPathRooted($WriteupPath)) {
    $ResolvedWriteupPath = $WriteupPath
} else {
    $ResolvedWriteupPath = Join-Path $AgentRoot $WriteupPath
}

$WriteupDir = Split-Path -Parent $ResolvedWriteupPath
if ($WriteupDir -and -not (Test-Path $WriteupDir)) {
    New-Item -ItemType Directory -Path $WriteupDir | Out-Null
}

Push-Location $AgentRoot
try {
    $env:PYTHONPATH = $CairnSrc

    if (-not $SkipTests) {
        Write-Host "[1/4] Running unit tests..."
        python -m unittest discover -s cairn/tests -v

        Write-Host "[2/4] Running compile check..."
        python -m compileall -q cairn/src/cairn/ctf cairn/src/cairn/server cairn/tests
    } else {
        Write-Host "[1/4] Unit tests skipped by -SkipTests."
        Write-Host "[2/4] Compile check skipped by -SkipTests."
    }

    Write-Host "[3/4] Running local CTF smoke..."
    python -m cairn.cli ctf-smoke --writeup-path $ResolvedWriteupPath

    Write-Host "[4/4] Checking writeup artifact..."
    $Writeup = Get-Content -Path $ResolvedWriteupPath -Raw
    if ($Writeup -notmatch "flag\{local_smoke_ok\}") {
        throw "Smoke writeup does not contain expected flag."
    }
    if ($Writeup -notmatch "## cr001 解题 Writeup") {
        throw "Smoke writeup does not contain expected writeup title."
    }

    Write-Host "OK: local deployment verification passed."
    Write-Host "Writeup: $ResolvedWriteupPath"
} finally {
    Pop-Location
}

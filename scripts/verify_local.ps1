[CmdletBinding()]
param(
    [string]$WriteupPath = "artifacts/ctf-smoke-writeup.md",
    [switch]$SkipTests
)

$ErrorActionPreference = "Stop"

function Invoke-CheckedPython {
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Arguments)
    python @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "python $($Arguments -join ' ') failed with exit code $LASTEXITCODE"
    }
}

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$AgentRoot = Join-Path $RepoRoot "asimon-agent"
$CairnSrc = Join-Path $AgentRoot "asimon/src"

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
        Write-Host "[1/5] Running unit tests..."
        Invoke-CheckedPython -m unittest discover -s asimon/tests -v

        Write-Host "[2/5] Running compile check..."
        Invoke-CheckedPython -m compileall -q asimon/src/asimon/ctf asimon/src/asimon/server asimon/tests
    } else {
        Write-Host "[1/5] Unit tests skipped by -SkipTests."
        Write-Host "[2/5] Compile check skipped by -SkipTests."
    }

    Write-Host "[3/5] Running local CTF smoke..."
    Invoke-CheckedPython -m asimon.cli ctf-smoke --writeup-path $ResolvedWriteupPath

    Write-Host "[4/5] Running built-in CTF scenario set..."
    $ScenarioOutput = python -m asimon.cli ctf-scenarios --summary 2>&1
    if ($LASTEXITCODE -ne 0) {
        $ScenarioOutput | Write-Host
        throw "ctf-scenarios failed with exit code $LASTEXITCODE"
    }
    $ScenarioOutput | Write-Host
    foreach ($ExpectedFlag in @("flag{direct_flag_ok}", "flag{robots_disclosure_ok}", "flag{source_hint_ok}")) {
        if (($ScenarioOutput -join "`n") -notmatch [regex]::Escape($ExpectedFlag)) {
            throw "Scenario output does not contain expected flag: $ExpectedFlag"
        }
    }

    Write-Host "[5/5] Checking writeup artifact..."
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

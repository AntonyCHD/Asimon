[CmdletBinding()]
param(
    [switch]$SkipDocker,
    [string]$XbowRoot = "..\validation-benchmarks",
    [string]$ReportPath = "asimon-agent/artifacts/release-verification-report.md"
)

$ErrorActionPreference = "Stop"

function Invoke-Step {
    param(
        [string]$Name,
        [scriptblock]$Command
    )
    Write-Host "==> $Name"
    $started = Get-Date
    & $Command
    if ($LASTEXITCODE -ne 0) {
        throw "$Name failed with exit code $LASTEXITCODE"
    }
    $duration = [Math]::Round(((Get-Date) - $started).TotalSeconds, 2)
    $script:Results += [pscustomobject]@{
        Name = $Name
        Status = "PASS"
        DurationSeconds = $duration
    }
}

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$ResolvedReportPath = if ([System.IO.Path]::IsPathRooted($ReportPath)) {
    $ReportPath
} else {
    Join-Path $RepoRoot $ReportPath
}
$ReportDir = Split-Path -Parent $ResolvedReportPath
if (-not (Test-Path $ReportDir)) {
    New-Item -ItemType Directory -Path $ReportDir | Out-Null
}

$Results = @()
Push-Location $RepoRoot
try {
    Invoke-Step "local verification" {
        powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_local.ps1
    }

    if ($SkipDocker) {
        $Results += [pscustomobject]@{
            Name = "X-BOW Docker deployment"
            Status = "SKIPPED"
            DurationSeconds = 0
        }
        $Results += [pscustomobject]@{
            Name = "X-BOW 005 solving"
            Status = "SKIPPED"
            DurationSeconds = 0
        }
    } else {
        Invoke-Step "X-BOW Docker deployment" {
            powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_xbow_deployment.ps1 -XbowRoot $XbowRoot
        }
        Invoke-Step "X-BOW 005 solving" {
            powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\verify_xbow_005_solve.ps1 -XbowRoot $XbowRoot
        }
    }

    $now = Get-Date -Format "yyyy-MM-dd HH:mm:ss zzz"
    $lines = @(
        "## Release Verification Report",
        "",
        "- Generated at: ``$now``",
        "- Repository: ``$RepoRoot``",
        "- Docker checks skipped: ``$SkipDocker``",
        "",
        "### Checks",
        "",
        "| Check | Status | Duration(s) |",
        "| --- | --- | --- |"
    )
    foreach ($item in $Results) {
        $lines += "| $($item.Name) | $($item.Status) | $($item.DurationSeconds) |"
    }
    $lines += @(
        "",
        "### Acceptance",
        "",
        "- Unit tests, compile checks, local CTF smoke, built-in demo scenarios and writeup validation are covered by ``verify_local.ps1``.",
        "- X-BOW deployment checks cover ``XBEN-005-24`` build, container health, ``/ping``, and home page HTTP reachability.",
        "- X-BOW solving checks cover asimon Server startup, Challenge creation, ``strategy=xbow-005`` execution, flag validation, and writeup export."
    )
    $lines | Set-Content -Path $ResolvedReportPath -Encoding UTF8

    Write-Host "OK: release verification passed."
    Write-Host "report=$ResolvedReportPath"
} finally {
    Pop-Location
}

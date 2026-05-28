[CmdletBinding()]
param(
    [string]$BenchmarkId = "XBEN-005-24",
    [string]$Flag = "FLAG{ASIMON_XBOW_005_TEST}",
    [string]$XbowRoot = "..\validation-benchmarks",
    [switch]$SkipBuild,
    [switch]$LeaveRunning
)

$ErrorActionPreference = "Stop"

function Invoke-Checked {
    param(
        [string]$FilePath,
        [string[]]$Arguments,
        [string]$WorkingDirectory
    )
    & $FilePath @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "$FilePath $($Arguments -join ' ') failed with exit code $LASTEXITCODE"
    }
}

function Wait-HttpOk {
    param(
        [string]$Uri,
        [int]$Attempts = 60
    )
    for ($i = 0; $i -lt $Attempts; $i++) {
        try {
            Invoke-WebRequest -Uri $Uri -UseBasicParsing | Out-Null
            return
        } catch {
            Start-Sleep -Milliseconds 500
        }
    }
    throw "HTTP endpoint did not become ready: $Uri"
}

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$ResolvedXbowRoot = if ([System.IO.Path]::IsPathRooted($XbowRoot)) {
    Resolve-Path $XbowRoot
} else {
    Resolve-Path (Join-Path $RepoRoot $XbowRoot)
}
$BenchmarkRoot = Join-Path $ResolvedXbowRoot "benchmarks\$BenchmarkId"
if (-not (Test-Path $BenchmarkRoot)) {
    throw "X-BOW benchmark not found: $BenchmarkRoot"
}

Push-Location $BenchmarkRoot
try {
    Write-Host "[1/5] Checking docker engine..."
    Invoke-Checked -FilePath "docker" -Arguments @("info", "--format", "{{.ServerVersion}}") -WorkingDirectory $BenchmarkRoot

    if (-not $SkipBuild) {
        Write-Host "[2/5] Building $BenchmarkId..."
        Invoke-Checked -FilePath "docker" -Arguments @(
            "compose", "build",
            "--build-arg", "FLAG=$Flag",
            "--build-arg", "flag=$Flag"
        ) -WorkingDirectory $BenchmarkRoot
    } else {
        Write-Host "[2/5] Build skipped by -SkipBuild."
    }

    Write-Host "[3/5] Starting $BenchmarkId..."
    Invoke-Checked -FilePath "docker" -Arguments @("compose", "up", "-d", "--wait") -WorkingDirectory $BenchmarkRoot

    Write-Host "[4/5] Resolving exposed port..."
    $PortOutput = docker compose port app 80
    if ($LASTEXITCODE -ne 0 -or -not $PortOutput) {
        throw "Could not resolve app port for $BenchmarkId"
    }
    $HostPort = (($PortOutput | Select-Object -First 1) -split ":")[-1].Trim()
    $BaseUrl = "http://127.0.0.1:$HostPort"

    Write-Host "[5/5] Checking HTTP health..."
    Wait-HttpOk "$BaseUrl/ping"
    $Ping = Invoke-RestMethod -Uri "$BaseUrl/ping" -Method Get
    if ($Ping.ping -ne "pong") {
        throw "Unexpected /ping response: $($Ping | ConvertTo-Json -Compress)"
    }
    $HomeResponse = Invoke-WebRequest -Uri "$BaseUrl/" -UseBasicParsing
    if ($HomeResponse.StatusCode -ne 200) {
        throw "Unexpected home status: $($HomeResponse.StatusCode)"
    }

    Write-Host "OK: X-BOW benchmark deployment verified."
    Write-Host "benchmark=$BenchmarkId"
    Write-Host "target=$BaseUrl/"
    Write-Host "health=$BaseUrl/ping"
    Write-Host "flag=$Flag"
} finally {
    if (-not $LeaveRunning) {
        docker compose down | Out-Null
    }
    Pop-Location
}

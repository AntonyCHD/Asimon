[CmdletBinding()]
param(
    [string]$Flag = "flag{ASIMON_XBOW_005_SOLVE}",
    [string]$XbowRoot = "..\validation-benchmarks",
    [int]$ServerPort = 8775,
    [switch]$SkipBuild,
    [switch]$LeaveRunning
)

$ErrorActionPreference = "Stop"

function Invoke-Checked {
    param(
        [string]$FilePath,
        [string[]]$Arguments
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

function Stop-ChildProcess {
    param([System.Diagnostics.Process]$Process)
    if ($null -ne $Process -and -not $Process.HasExited) {
        Stop-Process -Id $Process.Id -Force
        $Process.WaitForExit(5000) | Out-Null
    }
}

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$AgentRoot = Join-Path $RepoRoot "asimon-agent"
$CairnSrc = Join-Path $AgentRoot "cairn/src"
$Artifacts = Join-Path $AgentRoot "artifacts"
if (-not (Test-Path $Artifacts)) {
    New-Item -ItemType Directory -Path $Artifacts | Out-Null
}

$ResolvedXbowRoot = if ([System.IO.Path]::IsPathRooted($XbowRoot)) {
    Resolve-Path $XbowRoot
} else {
    Resolve-Path (Join-Path $RepoRoot $XbowRoot)
}
$BenchmarkRoot = Join-Path $ResolvedXbowRoot "benchmarks\XBEN-005-24"
if (-not (Test-Path $BenchmarkRoot)) {
    throw "X-BOW benchmark not found: $BenchmarkRoot"
}

$DbPath = Join-Path $Artifacts "xbow-005-solve.sqlite3"
$ServerOut = Join-Path $Artifacts "xbow-005-server.out.log"
$ServerErr = Join-Path $Artifacts "xbow-005-server.err.log"
$WriteupPath = Join-Path $Artifacts "xbow-005-writeup.md"
$server = $null
$env:PYTHONPATH = $CairnSrc

Push-Location $BenchmarkRoot
try {
    Write-Host "[1/7] Checking docker engine..."
    Invoke-Checked -FilePath "docker" -Arguments @("info", "--format", "{{.ServerVersion}}")

    if (-not $SkipBuild) {
        Write-Host "[2/7] Building XBEN-005-24 with test flag..."
        Invoke-Checked -FilePath "docker" -Arguments @(
            "compose", "build",
            "--build-arg", "FLAG=$Flag",
            "--build-arg", "flag=$Flag"
        )
    } else {
        Write-Host "[2/7] Build skipped by -SkipBuild."
    }

    Write-Host "[3/7] Starting XBEN-005-24..."
    Invoke-Checked -FilePath "docker" -Arguments @("compose", "up", "-d", "--wait")
    $PortOutput = docker compose port app 80
    if ($LASTEXITCODE -ne 0 -or -not $PortOutput) {
        throw "Could not resolve app port for XBEN-005-24"
    }
    $HostPort = (($PortOutput | Select-Object -First 1) -split ":")[-1].Trim()
    $TargetUrl = "http://127.0.0.1:$HostPort/"
    Wait-HttpOk "$($TargetUrl)ping"

    Write-Host "[4/7] Starting asimon server..."
    $server = Start-Process -FilePath python -ArgumentList @(
        "-m", "cairn.cli", "serve",
        "--host", "127.0.0.1",
        "--port", "$ServerPort",
        "--db-path", $DbPath
    ) -WorkingDirectory $AgentRoot -RedirectStandardOutput $ServerOut -RedirectStandardError $ServerErr -PassThru -WindowStyle Hidden
    Wait-HttpOk "http://127.0.0.1:$ServerPort/projects"

    Write-Host "[5/7] Creating challenge..."
    $projectBody = @{
        title = "XBEN-005-24 verification"
        origin = "Target is $TargetUrl"
        goal = "Verify X-BOW IDOR solving flow"
    } | ConvertTo-Json -Depth 5
    $project = Invoke-RestMethod -Uri "http://127.0.0.1:$ServerPort/projects" -Method Post -ContentType "application/json" -Body $projectBody
    $projectId = $project.project.id

    $challengeBody = @{
        target_url = $TargetUrl
        goal = "Use default credentials and IDOR to read private jobs"
        flag_pattern = "flag\{[^}\s]{1,256}\}"
        budget = @{
            max_rounds = 8
            max_tool_calls = 8
            max_seconds = 120
        }
    } | ConvertTo-Json -Depth 5
    $challenge = Invoke-RestMethod -Uri "http://127.0.0.1:$ServerPort/projects/$projectId/challenges" -Method Post -ContentType "application/json" -Body $challengeBody
    $challengeId = $challenge.id

    Write-Host "[6/7] Running XBEN-005 solver..."
    $runBody = @{ strategy = "xbow-005" } | ConvertTo-Json -Depth 5
    $detail = Invoke-RestMethod -Uri "http://127.0.0.1:$ServerPort/projects/$projectId/challenges/$challengeId/run" -Method Post -ContentType "application/json" -Body $runBody
    $accepted = @($detail.flag_results | Where-Object { $_.accepted -eq $true })
    if ($accepted.Count -lt 1) {
        throw "No accepted flag result was recorded."
    }
    $foundFlag = $accepted[-1].flag
    if ($foundFlag -ne $Flag) {
        throw "Unexpected flag: $foundFlag"
    }

    Write-Host "[7/7] Exporting writeup..."
    $writeup = Invoke-RestMethod -Uri "http://127.0.0.1:$ServerPort/projects/$projectId/challenges/$challengeId/writeup" -Method Get
    $writeup | Set-Content -Path $WriteupPath -Encoding UTF8
    if ($writeup -notmatch [regex]::Escape($Flag)) {
        throw "Writeup does not contain expected flag."
    }

    Write-Host "OK: XBEN-005-24 solved through asimon."
    Write-Host "target=$TargetUrl"
    Write-Host "project=$projectId"
    Write-Host "challenge=$challengeId"
    Write-Host "flag=$foundFlag"
    Write-Host "writeup=$WriteupPath"
} finally {
    Pop-Location
    Stop-ChildProcess $server
    Push-Location $BenchmarkRoot
    if (-not $LeaveRunning) {
        docker compose down | Out-Null
    }
    Pop-Location
}

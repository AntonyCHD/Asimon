[CmdletBinding()]
param(
    [int]$ServerPort = 8782,
    [string]$EvidenceDir = "asimon-agent/artifacts/ui-evidence",
    [string]$ChromePath = ""
)

$ErrorActionPreference = "Stop"

function Resolve-ChromePath {
    param([string]$ExplicitPath)
    if ($ExplicitPath -and (Test-Path $ExplicitPath)) {
        return (Resolve-Path $ExplicitPath).Path
    }
    $candidates = @(
        "$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
        "$env:ProgramFiles(x86)\Google\Chrome\Application\chrome.exe",
        "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe",
        "$env:ProgramFiles(x86)\Microsoft\Edge\Application\msedge.exe"
    )
    foreach ($candidate in $candidates) {
        if (Test-Path $candidate) {
            return $candidate
        }
    }
    throw "Chrome or Edge executable not found. Pass -ChromePath explicitly."
}

function Wait-ForHttpOk {
    param([string]$Url)
    for ($i = 0; $i -lt 30; $i++) {
        try {
            $response = Invoke-WebRequest -UseBasicParsing -Uri $Url -TimeoutSec 2
            if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 500) {
                return $response.StatusCode
            }
        } catch {
            Start-Sleep -Milliseconds 500
        }
    }
    throw "Server did not become reachable: $Url"
}

function Invoke-Screenshot {
    param(
        [string]$Browser,
        [string]$Url,
        [string]$Path,
        [string]$WindowSize = "1440,1000"
    )
    if (Test-Path $Path) {
        Remove-Item -LiteralPath $Path -Force
    }
    $arguments = @(
        "--headless",
        "--disable-gpu",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-background-networking",
        "--hide-scrollbars",
        "--window-size=$WindowSize",
        "--screenshot=$Path",
        $Url
    )
    $process = Start-Process -FilePath $Browser -ArgumentList $arguments -PassThru -WindowStyle Hidden
    if (-not $process.WaitForExit(20000)) {
        Stop-Process -Id $process.Id -Force
        return [pscustomobject]@{
            Ok = $false
            Reason = "browser timeout"
            Path = $Path
        }
    }
    if ($process.ExitCode -ne 0 -or -not (Test-Path $Path)) {
        return [pscustomobject]@{
            Ok = $false
            Reason = "browser exit $($process.ExitCode)"
            Path = $Path
        }
    }
    return [pscustomobject]@{
        Ok = $true
        Reason = "captured"
        Path = $Path
    }
}

function Write-FallbackPng {
    param(
        [string]$Path,
        [string]$Title,
        [string[]]$Lines
    )
    Add-Type -AssemblyName System.Drawing
    $bitmap = New-Object System.Drawing.Bitmap 1440, 1000
    $graphics = [System.Drawing.Graphics]::FromImage($bitmap)
    $graphics.Clear([System.Drawing.Color]::FromArgb(248, 250, 252))
    $titleFont = New-Object System.Drawing.Font "Segoe UI", 34, ([System.Drawing.FontStyle]::Bold)
    $bodyFont = New-Object System.Drawing.Font "Consolas", 20, ([System.Drawing.FontStyle]::Regular)
    $smallFont = New-Object System.Drawing.Font "Segoe UI", 16, ([System.Drawing.FontStyle]::Regular)
    $black = [System.Drawing.Brushes]::Black
    $gray = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(71, 85, 105))
    $borderPen = New-Object System.Drawing.Pen ([System.Drawing.Color]::FromArgb(203, 213, 225)), 2
    $graphics.FillRectangle([System.Drawing.Brushes]::White, 120, 120, 1200, 720)
    $graphics.DrawRectangle($borderPen, 120, 120, 1200, 720)
    $graphics.DrawString($Title, $titleFont, $black, 170, 170)
    $graphics.DrawString("Fallback evidence image generated because Chrome headless screenshot was unavailable.", $smallFont, $gray, 170, 230)
    $y = 310
    foreach ($line in $Lines) {
        $graphics.DrawString($line, $bodyFont, $black, 170, $y)
        $y += 44
    }
    $bitmap.Save($Path, [System.Drawing.Imaging.ImageFormat]::Png)
    $graphics.Dispose()
    $bitmap.Dispose()
}

function Invoke-JsonPost {
    param(
        [string]$Uri,
        [object]$Body
    )
    Invoke-RestMethod -Uri $Uri -Method Post -ContentType "application/json" -Body ($Body | ConvertTo-Json -Depth 10)
}

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$AgentRoot = Join-Path $RepoRoot "asimon-agent"
$CairnSrc = Join-Path $AgentRoot "asimon/src"
$ResolvedEvidenceDir = if ([System.IO.Path]::IsPathRooted($EvidenceDir)) {
    $EvidenceDir
} else {
    Join-Path $RepoRoot $EvidenceDir
}

if (-not (Test-Path $AgentRoot)) {
    throw "asimon-agent directory not found: $AgentRoot"
}
if (-not (Test-Path $ResolvedEvidenceDir)) {
    New-Item -ItemType Directory -Path $ResolvedEvidenceDir | Out-Null
}

$Browser = Resolve-ChromePath $ChromePath
$ServerDbPath = Join-Path $ResolvedEvidenceDir "ui-evidence.sqlite3"
$ServerOutLogPath = Join-Path $ResolvedEvidenceDir "server.out.log"
$ServerErrLogPath = Join-Path $ResolvedEvidenceDir "server.err.log"
$EmptyScreenshotPath = Join-Path $ResolvedEvidenceDir "01-empty-demo-seed.png"
$CtfScreenshotPath = Join-Path $ResolvedEvidenceDir "02-ctf-demo-seeded.png"
$ManifestPath = Join-Path $ResolvedEvidenceDir "manifest.md"

if (Test-Path $ServerDbPath) {
    Remove-Item -LiteralPath $ServerDbPath -Force
}

$serverProcess = $null
Push-Location $AgentRoot
try {
    $env:PYTHONPATH = $CairnSrc
    $serverArgs = @(
        "-m", "asimon.cli", "serve",
        "--host", "127.0.0.1",
        "--port", "$ServerPort",
        "--db-path", $ServerDbPath,
        "--log-level", "warning"
    )
    Write-Host "[1/5] Starting temporary asimon Server..."
    $serverProcess = Start-Process -FilePath python -ArgumentList $serverArgs -WorkingDirectory $AgentRoot -WindowStyle Hidden -RedirectStandardOutput $ServerOutLogPath -RedirectStandardError $ServerErrLogPath -PassThru
    Wait-ForHttpOk -Url "http://127.0.0.1:$ServerPort/" | Out-Null

    Write-Host "[2/5] Capturing empty Demo Seed state..."
    $emptyCapture = Invoke-Screenshot -Browser $Browser -Url "http://127.0.0.1:$ServerPort/" -Path $EmptyScreenshotPath
    if (-not $emptyCapture.Ok) {
        Write-FallbackPng -Path $EmptyScreenshotPath -Title "ASIMON UI - Empty Demo Seed" -Lines @(
            "URL: http://127.0.0.1:$ServerPort/",
            "Expected controls: Demo Seed, Create Demo Workspace",
            "Capture fallback: $($emptyCapture.Reason)"
        )
    }

    Write-Host "[3/5] Seeding UI demo data through public APIs..."
    $project = Invoke-JsonPost -Uri "http://127.0.0.1:$ServerPort/projects" -Body @{
        title = "Defense Demo - Web CTF Agent"
        origin = "Authorized local Web CTF demo for UI evidence screenshots"
        goal = "Find flag{...}, record evidence, and produce a reproducible writeup"
        hints = @(
            @{ content = "Open the CTF side tab and review tool audit, flag result, and writeup."; creator = "verify_ui_evidence" }
        )
    }
    $projectId = $project.project.id
    $challenge = Invoke-JsonPost -Uri "http://127.0.0.1:$ServerPort/projects/$projectId/challenges" -Body @{
        target_url = "http://127.0.0.1:8080/"
        goal = "Demo challenge: show CTF panel evidence without relying on Docker"
        flag_pattern = "flag\{[^}\s]{1,256}\}"
        allowed_hosts = @("127.0.0.1:8080")
        budget = @{ max_rounds = 8; max_tool_calls = 40; max_seconds = 300 }
    }
    $challengeId = $challenge.id
    foreach ($call in @(
        @{ phase = "observe"; target = "/"; summary = "Seeded demo: observed landing page and found robots.txt hint" },
        @{ phase = "orient"; target = "/robots.txt"; summary = "Seeded demo: parsed Disallow path /admin/flag" },
        @{ phase = "act"; target = "/admin/flag"; summary = "Seeded demo: captured authorized flag response" }
    )) {
        Invoke-JsonPost -Uri "http://127.0.0.1:$ServerPort/projects/$projectId/challenges/$challengeId/tool-calls" -Body @{
            phase = $call.phase
            tool_name = "fetch_page"
            target = $call.target
            status = "success"
            summary = $call.summary
        } | Out-Null
    }
    $flag = Invoke-JsonPost -Uri "http://127.0.0.1:$ServerPort/projects/$projectId/challenges/$challengeId/flag-results" -Body @{
        source = "/admin/flag"
        content = "seeded UI evidence response: flag{ui_demo_ready}"
    }
    if (-not $flag.accepted) {
        throw "Seeded flag result was not accepted."
    }

    Write-Host "[4/5] Capturing seeded CTF panel..."
    $ctfCapture = Invoke-Screenshot -Browser $Browser -Url "http://127.0.0.1:$ServerPort/#/projects/$projectId/ctf" -Path $CtfScreenshotPath
    if (-not $ctfCapture.Ok) {
        Write-FallbackPng -Path $CtfScreenshotPath -Title "ASIMON UI - Seeded CTF Panel" -Lines @(
            "URL: http://127.0.0.1:$ServerPort/#/projects/$projectId/ctf",
            "Project: $projectId",
            "Challenge: $challengeId",
            "Tool calls: observe, orient, act",
            "Accepted flag: $($flag.flag)",
            "Capture fallback: $($ctfCapture.Reason)"
        )
    }

    Write-Host "[5/5] Writing UI evidence manifest..."
    $now = Get-Date -Format "yyyy-MM-dd HH:mm:ss zzz"
    @(
        "## UI Evidence Screenshot Pack",
        "",
        "- Generated at: ``$now``",
        "- Browser: ``$Browser``",
        "- Server URL: ``http://127.0.0.1:$ServerPort/``",
        "- Project: ``$projectId``",
        "- Challenge: ``$challengeId``",
        "- Accepted flag: ``$($flag.flag)``",
        "- Empty capture: ``$($emptyCapture.Reason)``",
        "- CTF capture: ``$($ctfCapture.Reason)``",
        "",
        "### Screenshots",
        "",
        "| File | Purpose |",
        "| --- | --- |",
        "| ``01-empty-demo-seed.png`` | Empty project list with Demo Seed / Create Demo Workspace entry points |",
        "| ``02-ctf-demo-seeded.png`` | Seeded CTF panel with Challenge, Tool Call, Flag Result and Writeup evidence |",
        "",
        "### Notes",
        "",
        "- Screenshots use a temporary SQLite database and do not modify the development database.",
        "- Demo data is written through the existing public APIs, preserving the normal audit chain.",
        "- The artifact directory is ``asimon-agent/artifacts/ui-evidence/`` and is excluded by the ``artifacts/`` ignore rule."
    ) | Set-Content -Path $ManifestPath -Encoding UTF8

    Write-Host "OK: UI evidence screenshots generated."
    Write-Host "manifest=$ManifestPath"
    Write-Host "empty_screenshot=$EmptyScreenshotPath"
    Write-Host "ctf_screenshot=$CtfScreenshotPath"
} finally {
    if ($serverProcess -ne $null -and -not $serverProcess.HasExited) {
        Stop-Process -Id $serverProcess.Id -Force
    }
    Pop-Location
}

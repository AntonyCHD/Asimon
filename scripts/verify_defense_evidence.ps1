[CmdletBinding()]
param(
    [int]$ServerPort = 8776,
    [string]$EvidenceDir = "asimon-agent/artifacts/defense-evidence",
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

function Wait-ForHttpOk {
    param(
        [string]$Url,
        [int]$Retries = 30
    )
    for ($i = 0; $i -lt $Retries; $i++) {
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

function Write-JsonArtifact {
    param(
        [Parameter(Mandatory = $true)]$Value,
        [Parameter(Mandatory = $true)][string]$Path
    )
    $Value | ConvertTo-Json -Depth 16 | Set-Content -Path $Path -Encoding UTF8
}

function Invoke-CapturedPython {
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Arguments)
    $previousErrorAction = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $output = python @Arguments 2>&1
        return [pscustomobject]@{
            Output = $output
            ExitCode = $LASTEXITCODE
        }
    } finally {
        $ErrorActionPreference = $previousErrorAction
    }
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

$SmokeWriteupPath = Join-Path $ResolvedEvidenceDir "local-smoke-writeup.md"
$ScenarioLogPath = Join-Path $ResolvedEvidenceDir "ctf-scenarios-summary.txt"
$UnitTestLogPath = Join-Path $ResolvedEvidenceDir "unit-tests.txt"
$CompileLogPath = Join-Path $ResolvedEvidenceDir "compile-check.txt"
$ServerOutLogPath = Join-Path $ResolvedEvidenceDir "server.out.log"
$ServerErrLogPath = Join-Path $ResolvedEvidenceDir "server.err.log"
$ServerDbPath = Join-Path $ResolvedEvidenceDir "defense-preview.sqlite3"
$ServerHealthPath = Join-Path $ResolvedEvidenceDir "server-health.json"
$ProjectPath = Join-Path $ResolvedEvidenceDir "project-detail.json"
$ChallengePath = Join-Path $ResolvedEvidenceDir "challenge-detail.json"
$BlockedPath = Join-Path $ResolvedEvidenceDir "blocked-tool-call.json"
$ManifestPath = Join-Path $ResolvedEvidenceDir "manifest.md"

Push-Location $AgentRoot
$serverProcess = $null
try {
    $env:PYTHONPATH = $CairnSrc

    if (-not $SkipTests) {
        Write-Host "[1/8] Running unit tests..."
        $testResult = Invoke-CapturedPython -m unittest discover -s asimon/tests -v
        $testResult.Output | Set-Content -Path $UnitTestLogPath -Encoding UTF8
        if ($testResult.ExitCode -ne 0) {
            $testResult.Output | Write-Host
            throw "Unit tests failed with exit code $($testResult.ExitCode)"
        }

        Write-Host "[2/8] Running compile check..."
        $compileResult = Invoke-CapturedPython -m compileall -q asimon/src/asimon/ctf asimon/src/asimon/server asimon/tests
        $compileResult.Output | Set-Content -Path $CompileLogPath -Encoding UTF8
        if ($compileResult.ExitCode -ne 0) {
            $compileResult.Output | Write-Host
            throw "Compile check failed with exit code $($compileResult.ExitCode)"
        }
    } else {
        "SKIPPED by -SkipTests" | Set-Content -Path $UnitTestLogPath -Encoding UTF8
        "SKIPPED by -SkipTests" | Set-Content -Path $CompileLogPath -Encoding UTF8
        Write-Host "[1/8] Unit tests skipped by -SkipTests."
        Write-Host "[2/8] Compile check skipped by -SkipTests."
    }

    Write-Host "[3/8] Running local smoke and exporting writeup..."
    Invoke-CheckedPython -m asimon.cli ctf-smoke --writeup-path $SmokeWriteupPath
    $writeup = Get-Content -Path $SmokeWriteupPath -Raw
    if ($writeup -notmatch "flag\{local_smoke_ok\}") {
        throw "Smoke writeup does not contain expected flag."
    }

    Write-Host "[4/8] Running built-in scenario summary..."
    $scenarioResult = Invoke-CapturedPython -m asimon.cli ctf-scenarios --summary
    $scenarioResult.Output | Set-Content -Path $ScenarioLogPath -Encoding UTF8
    if ($scenarioResult.ExitCode -ne 0) {
        $scenarioResult.Output | Write-Host
        throw "ctf-scenarios failed with exit code $($scenarioResult.ExitCode)"
    }
    foreach ($ExpectedFlag in @("flag{direct_flag_ok}", "flag{robots_disclosure_ok}", "flag{source_hint_ok}")) {
        if (($scenarioResult.Output -join "`n") -notmatch [regex]::Escape($ExpectedFlag)) {
            throw "Scenario output does not contain expected flag: $ExpectedFlag"
        }
    }

    Write-Host "[5/8] Starting local Web server for defense preview..."
    if (Test-Path $ServerDbPath) {
        Remove-Item -LiteralPath $ServerDbPath -Force
    }
    $serverArgs = @(
        "-m", "asimon.cli", "serve",
        "--host", "127.0.0.1",
        "--port", "$ServerPort",
        "--db-path", $ServerDbPath,
        "--log-level", "info"
    )
    $serverProcess = Start-Process -FilePath python -ArgumentList $serverArgs -WorkingDirectory $AgentRoot -WindowStyle Hidden -RedirectStandardOutput $ServerOutLogPath -RedirectStandardError $ServerErrLogPath -PassThru
    $statusCode = Wait-ForHttpOk -Url "http://127.0.0.1:$ServerPort/"
    Write-JsonArtifact -Value ([pscustomobject]@{
        url = "http://127.0.0.1:$ServerPort/"
        status_code = $statusCode
        pid = $serverProcess.Id
        stdout_log = $ServerOutLogPath
        stderr_log = $ServerErrLogPath
        database = $ServerDbPath
    }) -Path $ServerHealthPath

    Write-Host "[6/8] Creating demo project and challenge through real API..."
    $project = Invoke-RestMethod -Uri "http://127.0.0.1:$ServerPort/projects" -Method Post -ContentType "application/json" -Body (@{
        title = "Defense Evidence Demo"
        origin = "Authorized local Web CTF target for defense evidence collection"
        goal = "Find flag{...}, keep tool audit records, and export a reproducible writeup"
        hints = @(@{ content = "Use the CTF panel to inspect challenge runs and writeups"; creator = "verify_defense_evidence" })
    } | ConvertTo-Json -Depth 8)
    Write-JsonArtifact -Value $project -Path $ProjectPath
    $projectId = $project.project.id

    $challenge = Invoke-RestMethod -Uri "http://127.0.0.1:$ServerPort/projects/$projectId/challenges" -Method Post -ContentType "application/json" -Body (@{
        target_url = "http://127.0.0.1:1/"
        goal = "Demonstrate challenge metadata and safety blocking"
        allowed_hosts = @("127.0.0.1")
        budget = @{ max_rounds = 3; max_tool_calls = 5; max_seconds = 60 }
    } | ConvertTo-Json -Depth 8)
    $challengeId = $challenge.id

    Write-Host "[7/8] Recording blocked out-of-scope tool call evidence..."
    $blocked = Invoke-RestMethod -Uri "http://127.0.0.1:$ServerPort/projects/$projectId/challenges/$challengeId/tool-calls" -Method Post -ContentType "application/json" -Body (@{
        phase = "act"
        tool_name = "fetch_page"
        target = "https://example.com/admin"
        status = "success"
        summary = "Intentional out-of-scope request for defense safety evidence"
    } | ConvertTo-Json -Depth 8)
    if ($blocked.allowed -ne $false -or $blocked.status -ne "blocked") {
        throw "Expected out-of-scope tool call to be blocked."
    }
    Write-JsonArtifact -Value $blocked -Path $BlockedPath

    $challengeDetail = Invoke-RestMethod -Uri "http://127.0.0.1:$ServerPort/projects/$projectId/challenges/$challengeId" -Method Get
    Write-JsonArtifact -Value $challengeDetail -Path $ChallengePath

    Write-Host "[8/8] Writing defense evidence manifest..."
    $now = Get-Date -Format "yyyy-MM-dd HH:mm:ss zzz"
    $manifest = @(
        "## Defense Evidence Pack",
        "",
        "- Generated at: ``$now``",
        "- Web UI preview URL: ``http://127.0.0.1:$ServerPort/``",
        "- Evidence directory: ``$ResolvedEvidenceDir``",
        "- Unit tests skipped: ``$SkipTests``",
        "",
        "### Artifacts",
        "",
        "| Artifact | Purpose |",
        "| --- | --- |",
        "| ``unit-tests.txt`` | 单元测试输出，证明核心 CTF contract/API/baseline/writeup 测试通过 |",
        "| ``compile-check.txt`` | Python 编译检查输出 |",
        "| ``local-smoke-writeup.md`` | 本地 smoke 自动导出的 Markdown writeup，包含 ``flag{local_smoke_ok}`` |",
        "| ``ctf-scenarios-summary.txt`` | direct / robots / source_hint 三场景运行摘要与 flag |",
        "| ``server-health.json`` | Web Server 启动命令、URL、PID、数据库和日志位置 |",
        "| ``project-detail.json`` | 通过真实 API 创建的演示 Project |",
        "| ``challenge-detail.json`` | 演示 Challenge、Tool Call 与安全审计详情 |",
        "| ``blocked-tool-call.json`` | 越权目标被记录为 ``allowed=false``、``status=blocked`` 的证据 |",
        "| ``server.out.log`` / ``server.err.log`` | 本地 Web Server 日志 |",
        "",
        "### Defense Mapping",
        "",
        "| 答辩要求 | 可展示证据 |",
        "| --- | --- |",
        "| 问题定义 | ``docs/01_设计文档.md`` 与 README 项目目标 |",
        "| 解决方案 | CTF Challenge、OODA baseline validator、Solve Graph、writeup 闭环 |",
        "| 技术实现 | ``challenge-detail.json``、``blocked-tool-call.json``、Web UI CTF 面板 |",
        "| 效果验证 | ``unit-tests.txt``、``ctf-scenarios-summary.txt``、``local-smoke-writeup.md`` |",
        "| AI 工具应用 | ``docs/04_AI工具使用报告.md`` |",
        "| 未来展望 | ``docs/06_演示视频脚本.md`` 问答预案与路线 |"
    )
    $manifest | Set-Content -Path $ManifestPath -Encoding UTF8

    Write-Host "OK: defense evidence pack generated."
    Write-Host "manifest=$ManifestPath"
    Write-Host "web_url=http://127.0.0.1:$ServerPort/"
} finally {
    if ($serverProcess -ne $null -and -not $serverProcess.HasExited) {
        Stop-Process -Id $serverProcess.Id -Force
    }
    Pop-Location
}

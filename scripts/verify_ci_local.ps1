[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"

function Invoke-Step {
    param(
        [string]$Name,
        [scriptblock]$Command
    )

    Write-Host "==> $Name"
    & $Command
    if ($LASTEXITCODE -ne 0) {
        throw "$Name failed with exit code $LASTEXITCODE"
    }
}

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")

Push-Location $RepoRoot
try {
    Invoke-Step "unit_tests" {
        uv run --project asimon-agent/asimon --with pytest python -m pytest asimon-agent/asimon/tests
    }

    Invoke-Step "compile_check" {
        uv run --project asimon-agent/asimon python -m compileall -q asimon-agent/asimon/src/asimon/ctf asimon-agent/asimon/src/asimon/dispatcher asimon-agent/asimon/src/asimon/server asimon-agent/asimon/tests
    }

    Invoke-Step "security_policy" {
        uv run --project asimon-agent/asimon --with pytest python -m pytest asimon-agent/asimon/tests/test_worker_security_flags.py
    }

    Write-Host "OK: local CI-equivalent validation passed."
} finally {
    Pop-Location
}

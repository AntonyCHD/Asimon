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
        uv run --project asimon-agent/cairn --with pytest python -m pytest asimon-agent/cairn/tests
    }

    Invoke-Step "compile_check" {
        uv run --project asimon-agent/cairn python -m compileall -q asimon-agent/cairn/src/cairn/ctf asimon-agent/cairn/src/cairn/dispatcher asimon-agent/cairn/src/cairn/server asimon-agent/cairn/tests
    }

    Invoke-Step "security_policy" {
        uv run --project asimon-agent/cairn --with pytest python -m pytest asimon-agent/cairn/tests/test_worker_security_flags.py
    }

    Write-Host "OK: local CI-equivalent validation passed."
} finally {
    Pop-Location
}

# Every automated check except browser journeys and load. Needs: docker compose up -d --build
$ErrorActionPreference = 'Continue'
Set-Location (Split-Path $PSScriptRoot)
$failed = @()
function Invoke-Check([string]$Name, [scriptblock]$Command) {
    Write-Host "`n== $Name" -ForegroundColor Cyan
    & $Command
    if ($LASTEXITCODE -ne 0) { $script:failed += $Name }
}
function Invoke-Backend { docker compose exec -T api @args }

Invoke-Check 'Python style' { Invoke-Backend ruff check . }
Invoke-Check 'Python format' { Invoke-Backend ruff format --check . }
Invoke-Check 'Python types' { Invoke-Backend mypy }
Invoke-Check 'Module boundaries' { Invoke-Backend lint-imports }
Invoke-Check 'Migrations match models' { Invoke-Backend alembic check }
Invoke-Check 'Backend tests' { Invoke-Backend pytest -q }
# CVE-2026-137940 (Pillow) has no fixed release yet. It needs ImageMath and a TIFF file; logos use
# neither. Remove the exception when Pillow is updated.
Invoke-Check 'Python dependency audit' { Invoke-Backend pip-audit --skip-editable --ignore-vuln CVE-2026-137940 }
Invoke-Check 'Web style and types' { npm --prefix frontend run lint }
Invoke-Check 'Web tests' { npm --prefix frontend test }
Invoke-Check 'Web dependency audit' { npm --prefix frontend audit --audit-level=moderate }
# .env holds local settings, is never committed, and is left out of the scan.
Invoke-Check 'Secret scan' {
    docker run --rm -v "${PWD}:/repo:ro" zricethezav/gitleaks:latest dir /repo --config /repo/.gitleaks.toml --redact --no-banner
}

if ($failed) {
    Write-Host "`nFailed: $($failed -join ', ')" -ForegroundColor Red
    exit 1
}
Write-Host "`nAll checks passed" -ForegroundColor Green

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$RepositoryRoot = Split-Path -Parent $PSScriptRoot
$PublicDocs = @(
    'README.md',
    'README_zh.md',
    'NOTICE',
    'CHANGELOG.md',
    'CONTRIBUTING.md',
    'docs/architecture.md',
    'docs/event-schema.md',
    'docs/failure-attribution.md',
    'docs/demo-guide.md'
)

function Invoke-Checked {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Label,
        [Parameter(Mandatory = $true)]
        [scriptblock]$Command
    )

    Write-Host "[FlowLens release] $Label"
    & $Command
    if ($LASTEXITCODE -ne 0) {
        throw "$Label failed with exit code $LASTEXITCODE"
    }
}

Push-Location $RepositoryRoot
try {
    Invoke-Checked 'Git whitespace check' { git diff --check }
    Invoke-Checked 'Tracked-file secret scan' {
        uv run --project backend python scripts/check_flowlens_secrets.py
    }

    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        throw 'Docker CLI is required for the Replay Compose release check.'
    }
    Invoke-Checked 'Replay Compose configuration' {
        docker compose -f docker/docker-compose-flowlens-demo.yaml config | Out-Null
    }

    Write-Host '[FlowLens release] Public documentation naming check'
    $matches = & rg -n 'RunLens|runlens|TBD|TODO|localhost:64029|\.superpowers' @PublicDocs
    if ($LASTEXITCODE -eq 0) {
        $matches | Write-Host
        throw 'Stale naming, placeholders, or local-only references found.'
    }
    if ($LASTEXITCODE -ne 1) {
        throw "Documentation scan failed with exit code $LASTEXITCODE"
    }

    foreach ($path in @(
        '.github/workflows/flowlens-ci.yml',
        '.github/workflows/flowlens-pages.yml',
        'docs/assets/flowlens-agentops-dashboard.png',
        'docs/assets/flowlens-agentops-mobile.png',
        'docs/assets/flowlens-benchmark.json'
    )) {
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
            throw "Missing release artifact: $path"
        }
    }

    Write-Host '[FlowLens release] Benchmark contract check'
    $benchmark = Get-Content 'docs/assets/flowlens-benchmark.json' -Raw | ConvertFrom-Json
    foreach ($field in @('event_count', 'iterations', 'median_ms', 'p95_ms')) {
        if ($null -eq $benchmark.$field) {
            throw "Benchmark result is missing $field"
        }
        if ([double]$benchmark.$field -lt 0) {
            throw "Benchmark field $field must be non-negative"
        }
    }

    Write-Host '[FlowLens release] All release audit checks passed.'
}
finally {
    Pop-Location
}


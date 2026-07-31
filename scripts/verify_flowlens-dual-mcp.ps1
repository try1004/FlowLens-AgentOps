[CmdletBinding()]
param(
    [string]$ProjectName = "flowlens-agentops",
    [int]$Port = 2027
)

$ErrorActionPreference = "Stop"

$requiredServices = @("gateway", "nginx", "frontend", "sqlite-analytics", "flowlens-inspector")
$composeFiles = @(
    "-p", $ProjectName,
    "-f", "docker/docker-compose-dev.yaml",
    "-f", "docker/docker-compose-agentops-isolated.yaml"
)

$rows = @(& docker compose @composeFiles ps --format json | ForEach-Object {
    if ($_.Trim()) {
        $_ | ConvertFrom-Json
    }
})

foreach ($service in $requiredServices) {
    $row = $rows | Where-Object { $_.Service -eq $service }
    if ($null -eq $row -or $row.State -ne "running") {
        throw "FlowLens service '$service' is not running."
    }
    if ($service -in @("sqlite-analytics", "flowlens-inspector") -and $row.Health -ne "healthy") {
        throw "FlowLens MCP service '$service' is not healthy."
    }
}

$health = Invoke-RestMethod "http://localhost:$Port/health" -TimeoutSec 10
if ($health.status -ne "healthy") {
    throw "Gateway health response was not healthy."
}

Write-Host "FlowLens dual-MCP stack is healthy on http://localhost:$Port" -ForegroundColor Green
Write-Host "MCP services: sqlite-analytics, flowlens-inspector" -ForegroundColor Green

param([Parameter(Mandatory=$true)][ValidateSet('quickstart','deploy')][string]$Mode)
$ErrorActionPreference = 'Stop'
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw 'Install Docker Desktop with Compose v2 first.' }
function Invoke-Compose {
    & docker compose @script:ComposeArguments @args
    if ($LASTEXITCODE -ne 0) { throw 'Docker Compose failed. Check the service logs.' }
}
if ($Mode -eq 'quickstart') {
    $script:ComposeArguments = @('-f', (Join-Path $PSScriptRoot 'deploy/quickstart/compose.yaml'))
    Invoke-Compose up -d --build --wait --wait-timeout 300
    $port = if ($env:NEXUSDESK_PORT) { $env:NEXUSDESK_PORT } else { '8080' }
    Write-Host "NexusDesk demo: https://localhost:$port"
    Write-Host 'Self-signed certificate; import the generated ca.crt as a trusted root to silence the browser warning.'
} else {
    $environmentFile = Join-Path $PSScriptRoot 'deploy/production/.env'
    if (-not (Test-Path -LiteralPath $environmentFile)) { throw 'Copy deploy/production/.env.example to .env and configure credentials first.' }
    $script:ComposeArguments = @('--env-file', $environmentFile, '-f', (Join-Path $PSScriptRoot 'deploy/production/compose.yaml'))
    # Keep this in step with scripts/deploy-production.sh: refuse unresolved
    # placeholders and an invalid compose file before building, stop every
    # service, run migrate once, then start the app services without starting
    # the one-shot migrate service a second time.
    $placeholders = Select-String -LiteralPath $environmentFile -Pattern '^[A-Za-z_][A-Za-z0-9_]*=[^#]*REPLACE'
    if ($placeholders) { throw "Replace the REPLACE_* placeholders in $environmentFile before deploying." }
    Invoke-Compose config -q
    Invoke-Compose build
    Invoke-Compose stop
    Invoke-Compose up --no-deps --force-recreate --exit-code-from migrate migrate
    Invoke-Compose up -d --no-deps --wait --wait-timeout 300 web api runtime-worker channel-worker knowledge-worker memory-worker
    Write-Host 'NexusDesk services started. Open the configured web port.'
}

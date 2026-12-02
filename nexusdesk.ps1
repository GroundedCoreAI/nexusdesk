param(
    [Parameter(Mandatory=$true)][ValidateSet('quickstart','deploy')][string]$Mode,
    # Single-host bundled middleware (deploy/production/compose.bundled.yaml).
    # Only valid with -Mode deploy; requires POSTGRES_PASSWORD,
    # MINIO_ROOT_USER and MINIO_ROOT_PASSWORD in deploy/production/.env.
    [switch]$Bundled
)
$ErrorActionPreference = 'Stop'
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw 'Install Docker Desktop with Compose v2 first.' }
function Invoke-Compose {
    & docker compose @script:ComposeArguments @args
    if ($LASTEXITCODE -ne 0) { throw 'Docker Compose failed. Check the service logs.' }
}
if ($Mode -eq 'quickstart') {
    if ($Bundled) { throw '-Bundled only applies to -Mode deploy.' }
    $script:ComposeArguments = @('-f', (Join-Path $PSScriptRoot 'deploy/quickstart/compose.yaml'))
    Invoke-Compose up -d --build --wait --wait-timeout 300
    $port = if ($env:NEXUSDESK_PORT) { $env:NEXUSDESK_PORT } else { '8080' }
    Write-Host "NexusDesk demo: https://localhost:$port"
    Write-Host 'Self-signed certificate; import the generated ca.crt as a trusted root to silence the browser warning.'
} else {
    $environmentFile = Join-Path $PSScriptRoot 'deploy/production/.env'
    if (-not (Test-Path -LiteralPath $environmentFile)) { throw 'Copy deploy/production/.env.example to .env and configure credentials first.' }
    $script:ComposeArguments = @('--env-file', $environmentFile, '-f', (Join-Path $PSScriptRoot 'deploy/production/compose.yaml'))
    if ($Bundled) {
        $bundleFile = Join-Path $PSScriptRoot 'deploy/production/compose.bundled.yaml'
        if (-not (Test-Path -LiteralPath $bundleFile)) { throw 'Missing deploy/production/compose.bundled.yaml.' }
        $script:ComposeArguments += @('-f', $bundleFile)
        foreach ($name in 'POSTGRES_PASSWORD','MINIO_ROOT_USER','MINIO_ROOT_PASSWORD') {
            $configured = Select-String -LiteralPath $environmentFile -Pattern "^$name=.+$"
            if (-not $configured) { throw "-Bundled needs $name in $environmentFile." }
        }
    }
    # Keep this in step with scripts/deploy-production.sh: refuse unresolved
    # placeholders and an invalid compose file before building, stop the
    # application services, run migrate once, then start the app services
    # without starting the one-shot migrate service a second time. In bundled
    # mode the datastores start first and keep running across the migration.
    $placeholders = Select-String -LiteralPath $environmentFile -Pattern '^[A-Za-z_][A-Za-z0-9_]*=[^#]*REPLACE'
    if ($Bundled) {
        $placeholders = $placeholders | Where-Object { $_.Line -notmatch '^AGENT_(DATABASE_URL|MILVUS_URL|MILVUS_TOKEN|KNOWLEDGE_S3_[A-Z_]+)=' }
    }
    if ($placeholders) { throw "Replace the REPLACE_* placeholders in $environmentFile before deploying." }
    Invoke-Compose config -q
    Invoke-Compose build
    if ($Bundled) {
        Invoke-Compose up -d --wait --wait-timeout 300 postgres milvus minio
        Invoke-Compose run --rm --no-deps minio-init
        Invoke-Compose stop web api runtime-worker channel-worker knowledge-worker memory-worker
    } else {
        Invoke-Compose stop
    }
    Invoke-Compose up --no-deps --force-recreate --exit-code-from migrate migrate
    Invoke-Compose up -d --no-deps --wait --wait-timeout 300 web api runtime-worker channel-worker knowledge-worker memory-worker
    Write-Host 'NexusDesk services started. Open the configured web port.'
}

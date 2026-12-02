param(
    [Parameter(Mandatory=$true)][ValidateSet('demo','init','doctor','quickstart','deploy')][string]$Mode,
    [switch]$Bundled,
    [switch]$Pull
)
$ErrorActionPreference = 'Stop'
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw 'Install Docker Desktop with Compose first.' }

function Invoke-Compose {
    & docker compose @script:ComposeArguments @args
    if ($LASTEXITCODE -ne 0) { throw 'Docker Compose failed. Check the service logs.' }
}

function New-Secret {
    $bytes = New-Object byte[] 32
    $generator = [Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $generator.GetBytes($bytes)
    } finally {
        $generator.Dispose()
    }
    return [BitConverter]::ToString($bytes).Replace('-', '').ToLowerInvariant()
}

if ($Bundled -and $Mode -notin 'deploy','doctor') { throw '-Bundled applies to deploy or doctor.' }
$package = Join-Path $PSScriptRoot 'deploy/release.env'
$environmentFile = Join-Path $PSScriptRoot 'deploy/production/.env'
$packaged = Test-Path -LiteralPath $package -PathType Leaf
if ($packaged) {
    foreach ($line in Get-Content -LiteralPath $package) {
        if ($line -match '^(NEXUSDESK_[A-Z_]+)=(\S+)$') {
            [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2], 'Process')
        }
    }
}

if ($Mode -eq 'init') {
    if (Test-Path -LiteralPath $environmentFile) {
        Write-Host "Production configuration already exists: $environmentFile"
        return
    }
    $password = New-Secret
    $contents = @(
        '# To use an external database, set NEXUSDESK_DATABASE_MODE=external and update AGENT_DATABASE_URL.'
        'NEXUSDESK_DATABASE_MODE=bundled'
        'NEXUSDESK_BIND=127.0.0.1'
        'NEXUSDESK_PORT=8081'
        "POSTGRES_PASSWORD=$password"
        "AGENT_DATABASE_URL=postgresql+asyncpg://nexusdesk:${password}@postgres:5432/nexusdesk"
        "AGENT_INITIAL_ADMIN_PASSWORD=$(New-Secret)"
        "AGENT_API_TOKEN=$(New-Secret)"
        "AGENT_OPERATOR_API_TOKEN=$(New-Secret)"
        "AGENT_VIEWER_API_TOKEN=$(New-Secret)"
        'AGENT_REQUIRE_PASSWORD_CHANGE=true'
        'AGENT_MODEL_BACKEND=unconfigured'
        'AGENT_SERVICE_APP_EXAMPLES_ENABLED=true'
        'AGENT_SEED_INDUSTRIES=true'
        'AGENT_SEED_SAMPLE_SKILLS=true'
        'AGENT_SEED_MEMORY_DEMO=false'
    )
    $temporaryFile = Join-Path (Split-Path $environmentFile) ([IO.Path]::GetRandomFileName())
    try {
        New-Item -ItemType File -Path $temporaryFile | Out-Null
        if ($env:OS -eq 'Windows_NT') {
            $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
            $acl = Get-Acl -LiteralPath $temporaryFile
            $acl.SetAccessRuleProtection($true, $false)
            $rule = New-Object Security.AccessControl.FileSystemAccessRule($identity.User, 'FullControl', 'Allow')
            $acl.SetAccessRule($rule)
            Set-Acl -LiteralPath $temporaryFile -AclObject $acl
        } else {
            & chmod 600 $temporaryFile
            if ($LASTEXITCODE -ne 0) { throw 'Could not protect the production config file.' }
        }
        [IO.File]::WriteAllLines($temporaryFile, [string[]]$contents, [Text.UTF8Encoding]::new($false))
        [IO.File]::Move($temporaryFile, $environmentFile)
    } finally {
        if (Test-Path -LiteralPath $temporaryFile) { Remove-Item -LiteralPath $temporaryFile }
    }
    Write-Host "Created $environmentFile. The initial admin password is in AGENT_INITIAL_ADMIN_PASSWORD."
    return
}

if ($Mode -eq 'demo') {
    $script:ComposeArguments = @('-f', (Join-Path $PSScriptRoot 'deploy/demo/compose.yaml'))
    Invoke-Compose up -d --pull missing --wait --wait-timeout 300
    $port = if ($env:NEXUSDESK_DEMO_PORT) { $env:NEXUSDESK_DEMO_PORT } else { '8080' }
    Write-Host "NexusDesk demo: https://localhost:$port"
    return
}

if ($Mode -eq 'quickstart') {
    $script:ComposeArguments = @('-f', (Join-Path $PSScriptRoot 'deploy/quickstart/compose.yaml'))
    Invoke-Compose up -d --build --wait --wait-timeout 300
    $port = if ($env:NEXUSDESK_PORT) { $env:NEXUSDESK_PORT } else { '8080' }
    Write-Host "NexusDesk demo: https://localhost:$port"
    Write-Host 'Self-signed certificate; import the generated ca.crt as a trusted root to silence the browser warning.'
    return
}

if (-not (Test-Path -LiteralPath $environmentFile)) { throw 'Run init or copy deploy/production/.env.example to .env and configure credentials first.' }
$env:NEXUSDESK_RUNTIME_ENV = $environmentFile
$script:ComposeArguments = @('--env-file', $environmentFile, '-f', (Join-Path $PSScriptRoot 'deploy/production/compose.yaml'))
$databaseMode = Select-String -LiteralPath $environmentFile -Pattern '^NEXUSDESK_DATABASE_MODE=(.*)$' | Select-Object -Last 1
$databaseMode = if ($databaseMode) { $databaseMode.Matches[0].Groups[1].Value } else { 'external' }
if ($databaseMode -notin 'bundled','external') { throw 'NEXUSDESK_DATABASE_MODE must be bundled or external.' }

if ($Bundled) {
    $script:ComposeArguments += @('-f', (Join-Path $PSScriptRoot 'deploy/production/compose.bundled.yaml'))
} elseif ($databaseMode -eq 'bundled') {
    $script:ComposeArguments += @('-f', (Join-Path $PSScriptRoot 'deploy/production/compose.postgres.yaml'))
}

$placeholders = Select-String -LiteralPath $environmentFile -Pattern '^[A-Za-z_][A-Za-z0-9_]*=[^#]*REPLACE'
if ($Bundled) {
    $placeholders = $placeholders | Where-Object { $_.Line -notmatch '^AGENT_(DATABASE_URL|MILVUS_URL|MILVUS_TOKEN|KNOWLEDGE_S3_[A-Z_]+)=' }
}
if ($placeholders) { throw "Replace the REPLACE_* placeholders in $environmentFile before deploying." }
Invoke-Compose config -q
if ($Mode -eq 'doctor') {
    Write-Host 'Configuration OK.'
    return
}

if ($packaged -or $Pull) {
    Invoke-Compose pull
} else {
    Invoke-Compose build
}
$application = @('web','api','runtime-worker','channel-worker','knowledge-worker','memory-worker')
if ($Bundled) {
    Invoke-Compose up -d --wait --wait-timeout 300 postgres milvus minio
    Invoke-Compose run --rm --no-deps minio-init
    Invoke-Compose stop @application
} elseif ($databaseMode -eq 'bundled') {
    Invoke-Compose up -d --wait --wait-timeout 300 postgres
    Invoke-Compose stop @application
} else {
    Invoke-Compose stop
}

Invoke-Compose up --no-build --no-deps --force-recreate --exit-code-from migrate migrate
Invoke-Compose up -d --no-build --no-deps --wait --wait-timeout 300 @application
Write-Host 'NexusDesk services started. Open the configured web port.'

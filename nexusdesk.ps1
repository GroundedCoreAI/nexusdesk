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

function Initialize-SandboxService([string]$Project) {
    if (-not $env:NEXUSDESK_OPENSANDBOX_MODE) { return }
    try {
        $python = Get-Command python3 -ErrorAction SilentlyContinue
        if (-not $python) { $python = Get-Command python -ErrorAction Stop }
        & $python.Source (Join-Path $PSScriptRoot 'deploy/opensandbox/manage.py') prepare --project $Project
        if ($LASTEXITCODE -ne 0) { throw 'OpenSandbox preflight failed.' }
    } catch {
        Write-Warning 'OpenSandbox unavailable. Execution remains disabled. / 沙箱未就绪，执行保持禁用。'
    }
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
        'NEXUSDESK_DATABASE_MODE=bundled'
        'NEXUSDESK_PORT=8081'
        "POSTGRES_PASSWORD=$password"
        "AGENT_DATABASE_URL=postgresql+asyncpg://nexusdesk:${password}@postgres:5432/nexusdesk"
        "AGENT_INITIAL_ADMIN_PASSWORD=$(New-Secret)"
        "AGENT_API_TOKEN=$(New-Secret)"
    )
    $contents += Get-Content -LiteralPath "$environmentFile.example" | Where-Object {
        $_ -match '^(#|$|[A-Z][A-Z0-9_]*=)' -and
        $_ -notmatch '^# (NEXUSDESK_DATABASE_MODE|NEXUSDESK_PORT|POSTGRES_PASSWORD)=' -and
        $_ -notmatch '^AGENT_(DATABASE_URL|INITIAL_ADMIN_PASSWORD|API_TOKEN)='
    }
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
    Initialize-SandboxService 'nexusdesk-quickstart'
    $script:ComposeArguments = @('-f', (Join-Path $PSScriptRoot 'deploy/quickstart/compose.yaml'))
    Invoke-Compose up -d --build --wait --wait-timeout 300
    $port = if ($env:NEXUSDESK_PORT) { $env:NEXUSDESK_PORT } else { '8080' }
    Write-Host "NexusDesk demo: https://localhost:$port"
    Write-Host 'Self-signed certificate; import the generated ca.crt as a trusted root to silence the browser warning.'
    return
}

if (-not (Test-Path -LiteralPath $environmentFile)) { throw 'Run init or copy deploy/production/.env.example to .env and configure credentials first.' }
$databaseMode = Select-String -LiteralPath $environmentFile -Pattern '^NEXUSDESK_DATABASE_MODE=(.*)$' | Select-Object -Last 1
$databaseMode = if ($databaseMode) { $databaseMode.Matches[0].Groups[1].Value } else { 'external' }
if ($databaseMode -notin 'bundled','external') { throw 'NEXUSDESK_DATABASE_MODE must be bundled or external.' }

function Get-EnvValue([string]$name, [string]$defaultValue = '') {
    $match = Select-String -LiteralPath $environmentFile -Pattern "^$([regex]::Escape($name))=(.*)$" | Select-Object -Last 1
    if ($match) { return $match.Matches[0].Groups[1].Value }
    return $defaultValue
}

$composeEnvironmentFile = $environmentFile
$bundledEnvFile = $null
$midFile = Join-Path $PSScriptRoot 'deploy/production/compose-mid.yaml'
$composeFile = Join-Path $PSScriptRoot 'deploy/production/compose.yaml'
$env:NEXUSDESK_RUNTIME_ENV = $environmentFile
$script:ComposeArguments = @('--env-file', $composeEnvironmentFile, '-f', $composeFile)
if ($Bundled) {
    if (-not (Test-Path -LiteralPath $midFile)) { throw "Missing $midFile (required by -Bundled)." }
    $pgUser = Get-EnvValue 'POSTGRES_USER' 'nexusdesk'
    $pgDb = Get-EnvValue 'POSTGRES_DB' 'nexusdesk'
    $pgPassword = Get-EnvValue 'POSTGRES_PASSWORD'
    $minioUser = Get-EnvValue 'MINIO_ROOT_USER'
    $minioPassword = Get-EnvValue 'MINIO_ROOT_PASSWORD'
    $s3Bucket = Get-EnvValue 'KNOWLEDGE_S3_BUCKET' 'agent-knowledge'
    foreach ($pair in @(@('POSTGRES_PASSWORD', $pgPassword), @('MINIO_ROOT_USER', $minioUser), @('MINIO_ROOT_PASSWORD', $minioPassword))) {
        if (-not $pair[1]) { throw "-Bundled needs $($pair[0]) in $environmentFile (see deploy/production/.env.example)." }
    }
    $bundledLines = Get-Content -LiteralPath $environmentFile | Where-Object { $_ -notmatch '^AGENT_(DATABASE_URL|MILVUS_URL|MILVUS_TOKEN|KNOWLEDGE_S3_[A-Z_]+)=' }
    $bundledLines += @(
        ''
        '# Generated by nexusdesk.ps1 -Bundled for compose-mid.yaml'
        "AGENT_DATABASE_URL=postgresql+asyncpg://${pgUser}:${pgPassword}@postgres:5432/${pgDb}"
        'AGENT_MILVUS_URL=http://milvus:19530'
        'AGENT_MILVUS_TOKEN='
        'AGENT_KNOWLEDGE_S3_ENDPOINT=http://minio:9000'
        "AGENT_KNOWLEDGE_S3_BUCKET=${s3Bucket}"
        "AGENT_KNOWLEDGE_S3_ACCESS_KEY=${minioUser}"
        "AGENT_KNOWLEDGE_S3_SECRET_KEY=${minioPassword}"
    )
    $bundledEnvFile = [IO.Path]::GetTempFileName()
    [IO.File]::WriteAllLines($bundledEnvFile, [string[]]$bundledLines, [Text.UTF8Encoding]::new($false))
    $composeEnvironmentFile = $bundledEnvFile
    $env:NEXUSDESK_RUNTIME_ENV = $bundledEnvFile
    $script:ComposeArguments = @('--env-file', $composeEnvironmentFile, '-f', $composeFile, '-f', $midFile, '--profile', 'postgres', '--profile', 'minio', '--profile', 'milvus')
} elseif ($databaseMode -eq 'bundled') {
    if (-not (Test-Path -LiteralPath $midFile)) { throw "Missing $midFile (required for bundled PostgreSQL)." }
    $script:ComposeArguments = @('--env-file', $composeEnvironmentFile, '-f', $composeFile, '-f', $midFile, '--profile', 'postgres')
}

$placeholders = Select-String -LiteralPath $environmentFile -Pattern '^[A-Za-z_][A-Za-z0-9_]*=[^#]*REPLACE'
if ($Bundled) {
    $placeholders = $placeholders | Where-Object { $_.Line -notmatch '^AGENT_(DATABASE_URL|MILVUS_URL|MILVUS_TOKEN|KNOWLEDGE_S3_[A-Z_]+)=' }
}
if ($placeholders) { throw "Replace the REPLACE_* placeholders in $environmentFile before deploying." }
Invoke-Compose config -q
if ($Mode -eq 'doctor') {
    if ($bundledEnvFile) { Remove-Item -LiteralPath $bundledEnvFile -ErrorAction SilentlyContinue }
    Write-Host 'Configuration OK.'
    return
}

Initialize-SandboxService 'nexusdesk-production'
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
if ($bundledEnvFile) { Remove-Item -LiteralPath $bundledEnvFile -ErrorAction SilentlyContinue }
Write-Host 'NexusDesk services started. Open the configured web port.'

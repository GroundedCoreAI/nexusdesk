#!/bin/sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
ENV_FILE="$ROOT/deploy/production/.env"
if [ -e "$ENV_FILE" ]; then
    printf '%s\n' "Production configuration already exists: $ENV_FILE"
    exit 0
fi

secret() {
    value=$(od -An -N32 -tx1 /dev/urandom | tr -d ' \n')
    [ "${#value}" -eq 64 ]
    printf '%s' "$value"
}

umask 077
# Prepare the complete file before publishing it, and preserve an existing file
# if two operators run init at the same time.
TEMP=$(mktemp "$ENV_FILE.tmp.XXXXXX")
trap 'rm -f "$TEMP"' 0
trap 'exit 1' HUP INT TERM

DB_PASSWORD=$(secret)
ADMIN_PASSWORD=$(secret)
API_TOKEN=$(secret)
OPERATOR_TOKEN=$(secret)
VIEWER_TOKEN=$(secret)
cat > "$TEMP" <<EOF
# To use an external database, set NEXUSDESK_DATABASE_MODE=external and update AGENT_DATABASE_URL.
NEXUSDESK_DATABASE_MODE=bundled
NEXUSDESK_BIND=127.0.0.1
NEXUSDESK_PORT=8081
POSTGRES_PASSWORD=$DB_PASSWORD
AGENT_DATABASE_URL=postgresql+asyncpg://nexusdesk:$DB_PASSWORD@postgres:5432/nexusdesk
AGENT_INITIAL_ADMIN_PASSWORD=$ADMIN_PASSWORD
AGENT_API_TOKEN=$API_TOKEN
AGENT_OPERATOR_API_TOKEN=$OPERATOR_TOKEN
AGENT_VIEWER_API_TOKEN=$VIEWER_TOKEN
AGENT_REQUIRE_PASSWORD_CHANGE=true
AGENT_MODEL_BACKEND=unconfigured
AGENT_SERVICE_APP_EXAMPLES_ENABLED=true
AGENT_SEED_INDUSTRIES=true
AGENT_SEED_SAMPLE_SKILLS=true
AGENT_SEED_MEMORY_DEMO=false
EOF
if ln "$TEMP" "$ENV_FILE"; then
    printf '%s\n' "Created $ENV_FILE. The initial admin password is in AGENT_INITIAL_ADMIN_PASSWORD."
else
    [ -f "$ENV_FILE" ] || exit 1
    printf '%s\n' "Production configuration already exists: $ENV_FILE"
fi

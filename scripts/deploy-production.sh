#!/usr/bin/env sh
# One-command production deployment for a Linux host.
#
#   sh scripts/deploy-production.sh --ref v0.3.0
#
# The production stack reuses external middleware (PostgreSQL, Milvus, S3) and
# is defined by deploy/production/compose.yaml. This script performs the same
# build/migrate/start sequence as `sh nexusdesk deploy`, plus the checks and
# failure handling a production host needs:
#
#   - refuse to run without deploy/production/.env, with REPLACE_* placeholders
#     still in it, or with an invalid compose configuration (validated before
#     anything is built);
#   - optionally fetch and check out a release tag/branch first, refusing a
#     dirty work tree;
#   - stop every running service, including channel-worker and memory-worker,
#     which the old sequence left running against the database during the
#     migration window;
#   - run the one-shot migrate service exactly once (the old sequence started
#     it a second time through the final `up --wait`);
#   - fail loudly with a recovery hint when migrate or a health check fails.
#
# It never touches the database. Backing up the database and the credential
# volume is still the operator's job; see deploy/README.md.
#
# Options:
#   --ref <git-ref>     Fetch origin, require a clean tree, then check out <ref>
#                       before deploying. Use a release tag or release branch;
#                       do not track `integration` in production.
#   --bundled           Also start the single-host bundled middleware
#                       (deploy/production/compose-mid.yaml profiles postgres,
#                       milvus and minio): PostgreSQL with pgvector, Milvus
#                       standalone and MinIO. Requires POSTGRES_PASSWORD,
#                       MINIO_ROOT_USER and MINIO_ROOT_PASSWORD in the env file.
#   --pull              Pull the images instead of building them. Requires
#                       NEXUSDESK_IMAGE_REGISTRY and NEXUSDESK_VERSION in the
#                       env file and registry credentials on the host.
#   --no-build          Start the images already present on the host.
#   --check             Validate the configuration only; build and start nothing.
#   -h, --help          Show this help.
#
# Environment:
#   NEXUSDESK_ENV_FILE     Env file path (default deploy/production/.env).
#   COMPOSE_WAIT_TIMEOUT   Healthcheck budget in seconds (default 300).

set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
ENV_FILE="${NEXUSDESK_ENV_FILE:-$ROOT/deploy/production/.env}"
case "$ENV_FILE" in
  /*) ;;
  *) ENV_FILE="$PWD/$ENV_FILE" ;;
esac
COMPOSE_FILE="$ROOT/deploy/production/compose.yaml"
MID_FILE="$ROOT/deploy/production/compose-mid.yaml"
WAIT_TIMEOUT="${COMPOSE_WAIT_TIMEOUT:-300}"
PACKAGE="$ROOT/deploy/release.env"
export NEXUSDESK_RUNTIME_ENV="$ENV_FILE"

REF=""
BUILD=1
PULL=0
CHECK=0
BUNDLED=0
POSTGRES=0
if [ -f "$PACKAGE" ]; then
  set -a
  . "$PACKAGE"
  set +a
  PULL=1
  BUILD=0
fi

# The application services started at the end of a deployment. Kept in one
# place so the external and bundled flows cannot drift apart.
APP_SERVICES="web workspace api runtime-worker channel-worker knowledge-worker memory-worker"

usage() {
  sed -n '2,44p' "$0" | sed -E 's/^# ?/ /'
}

die() {
  printf 'ERROR: %s\n' "$*" >&2
  printf '%s\n' \
    'Recovery: fix the reported failure, then re-run this script.' \
    'Image rollback: re-run with --ref <previous-release-tag>.' \
    'Migrations are forward-only: restore the pre-upgrade database backup, not just the image.' >&2
  exit 1
}

info() {
  printf '==> %s\n' "$*"
}

while [ $# -gt 0 ]; do
  case "$1" in
    --ref)
      [ "$#" -ge 2 ] || die "--ref needs a value"
      REF=$2
      shift 2
      ;;
    --ref=*)
      REF=${1#--ref=}
      shift
      ;;
    --bundled)
      BUNDLED=1
      shift
      ;;
    --pull)
      PULL=1
      BUILD=0
      shift
      ;;
    --no-build)
      BUILD=0
      PULL=0
      shift
      ;;
    --check)
      CHECK=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      die "unknown argument: $1 (try --help)"
      ;;
  esac
done

command -v docker >/dev/null 2>&1 || die "Install Docker Engine/Desktop with Compose v2 first."
docker compose version >/dev/null 2>&1 || die "This script needs Docker Compose v2."
[ -f "$ENV_FILE" ] || die "No $ENV_FILE. Copy deploy/production/.env.example to .env and fill it in."
[ -f "$COMPOSE_FILE" ] || die "Missing $COMPOSE_FILE."
DATABASE_MODE=$(sed -n 's/^NEXUSDESK_DATABASE_MODE=\(.*\)$/\1/p' "$ENV_FILE" | tail -n 1 | tr -d '\r')
case "$DATABASE_MODE" in
  bundled) POSTGRES=1 ;;
  external|"") ;;
  *) die "NEXUSDESK_DATABASE_MODE must be bundled or external." ;;
esac
env_value() {
  sed -n "s/^$1=\(.*\)$/\1/p" "$ENV_FILE" | tail -n 1 | tr -d '\r'
}

if [ "$BUNDLED" -eq 1 ]; then
  [ -f "$MID_FILE" ] || die "Missing $MID_FILE (required by --bundled)."
  for var in POSTGRES_PASSWORD MINIO_ROOT_USER MINIO_ROOT_PASSWORD; do
    value=$(env_value "$var")
    [ -n "$value" ] || die "--bundled needs $var in $ENV_FILE (see deploy/production/.env.example)."
  done
elif [ "$POSTGRES" -eq 1 ]; then
  [ -f "$MID_FILE" ] || die "Missing $MID_FILE (required for bundled PostgreSQL)."
fi

# Bundled middleware needs connection settings that point at the compose
# service names. Keep them out of compose-mid.yaml (middleware only) and out of
# the operator's .env (external settings): generate a private env file for
# this invocation, overriding only the middleware keys.
COMPOSE_ENV_FILE="$ENV_FILE"
if [ "$BUNDLED" -eq 1 ]; then
  BUNDLED_ENV=$(mktemp "${TMPDIR:-/tmp}/nexusdesk-bundled-env.XXXXXX")
  trap 'rm -f "$BUNDLED_ENV"' EXIT INT TERM
  chmod 600 "$BUNDLED_ENV"
  PG_USER=$(env_value POSTGRES_USER); [ -n "$PG_USER" ] || PG_USER=nexusdesk
  PG_DB=$(env_value POSTGRES_DB); [ -n "$PG_DB" ] || PG_DB=nexusdesk
  S3_BUCKET=$(env_value KNOWLEDGE_S3_BUCKET); [ -n "$S3_BUCKET" ] || S3_BUCKET=agent-knowledge
  grep -vE '^AGENT_(DATABASE_URL|MILVUS_URL|MILVUS_TOKEN|KNOWLEDGE_S3_[A-Z_]+)=' "$ENV_FILE" > "$BUNDLED_ENV"
  {
    printf '\n# Generated by deploy-production.sh --bundled for compose-mid.yaml\n'
    printf 'AGENT_DATABASE_URL=postgresql+asyncpg://%s:%s@postgres:5432/%s\n' "$PG_USER" "$(env_value POSTGRES_PASSWORD)" "$PG_DB"
    printf 'AGENT_MILVUS_URL=http://milvus:19530\n'
    printf 'AGENT_MILVUS_TOKEN=\n'
    printf 'AGENT_KNOWLEDGE_S3_ENDPOINT=http://minio:9000\n'
    printf 'AGENT_KNOWLEDGE_S3_BUCKET=%s\n' "$S3_BUCKET"
    printf 'AGENT_KNOWLEDGE_S3_ACCESS_KEY=%s\n' "$(env_value MINIO_ROOT_USER)"
    printf 'AGENT_KNOWLEDGE_S3_SECRET_KEY=%s\n' "$(env_value MINIO_ROOT_PASSWORD)"
  } >> "$BUNDLED_ENV"
  COMPOSE_ENV_FILE="$BUNDLED_ENV"
  export NEXUSDESK_RUNTIME_ENV="$BUNDLED_ENV"
fi

dc() {
  if [ "$BUNDLED" -eq 1 ]; then
    docker compose --env-file "$COMPOSE_ENV_FILE" -f "$COMPOSE_FILE" -f "$MID_FILE" \
      --profile postgres --profile minio --profile milvus "$@"
  elif [ "$POSTGRES" -eq 1 ]; then
    docker compose --env-file "$COMPOSE_ENV_FILE" -f "$COMPOSE_FILE" -f "$MID_FILE" \
      --profile postgres "$@"
  else
    docker compose --env-file "$COMPOSE_ENV_FILE" -f "$COMPOSE_FILE" "$@"
  fi
}

# 1. Optional git update, pinned to an explicit release ref.
if [ -n "$REF" ]; then
  command -v git >/dev/null 2>&1 || die "--ref needs git on the host."
  [ -d "$ROOT/.git" ] || die "--ref needs a git checkout; $ROOT is not one."
  [ -z "$(git -C "$ROOT" status --porcelain)" ] || die "Working tree is dirty; commit or stash changes before --ref."
  info "Fetching origin (tags and prune) for $REF"
  git -C "$ROOT" fetch origin --tags --prune || die "git fetch failed; check the remote and credentials."
  if git -C "$ROOT" show-ref --verify --quiet "refs/remotes/origin/$REF"; then
    TARGET="refs/remotes/origin/$REF"
  else
    TARGET="$REF"
  fi
  COMMIT=$(git -C "$ROOT" rev-parse --verify --end-of-options "$TARGET^{commit}") || die "Cannot resolve release ref $REF."
  git -C "$ROOT" checkout --quiet --detach "$COMMIT" || die "Cannot check out $REF."
  SHA_SHORT=$(git -C "$ROOT" rev-parse HEAD | cut -c1-12)
  # Pin the image tag to the release commit for this run, so a pulled image
  # and the checked-out compose file always belong to the same commit. This
  # overrides NEXUSDESK_VERSION from the env file for this invocation only.
  export NEXUSDESK_VERSION="$SHA_SHORT"
  info "Deploying $(git -C "$ROOT" rev-parse --short HEAD) ($REF), image tag $SHA_SHORT"
fi

# 2. Refuse unresolved template placeholders. Only assignment lines count, so
#    comments that mention REPLACE do not trip this check. In bundled mode the
#    overlay replaces the middleware keys itself, so leftover external
#    placeholders there are harmless (they are overridden, not used).
if [ "$BUNDLED" -eq 1 ]; then
  UNRESOLVED=$(grep -E '^[A-Za-z_][A-Za-z0-9_]*=[^#]*REPLACE' "$ENV_FILE" \
    | grep -vE '^AGENT_(DATABASE_URL|MILVUS_URL|MILVUS_TOKEN|KNOWLEDGE_S3_[A-Z_]+)=' || true)
else
  UNRESOLVED=$(grep -E '^[A-Za-z_][A-Za-z0-9_]*=[^#]*REPLACE' "$ENV_FILE" || true)
fi
if [ -n "$UNRESOLVED" ]; then
  printf '%s\n' "$UNRESOLVED" | sed -E 's/=.*/=<unresolved>/' >&2
  die "Replace the REPLACE_* placeholders in $ENV_FILE before deploying."
fi

# 3. Validate the compose file before building or touching the running stack.
info "Validating compose configuration"
dc config -q || die "Compose configuration is invalid; nothing was built or restarted."

if [ "$CHECK" -eq 1 ]; then
  info "Configuration OK; nothing was built or started."
  exit 0
fi

# The sandbox project is independent of the application stop/migrate sequence.
if [ -n "${NEXUSDESK_OPENSANDBOX_MODE:-}" ]; then
  if ! python3 "$ROOT/deploy/opensandbox/manage.py" prepare --project nexusdesk-production; then
    echo "OpenSandbox unavailable. Execution remains disabled. / 沙箱未就绪，执行保持禁用。" >&2
  fi
fi

# 4. Build or pull images.
if [ "$PULL" -eq 1 ]; then
  # Shell environment wins over the env file, so `--ref` (which exports a SHA
  # NEXUSDESK_VERSION) satisfies the checks below without editing .env.
  REGISTRY_VALUE="${NEXUSDESK_IMAGE_REGISTRY:-$(sed -n 's/^NEXUSDESK_IMAGE_REGISTRY=\(.*\)$/\1/p' "$ENV_FILE" | tail -n 1)}"
  VERSION_VALUE="${NEXUSDESK_VERSION:-$(sed -n 's/^NEXUSDESK_VERSION=\(.*\)$/\1/p' "$ENV_FILE" | tail -n 1)}"
  [ -n "$REGISTRY_VALUE" ] || die "--pull needs NEXUSDESK_IMAGE_REGISTRY in $ENV_FILE (see deploy/production/.env.example)."
  [ -n "$VERSION_VALUE" ] && [ "$VERSION_VALUE" != "local" ] \
    || die "--pull needs a published image tag: pass --ref or set NEXUSDESK_VERSION in $ENV_FILE."
  info "Pulling images"
  dc pull || die "Image pull failed; check the registry prefix/tag and 'docker login'."
elif [ "$BUILD" -eq 1 ]; then
  info "Building images"
  dc build || die "Image build failed; the running stack was not touched."
else
  info "Reusing the images already present on the host"
fi

# 5. Bring the bundled datastores up and keep them running across the migration
#    window; only the application containers are stopped. In external mode every
#    service of this project is stopped, as before.
if [ "$BUNDLED" -eq 1 ]; then
  info "Starting bundled middleware (postgres, milvus, minio)"
  dc up -d --wait --wait-timeout "$WAIT_TIMEOUT" postgres milvus minio \
    || die "Bundled middleware failed to become healthy; inspect its logs."
  info "Creating the knowledge bucket (idempotent)"
  dc run --rm --no-deps minio-init \
    || die "The MinIO bucket initializer failed; check MINIO_* credentials and the minio logs."
  info "Stopping application services (middleware keeps running)"
  # shellcheck disable=SC2086 -- APP_SERVICES intentionally word-splits.
  dc stop $APP_SERVICES || die "Failed to stop the application services; nothing was migrated."
elif [ "$POSTGRES" -eq 1 ]; then
  info "Starting bundled PostgreSQL"
  dc up -d --wait --wait-timeout "$WAIT_TIMEOUT" postgres || die "PostgreSQL failed its health check."
  dc stop $APP_SERVICES || die "Failed to stop the application services; nothing was migrated."
else
  # A migration must never run while an old container still serves traffic or
  # claims work.
  info "Stopping every application service"
  dc stop || die "Failed to stop the running services; nothing was migrated."
fi

# 6. Run migrations exactly once (one-shot service).
info "Running migrations and configured storage checks"
dc up --no-build --no-deps --force-recreate --exit-code-from migrate migrate \
  || die "migrate failed. Application services are stopped and were not restarted."

# 7. Start the application services without starting migrate a second time.
info "Starting application services (healthcheck budget ${WAIT_TIMEOUT}s)"
# shellcheck disable=SC2086 -- APP_SERVICES intentionally word-splits.
dc up -d --no-build --no-deps --wait --wait-timeout "$WAIT_TIMEOUT" $APP_SERVICES \
  || die "A service failed its health check. Inspect 'docker compose ... ps' and 'logs' before retrying."

info "Deployment finished"
dc ps

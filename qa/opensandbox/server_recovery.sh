#!/bin/sh
# Run on the QA gateway host. The only writable database is a disposable tmpfs.
set -eu
umask 077
case "${1:-}" in
    loss|crash|drain|transport) mode="$1" ;;
    *) echo "Usage: $0 loss|crash|drain|transport" >&2; exit 2 ;;
esac
command -v docker >/dev/null 2>&1 || { echo "Install Docker first." >&2; exit 1; }
root=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$root/.."
test -s osb-link/worker.env && test -s gateways/combined.pem || {
    echo "Run from the QA host with private worker settings and trust bundle." >&2
    exit 1
}
worker=nexusdesk-production-runtime-worker-1
app=$(docker inspect --type container --format '{{.Image}}' "$worker")
pg=$(docker inspect --type container --format '{{.Image}}' nexusdesk-production-postgres-1)
out=$(mktemp -d "$PWD/qa-recovery.XXXXXXXX")
mkdir "$out/socket"
echo "Private evidence: $out" >&2
db=$(docker run --rm -d --network none --memory 320m --cpus 0.65 \
    --tmpfs /var/lib/postgresql/data:rw,size=200m \
    -v "$out/socket:/var/run/postgresql" -e POSTGRES_HOST_AUTH_METHOD=trust \
    -e POSTGRES_DB=sandbox_rehearsal --pull never "$pg" \
    postgres -c listen_addresses='' -c shared_buffers=24MB)
trap 'docker stop "$db" >/dev/null' EXIT
trap 'exit 1' HUP INT TERM
i=0
until docker exec "$db" sh -c 'test "$(cat /proc/1/comm)" = postgres && pg_isready -q -U postgres -d sandbox_rehearsal'; do
    i=$((i+1))
    if [ "$i" -ge 30 ]; then echo "Disposable database unavailable." >&2; exit 1; fi
    sleep 1
done
url='postgresql+asyncpg://postgres@/sandbox_rehearsal?host=/qa-socket'
# No network or worker credentials for the disposable migration.
docker run --rm --pull never --network none --cap-drop ALL \
    --security-opt no-new-privileges --memory 384m --cpus 0.65 \
    -v "$out/socket:/qa-socket" -e "AGENT_DATABASE_URL=$url" -w /app "$app" \
    alembic upgrade head >"$out/migration.log" 2>&1
docker run --rm --pull never --network "container:$worker" --cap-drop ALL \
    --security-opt no-new-privileges --memory 640m --cpus 0.65 \
    --env-file osb-link/worker.env -v "$out/socket:/qa-socket" \
    -e "AGENT_DATABASE_URL=$url" \
    -v "$root/server_recovery.py:/trial/server_recovery.py:ro" \
    -v "$PWD/gateways/combined.pem:/app/osb-ca.pem:ro" -w /app "$app" \
    python /trial/server_recovery.py "$mode" >"$out/result.jsonl"
cat "$out/result.jsonl"

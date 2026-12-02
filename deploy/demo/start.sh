#!/bin/sh
set -eu

umask 077
export PGDATA=/data/postgres
mkdir -p /tmp/nexusdesk-postgres
if [ ! -f "$PGDATA/PG_VERSION" ]; then
    STAGING=$(mktemp -d /data/postgres.init.XXXXXX)
    trap 'rm -rf "$STAGING"' 0
    trap 'exit 1' HUP INT TERM
    initdb --auth-local=peer --auth-host=scram-sha-256 --encoding=UTF8 --locale=C -D "$STAGING"
    [ ! -e "$PGDATA" ]
    mv -T "$STAGING" "$PGDATA"
    trap - 0 HUP INT TERM
fi
exec supervisord -c /app/deploy/demo-supervisord.conf

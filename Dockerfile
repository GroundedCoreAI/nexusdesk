ARG NODE_IMAGE=node:22-alpine
ARG PYTHON_IMAGE=python:3.12-slim-bookworm
ARG NGINX_IMAGE=nginx:1.28-alpine
# Codex CLI build stage. Node is only needed to unpack the npm package at build
# time: the runtime ships the native binary and never carries a Node runtime.
# The binary itself is statically linked against musl, so the Debian *build*
# image choice does not constrain the base image that runs it.
# `node:22-slim-bookworm` is the canonical Debian Bookworm slim tag; the older
# `node:22-bookworm-slim` spelling is kept here as an overridable default only
# because several regional registries mirror that alias but not the canonical
# one. Deployments can switch with `CODEX_BUILD_IMAGE` in .env.
ARG CODEX_BUILD_IMAGE=node:22-slim-bookworm
# Pin the exact CLI version. npm publishes platform builds as separate versions
# of the same package (`@openai/codex@<version>-linux-x64`), so a release can
# exist without a linux-x64 build (0.177.1 does). npm silently skips a missing
# optional dependency, which would install a CLI that starts and then cannot
# find its binary. Bumping this argument is therefore always paired with the
# build-time verification below.
ARG CODEX_CLI_VERSION=0.177.0
FROM ${NODE_IMAGE} AS frontend-build
WORKDIR /build
# Only the quickstart image opts in (see deploy/quickstart/compose.yaml and the
# CD workflow); every other build leaves the login form empty.
ARG VITE_PREFILL_LOGIN=false
ENV VITE_PREFILL_LOGIN=${VITE_PREFILL_LOGIN}
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Workspace is built as its own image so production can run it in a separate
# container and expose it only through the web tier's /workspace/ location.
FROM ${NODE_IMAGE} AS workspace-build
WORKDIR /build
COPY frontend-workspace/package.json frontend-workspace/package-lock.json ./
RUN npm ci
COPY frontend-workspace/index.html frontend-workspace/vite.config.ts frontend-workspace/tsconfig.json ./
COPY frontend-workspace/src ./src
# The workspace intentionally reuses a few console-owned styles, assets and
# types. Copy only those files: the build must not depend on the whole console
# tree being present in the context.
COPY frontend/src/styles/typography-tokens.css /frontend/src/styles/typography-tokens.css
COPY frontend/public/images/nexusdesk-mark.png /frontend/public/images/nexusdesk-mark.png
COPY frontend/src/features/agents/employeeTeamTypes.ts /frontend/src/features/agents/employeeTeamTypes.ts
RUN npm run build

FROM ${NGINX_IMAGE} AS workspace
COPY --from=workspace-build /build/dist /usr/share/nginx/html
COPY deploy/production/workspace.nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 8080

# Stage A Codex CLI, installed from the official npm distribution.
#
# Only the platform vendor tree is copied into the app image: `bin/codex` is a
# statically linked musl binary that resolves its bundled resources and helper
# binaries relative to its own path, so the `vendor/<triple>/` layout must stay
# intact. `/opt/nexusdesk/codex/bin/codex` is a stable symlink into that tree so
# one deployment path works for both amd64 and arm64 images.
FROM ${CODEX_BUILD_IMAGE} AS codex-cli
ARG CODEX_CLI_VERSION
RUN set -eu; \
    npm install --no-fund --no-audit --prefix /opt/nexusdesk/.codex-src "@openai/codex@${CODEX_CLI_VERSION}"; \
    vendor="$(cd /opt/nexusdesk/.codex-src/node_modules/@openai 2>/dev/null && ls -d codex-linux-*/vendor/* 2>/dev/null | head -n1 || true)"; \
    if [ -z "$vendor" ]; then \
      echo "ERROR: @openai/codex@${CODEX_CLI_VERSION} ships no Linux platform build; pick a version that does" >&2; \
      exit 1; \
    fi; \
    mkdir -p /opt/nexusdesk/codex/vendor /opt/nexusdesk/codex/bin; \
    cp -a "/opt/nexusdesk/.codex-src/node_modules/@openai/${vendor}" /opt/nexusdesk/codex/vendor/; \
    ln -sfn "/opt/nexusdesk/codex/vendor/$(basename "$vendor")/bin/codex" /opt/nexusdesk/codex/bin/codex; \
    rm -rf /opt/nexusdesk/.codex-src
# Fail the build instead of shipping a broken lane: the CLI must report the
# pinned version, expose the exec protocol surface the adapter drives
# (`--ephemeral`), and record what was installed for operators and probes.
RUN set -eu; \
    cli=/opt/nexusdesk/codex/bin/codex; \
    test -x "$cli"; \
    version="$("$cli" --version | grep -oE '[0-9]+\.[0-9]+\.[0-9]+' | head -n1)"; \
    if [ "$version" != "${CODEX_CLI_VERSION}" ]; then \
      echo "ERROR: CLI reports '${version}', pinned ${CODEX_CLI_VERSION}" >&2; \
      exit 1; \
    fi; \
    if ! "$cli" exec --help | grep -q -- "--ephemeral"; then \
      echo "ERROR: codex exec does not accept --ephemeral" >&2; \
      exit 1; \
    fi; \
    printf 'codex=%s\nbinary=%s\n' "$version" "$(readlink -f "$cli")" \
      > /opt/nexusdesk/codex/VERSION

FROM ${PYTHON_IMAGE} AS backend
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 UV_LINK_MODE=copy PATH=/app/.venv/bin:$PATH
WORKDIR /app
# Package index overrides. The committed uv.lock pins pypi.org URLs, so the
# default below keeps the reproducible `--frozen` path used by CI. Deployments
# whose build hosts cannot reach pypi.org set PIP_INDEX_URL / UV_INDEX_URL to a
# mirror (e.g. https://mirrors.cloud.tencent.com/pypi/simple/) in .env; a
# non-empty UV_INDEX_URL drops `--frozen` so uv resolves against that mirror.
ARG PIP_INDEX_URL=https://pypi.org/simple
ARG UV_INDEX_URL=
RUN pip install --no-cache-dir --index-url "${PIP_INDEX_URL}" uv==0.7.21 \
    && useradd --uid 10001 --create-home nexusdesk && mkdir -p /data/credentials \
    && chown -R nexusdesk:nexusdesk /data
COPY backend/pyproject.toml backend/uv.lock ./
RUN if [ -n "${UV_INDEX_URL}" ]; then \
      uv sync --no-dev --no-install-project --index-url "${UV_INDEX_URL}"; \
    else \
      uv sync --frozen --no-dev --no-install-project; \
    fi
COPY backend/src ./src
COPY backend/migrations ./migrations
COPY backend/alembic.ini ./
COPY deploy/container ./deploy
# Bundled official resource pack for the demo startup importer
# (NEXUSDESK_RESOURCES_ROOT can point at another catalog in deployment).
COPY backend/examples/resources ./examples/resources
RUN if [ -n "${UV_INDEX_URL}" ]; then \
      uv sync --no-dev --no-editable --index-url "${UV_INDEX_URL}"; \
    else \
      uv sync --frozen --no-dev --no-editable; \
    fi
# The Codex CLI lives on the same filesystem as the process that spawns it, so
# an enabled deployment needs no host bind mount. Ownership matches the non-root
# runtime user. Installing it does not enable it: the Phase 5 switches and both
# allowlists stay closed until a deployment sets them, and the CLI is only read
# when a Codex Run actually starts.
ARG CODEX_CLI_VERSION
COPY --from=codex-cli --chown=10001:10001 /opt/nexusdesk/codex /opt/nexusdesk/codex
ENV AGENT_CODEX_CLI_EXECUTABLE_PATH=/opt/nexusdesk/codex/bin/codex \
    AGENT_CODEX_PATH_ENV=/opt/nexusdesk/codex/bin:/usr/local/bin:/usr/bin:/bin
LABEL com.nexusdesk.codex.version=${CODEX_CLI_VERSION}
USER nexusdesk
CMD ["uvicorn", "agent_platform.applications.customer_service.main:app", "--host", "0.0.0.0", "--port", "8000"]

FROM backend AS quickstart
USER root
RUN apt-get update && apt-get install -y --no-install-recommends nginx supervisor tini && rm -rf /var/lib/apt/lists/*
COPY --from=frontend-build /build/dist /app/web
COPY --from=workspace-build /build/dist /app/web/workspace
COPY deploy/quickstart/supervisord.conf /app/deploy/supervisord.conf
COPY deploy/quickstart/uvicorn-logging.yaml /app/deploy/uvicorn-logging.yaml
COPY deploy/quickstart/nginx.conf.template /app/deploy/nginx.conf.template
USER nexusdesk
EXPOSE 8080
ENTRYPOINT ["/usr/bin/tini", "--", "python", "/app/deploy/bootstrap.py", "quickstart"]

# The standalone Demo retains the bookworm PostgreSQL major for its data volume.
FROM ${PYTHON_IMAGE} AS demo-vector
ARG PGVECTOR_VERSION=0.8.1
RUN apt-get update && apt-get install -y --no-install-recommends build-essential ca-certificates git postgresql-server-dev-15 \
    && git clone --depth 1 --branch "v${PGVECTOR_VERSION}" https://github.com/pgvector/pgvector.git /pgvector \
    && make -C /pgvector OPTFLAGS="" \
    && make -C /pgvector DESTDIR=/extension install

FROM quickstart AS demo-standalone
USER root
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-15 \
    && rm -rf /var/lib/apt/lists/* /var/lib/postgresql/15/main
COPY --from=demo-vector /extension/ /
COPY backend/examples/mock_business/*.py /app/mock_business/
COPY backend/examples/mock_business/star_mall /app/mock_business/star_mall
COPY deploy/demo/start.sh /app/deploy/start-demo.sh
COPY deploy/demo/supervisord.conf /app/deploy/demo-supervisord.conf
COPY deploy/demo/supervisor_failure.py /app/deploy/demo-failure.py
ENV PATH=/usr/lib/postgresql/15/bin:$PATH \
    AGENT_DATABASE_URL=postgresql+asyncpg://nexusdesk@/postgres?host=/tmp/nexusdesk-postgres \
    AGENT_ENVIRONMENT=production AGENT_QUICKSTART_MODE=true AGENT_EMBEDDED_WORKER=true \
    AGENT_SEED_EXECUTION_GOVERNANCE_DEMO=true \
    AGENT_MODEL_BACKEND=demo AGENT_REQUIRE_PASSWORD_CHANGE=false \
    AGENT_MODEL_CREDENTIAL_KEY_FILE=/data/credentials/master.key \
    AGENT_EXECUTION_CREDENTIAL_KEY_FILE=/data/credentials/execution.key \
    AGENT_EXECUTION_WORKDIR_ROOT=/data/execution \
    AGENT_EXAMPLE_MOCK_BASE_URL=http://127.0.0.1:8010 AGENT_TOOL_ALLOW_PRIVATE_NETWORKS=true \
    AGENT_TOOL_ALLOWED_HOSTS='["127.0.0.1","localhost"]'
USER nexusdesk
HEALTHCHECK --start-period=120s --interval=10s --timeout=8s --retries=6 \
    CMD python /app/deploy/healthcheck.py quickstart
STOPSIGNAL SIGTERM
ENTRYPOINT ["/usr/bin/tini", "--", "/bin/sh", "/app/deploy/start-demo.sh"]
CMD []

FROM ${NGINX_IMAGE} AS web
COPY --from=frontend-build /build/dist /usr/share/nginx/html
COPY deploy/production/nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 8080

ARG NODE_IMAGE=node:22-alpine
ARG PYTHON_IMAGE=python:3.12-slim-bookworm
ARG NGINX_IMAGE=nginx:1.28-alpine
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
COPY frontend/src/shared/api/webSession.ts /frontend/src/shared/api/webSession.ts
COPY frontend/src/styles/typography-tokens.css /frontend/src/styles/typography-tokens.css
COPY frontend/public/images/nexusdesk-mark.png /frontend/public/images/nexusdesk-mark.png
COPY frontend/src/features/agents/employeeTeamTypes.ts /frontend/src/features/agents/employeeTeamTypes.ts
RUN npm run build

FROM ${NGINX_IMAGE} AS workspace
COPY --from=workspace-build /build/dist /usr/share/nginx/html
COPY deploy/production/workspace.nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 8080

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
    AGENT_EXECUTION_RESOURCE_MEMORY_BYTES=1073741824 \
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

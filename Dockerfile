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

FROM ${PYTHON_IMAGE} AS backend
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 UV_LINK_MODE=copy PATH=/app/.venv/bin:$PATH
WORKDIR /app
RUN pip install --no-cache-dir uv==0.7.21 && useradd --uid 10001 --create-home nexusdesk && mkdir -p /data/credentials && chown -R nexusdesk:nexusdesk /data
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/src ./src
COPY backend/migrations ./migrations
COPY backend/alembic.ini ./
COPY deploy/container ./deploy
RUN uv sync --frozen --no-dev --no-editable
USER nexusdesk
CMD ["uvicorn", "agent_platform.applications.customer_service.main:app", "--host", "0.0.0.0", "--port", "8000"]

FROM backend AS quickstart
USER root
RUN apt-get update && apt-get install -y --no-install-recommends nginx supervisor tini && rm -rf /var/lib/apt/lists/*
COPY --from=frontend-build /build/dist /app/web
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
COPY deploy/demo/start.sh /app/deploy/start-demo.sh
COPY deploy/demo/supervisord.conf /app/deploy/demo-supervisord.conf
COPY deploy/demo/supervisor_failure.py /app/deploy/demo-failure.py
ENV PATH=/usr/lib/postgresql/15/bin:$PATH \
    AGENT_DATABASE_URL=postgresql+asyncpg://nexusdesk@/postgres?host=/tmp/nexusdesk-postgres \
    AGENT_ENVIRONMENT=production AGENT_QUICKSTART_MODE=true AGENT_EMBEDDED_WORKER=true \
    AGENT_MODEL_BACKEND=demo AGENT_REQUIRE_PASSWORD_CHANGE=false \
    AGENT_SEED_INDUSTRIES=true AGENT_SEED_SAMPLE_SKILLS=true AGENT_SERVICE_APP_EXAMPLES_ENABLED=true \
    AGENT_MODEL_CREDENTIAL_KEY_FILE=/data/credentials/master.key \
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

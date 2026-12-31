FROM node:22-bookworm-slim@sha256:bb1bfa8eeb0ecbb463fc52f1b689d147b73f53cc57ab6cf0d22eb27504e27070 AS node
FROM node AS cli
RUN npm install --prefix /opt/cli --no-audit --no-fund --ignore-scripts @openai/codex@0.177.0 && \
    /opt/cli/node_modules/.bin/codex --version | grep -Fx 'codex-cli 0.177.0'

FROM ubuntu:24.04@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09 AS base
ARG UBUNTU_MIRROR
RUN if [ -n "$UBUNTU_MIRROR" ]; then sed -i "s|http://[^/]*/ubuntu|$UBUNTU_MIRROR/ubuntu|g" /etc/apt/sources.list.d/ubuntu.sources; fi
COPY --from=node /usr/local/ /usr/local/
ENV LANG=C.UTF-8 PATH=/opt/venv/bin:/opt/cli/node_modules/.bin:$PATH PLAYWRIGHT_BROWSERS_PATH=/opt/browsers
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt/lists,sharing=locked \
    rm -f /etc/apt/apt.conf.d/docker-clean && apt-get update && \
    DEBIAN_FRONTEND=noninteractive apt-get -y --no-install-recommends install \
    ca-certificates git ripgrep jq python3-venv python3-dev build-essential cmake \
    openjdk-21-jdk-headless maven libreoffice-writer libreoffice-calc libreoffice-impress \
    fonts-noto-cjk fonts-liberation fontconfig poppler-utils tesseract-ocr tesseract-ocr-chi-sim \
    imagemagick ffmpeg libnss3 libatk-bridge2.0-0t64 libxcomposite1 libxdamage1 libxrandr2 \
    libgbm1 libasound2t64 libxkbcommon0 libatspi2.0-0t64 libcups2t64 libxfixes3 && fc-cache -f

FROM base AS tools
COPY images/codex/requirements.txt /opt/requirements.txt
RUN --mount=type=cache,target=/root/.cache \
    python3 -m venv /opt/venv && pip install --only-binary=:all: --require-hashes -r /opt/requirements.txt && pip check && \
    playwright install chromium --only-shell

FROM tools AS workload
COPY --from=cli /opt/cli /opt/cli
ENV HOME=/home/ubuntu PIP_NO_INDEX=1 npm_config_offline=true
RUN mkdir -p /workspace/input /workspace/project /workspace/tmp /workspace/output && \
    chown ubuntu:ubuntu /workspace/project /workspace/tmp /workspace/output
USER ubuntu
WORKDIR /workspace/project
CMD ["sleep", "infinity"]

COPY manifests/toolchain.json manifests/ubuntu.lock toolchain/probe.py toolchain/office.py toolchain/remote.py /opt/toolchain/
FROM workload AS verified
RUN --network=none python -I /opt/toolchain/probe.py --record /tmp/inventory

FROM workload AS final
COPY --from=verified /tmp/inventory /opt/toolchain/inventory

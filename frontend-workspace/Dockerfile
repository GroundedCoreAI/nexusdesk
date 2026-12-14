ARG NODE_IMAGE=node:22-alpine
ARG NGINX_IMAGE=nginx:1.28-alpine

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

FROM ${NGINX_IMAGE} AS workspace-web
COPY --from=workspace-build /build/dist /usr/share/nginx/html
COPY frontend-workspace/nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 8080

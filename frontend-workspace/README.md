# NexusDesk Workspace

Workspace runs under `/workspace/` alongside the admin console at `/`. Both use `/api/` on the same origin in Docker deployments.

## Local development

Use Node.js 22 and start the API on `http://127.0.0.1:8000`. From the repository root:

```sh
cd frontend-workspace
npm ci
npm run dev
```

Open <http://127.0.0.1:5174/workspace/>. Port 5174 must be free. To change the development proxy for `/api/`, copy `.env.example` to `.env.development` and set `VITE_API_TARGET` to the API origin before starting Vite. Shell values take precedence. Keep the Vite base at `/workspace/`.

Run `npm run build` here to typecheck and build into `dist/`. For browser tests, run `npx playwright install chromium` followed by `npm test`. Playwright starts a separate server on port 15185.

## Shared files

The entry point is `src/main.tsx`. Features live under `src/features/` and reusable code under `src/shared/`. Keep the adjacent console checkout available for these inputs:

- `frontend/src/styles/typography-tokens.css`
- `frontend/public/images/nexusdesk-mark.png`
- `frontend/src/features/agents/employeeTeamTypes.ts`

When adding shared inputs, update the root Dockerfile's `workspace-build` stage, CI path filters and, where needed, the Vite file allowlist.

## Docker

Build from the repository root so Docker can read both frontend directories:

```sh
docker build --target workspace -t nexusdesk-workspace:local .
```

In production, `web` strips `/workspace/` before forwarding to `workspace:8080`. Access the app through `web` so asset URLs resolve correctly. Quickstart and the standalone Demo serve the same build from `/app/web/workspace` using their own nginx.

See the [deployment guide](../deploy/README.md) for image tags, TLS and verification.

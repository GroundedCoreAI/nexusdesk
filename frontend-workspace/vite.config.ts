import { fileURLToPath } from 'node:url';
import { defineConfig, loadEnv, searchForWorkspaceRoot } from 'vite';

export default defineConfig(({ mode }) => {
  const apiTarget = loadEnv(mode, '.', 'VITE_API_TARGET').VITE_API_TARGET || 'http://127.0.0.1:8000';
  return {
    base: '/workspace/',
    server: {
      proxy: {
        '/api': apiTarget,
      },
      fs: {
        allow: [
          searchForWorkspaceRoot(process.cwd()),
          fileURLToPath(new URL('../frontend/src/styles/typography-tokens.css', import.meta.url)),
          fileURLToPath(new URL('../frontend/public/images/nexusdesk-mark.png', import.meta.url)),
        ],
      },
    },
  };
});

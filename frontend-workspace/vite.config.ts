import { fileURLToPath } from 'node:url';
import { defineConfig, searchForWorkspaceRoot } from 'vite';

export default defineConfig({
  base: '/workspace/',
  server: {
    proxy: {
      '/api': process.env.VITE_API_TARGET || 'http://127.0.0.1:8000',
    },
    fs: {
      allow: [
        searchForWorkspaceRoot(process.cwd()),
        fileURLToPath(new URL('../frontend/src/styles/typography-tokens.css', import.meta.url)),
        fileURLToPath(new URL('../frontend/public/images/nexusdesk-mark.png', import.meta.url)),
      ],
    },
  },
});

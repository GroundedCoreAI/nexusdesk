import { fileURLToPath } from 'node:url';
import { defineConfig, searchForWorkspaceRoot } from 'vite';

export default defineConfig({
  base: '/workspace/',
  server: {
    fs: {
      allow: [
        searchForWorkspaceRoot(process.cwd()),
        fileURLToPath(new URL('../frontend/src/styles/typography-tokens.css', import.meta.url)),
        fileURLToPath(new URL('../frontend/public/images/nexusdesk-mark.png', import.meta.url)),
      ],
    },
  },
});

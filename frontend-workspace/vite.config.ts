import { readFileSync } from 'node:fs';
import type { Plugin } from 'vite';
import { fileURLToPath } from 'node:url';
import { defineConfig, loadEnv, searchForWorkspaceRoot } from 'vite';

// Tesseract loads language files by exact name. Keep both models on this origin.
function localLanguages(): Plugin {
  const assets = ['chi_sim','eng'].map(code => ({
    fileName: 'ocr/'+code+'.traineddata.gz',
    path: new URL('./node_modules/@tesseract.js-data/'+code+'/4.0.0_best_int/'+code+'.traineddata.gz',import.meta.url),
  }));
  return {
    name:'workspace-local-ocr',
    configureServer(server) {
      for (const asset of assets) {
        server.middlewares.use('/workspace/'+asset.fileName, (_req,res)=>{
          res.setHeader('Content-Type','application/octet-stream');
          res.end(readFileSync(asset.path));
        });
      }
    },
    generateBundle() {
      for (const asset of assets) {
        this.emitFile({type:'asset',fileName:asset.fileName,source:readFileSync(asset.path)});
      }
    },
  };
}

export default defineConfig(({ mode }) => {
  const apiTarget = loadEnv(mode, '.', 'VITE_API_TARGET').VITE_API_TARGET || 'http://127.0.0.1:8000';
  return {
    base: '/workspace/',
    plugins:[localLanguages()],
    server: {
      proxy: {
        '/api': apiTarget,
      },
      fs: {
        allow: [
          searchForWorkspaceRoot(process.cwd()),
          fileURLToPath(new URL('../frontend/src/shared/api/webSession.ts', import.meta.url)),
          fileURLToPath(new URL('../frontend/src/styles/typography-tokens.css', import.meta.url)),
          fileURLToPath(new URL('../frontend/public/images/nexusdesk-mark.png', import.meta.url)),
        ],
      },
    },
  };
});

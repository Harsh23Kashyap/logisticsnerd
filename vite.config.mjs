import { defineConfig, loadEnv } from 'vite';
import { resolve } from 'node:path';
import { createWorkspaceProxies } from './server/workspace-proxy.mjs';
import { localGuideMiddleware } from './server/local-guide.mjs';

export default defineConfig(({ mode }) => {
  const getEnv = () => ({ LOGISTICS_GUIDE_BUILTIN: 'true', ...loadEnv(mode, process.cwd(), '') });
  const configure = server => { server.middlewares.use(localGuideMiddleware(getEnv)); };
  return {
    appType: 'mpa',
    server: { proxy: createWorkspaceProxies(getEnv) },
    preview: { proxy: createWorkspaceProxies(getEnv) },
    plugins: [{ name: 'local-guide', configureServer: configure, configurePreviewServer: configure }],
    build: { rollupOptions: { input: Object.fromEntries(
      ['index', 'business', 'purchasing', 'shipments'].map(page => [page, resolve(import.meta.dirname, page + '.html')])
    ) } },
  };
});

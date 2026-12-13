import path from 'node:path';
import { createProductionServer } from './production-gateway.mjs';
import { hostingSettings } from './hosting-auth.mjs';
const settings = hostingSettings(process.env), root = process.env.APP_ROOT || process.cwd();
const {server} = createProductionServer({env: process.env, staticDir: path.join(root, 'dist'),
  apiTarget: 'http://127.0.0.1:' + settings.apiPort,
  clientScript: path.join(root, 'server', 'hosting-client.js')});
server.listen(settings.port, '0.0.0.0', () => console.log('LogisticsNerd production gateway listening.'));
for (const signal of ['SIGTERM', 'SIGINT']) process.on(signal, () => {
  server.close(() => process.exit(0));
  server.closeIdleConnections();
  setTimeout(() => { server.closeAllConnections(); process.exit(0); }, 10000).unref();
});

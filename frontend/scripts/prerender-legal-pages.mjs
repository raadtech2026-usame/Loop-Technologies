import { mkdir, readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import React from 'react';
import { renderToString } from 'react-dom/server';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { StaticRouter } from 'react-router-dom/server.js';
import { createServer } from 'vite';

const routes = ['/privacy-policy', '/terms', '/data-deletion', '/about', '/contact'];
globalThis.window = { MEDIRECALL_CONFIG: {} };

const vite = await createServer({
  configFile: path.resolve('vite.config.ts'),
  server: { middlewareMode: true },
  appType: 'custom',
  logLevel: 'error',
});

try {
  const [{ App }, { AuthProvider }, { legalPageMetadata }] = await Promise.all([
    vite.ssrLoadModule('/src/app/App.tsx'),
    vite.ssrLoadModule('/src/app/AuthContext.tsx'),
    vite.ssrLoadModule('/src/pages/public/legalPageMetadata.ts'),
  ]);
  const template = await readFile(path.resolve('dist/index.html'), 'utf8');

  for (const route of routes) {
    const queryClient = new QueryClient();
    const markup = renderToString(
      React.createElement(
        QueryClientProvider,
        { client: queryClient },
        React.createElement(
          StaticRouter,
          { location: route },
          React.createElement(AuthProvider, null, React.createElement(App)),
        ),
      ),
    );
    const meta = legalPageMetadata[route];
    const page = template
      .replace('<html lang="en">', '<html lang="en" data-prerendered-legal="true">')
      .replace(/<title>[^<]*<\/title>/, `<title>${meta.title}</title>`)
      .replace(/<meta name="description" content="[^"]*"\s*\/>/, `<meta name="description" content="${meta.description}" />`)
      .replace(/<link rel="canonical" href="[^"]*"\s*\/>/, `<link rel="canonical" href="https://loop.raadsystems.tech${route}" />`)
      .replace('<div id="root"></div>', `<div id="root">${markup}</div>`);
    const output = path.resolve('dist', `${route.slice(1)}.html`);
    await mkdir(path.dirname(output), { recursive: true });
    await writeFile(output, page, 'utf8');
    queryClient.clear();
  }
} finally {
  await vite.close();
}

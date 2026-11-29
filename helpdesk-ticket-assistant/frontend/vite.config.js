import { defineConfig } from 'vite';

export default defineConfig({
  base: '/ui/',
  esbuild: { jsx: 'automatic' },
  server: {
    proxy: {
      '/auth': 'http://127.0.0.1:8000',
      '/tickets': 'http://127.0.0.1:8000',
      '/health': 'http://127.0.0.1:8000',
    },
  },
});

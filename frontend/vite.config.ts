import { resolve } from 'node:path';

import tailwindcss from '@tailwindcss/vite';
import { defineConfig } from 'vite';

const root = import.meta.dirname;

export default defineConfig({
  root,
  publicDir: resolve(root, 'public'),
  plugins: [tailwindcss()],
  resolve: {
    alias: {
      '@': resolve(root, 'src'),
    },
  },
  build: {
    target: 'es2022',
    outDir: resolve(root, '../custom_components/xlab_family_locator/frontend'),
    emptyOutDir: true,
    sourcemap: false,
    cssCodeSplit: false,
    assetsInlineLimit: 0,
    lib: {
      entry: resolve(root, 'src/panel.ts'),
      formats: ['es'],
      fileName: () => 'xlab-family-locator-panel.js',
    },
    rollupOptions: {
      output: {
        entryFileNames: 'xlab-family-locator-panel.js',
        chunkFileNames: 'assets/[name]-[hash].js',
        assetFileNames: 'assets/[name]-[hash][extname]',
      },
    },
  },
  worker: {
    format: 'es',
  },
});

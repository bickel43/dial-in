import { defineConfig } from 'vite';
import { svelte } from '@sveltejs/vite-plugin-svelte';

// Builds into app/web, which the Python server serves. Nothing here is needed at runtime.
export default defineConfig({
  plugins: [svelte()],
  base: './',
  build: { outDir: '../app/web', emptyOutDir: true, assetsDir: 'assets', chunkSizeWarningLimit: 2000 },
});

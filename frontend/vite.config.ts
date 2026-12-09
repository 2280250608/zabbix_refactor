import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  base: './',
  plugins: [react()],
  server: {
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8765',
        changeOrigin: true,
      },
    },
  },
  experimental: {
    renderBuiltUrl(filename) {
      return `zabbix.php?action=fleet.asset&file=${filename}`;
    },
  },
  build: {
    outDir: '../deployment/zabbix_modules/fleet_dashboard/dist',
    emptyOutDir: true,
    manifest: true,
    assetsDir: 'assets',
  },
});

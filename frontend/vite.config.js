import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

const backend = process.env.VITE_BACKEND_URL || 'http://localhost:8000';

export default defineConfig({
  plugins: [react()],
  // Relative asset URLs let the same bundle be served from "/" by nginx and
  // from "/console/" by Django without a rebuild.
  base: './',
  server: {
    port: 3000,
    proxy: { '/api': backend },
  },
});

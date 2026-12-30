import { fileURLToPath, URL } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import tailwindcss from '@tailwindcss/vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [vue(), tailwindcss()],
  resolve: {
    alias: {
      // Alias `@` → src (dipakai components.json, router, dan impor internal).
      '@': fileURLToPath(new URL('./src', import.meta.url)),
    },
  },
})

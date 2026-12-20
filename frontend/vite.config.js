import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Django serves the built files from /static/.
export default defineConfig(({ command }) => ({
  base: command === 'build' ? '/static/' : '/',
  plugins: [react()],
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
}))

import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

const rootDir = decodeURIComponent(new URL('.', import.meta.url).pathname)
  .replace(/^\/([A-Za-z]:)/, '$1')
  .replace(/\/$/, '')

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, rootDir, '')
  const runtimeEnv = (globalThis as unknown as { process?: { env?: Record<string, string> } }).process?.env ?? {}
  const apiTarget = runtimeEnv.VITE_API_TARGET || env.VITE_API_TARGET || 'http://localhost:8010'

  return {
    root: rootDir,
    plugins: [react()],
    build: {
      rollupOptions: {
        input: {
          index: `${rootDir}/index.html`,
        },
      },
    },
    server: {
      port: 5173,
      proxy: {
        '/api': apiTarget,
        '/health': apiTarget,
      },
    },
  }
})

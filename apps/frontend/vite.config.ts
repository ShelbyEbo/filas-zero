import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv } from 'vite'

// O frontend fala sempre com /api. Em desenvolvimento o Vite reencaminha para a FastAPI
// (HTTP e WebSocket). No Docker, API_URL aponta para o serviço da API.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const proxy = {
    '/api': {
      target: env.API_URL || 'http://localhost:8000',
      changeOrigin: true,
      ws: true,
      rewrite: (caminho: string) => caminho.replace(/^\/api/, ''),
    },
  }

  return {
    devtools: {
      // Remove this `apply` property to enable devtools for build as well
      apply: 'serve',
    },
    plugins: [react(), tailwindcss()],
    server: { host: true, proxy },
    preview: { host: true, proxy },
  }
})

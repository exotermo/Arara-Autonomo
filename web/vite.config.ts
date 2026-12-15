import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

// O token da API fica só no servidor de desenvolvimento (proxy); nunca vai para o navegador.
// Lê ARARA_API_TOKEN e ARARA_API_URL do ambiente ou do .env da raiz do repositório.
export default defineConfig(({ mode }) => {
  const env = { ...loadEnv(mode, '..', 'ARARA_'), ...process.env }
  const alvo = env.ARARA_API_URL || 'http://127.0.0.1:8085'
  const token = env.ARARA_API_TOKEN || ''
  return {
    plugins: [react()],
    server: {
      host: '127.0.0.1',
      port: 5173,
      proxy: {
        '/api': {
          target: alvo,
          changeOrigin: true,
          configure: (proxy) => {
            proxy.on('proxyReq', (req) => {
              if (token) req.setHeader('Authorization', `Bearer ${token}`)
            })
          },
        },
      },
    },
    test: { environment: 'node' },
  }
})

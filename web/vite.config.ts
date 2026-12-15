import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

// O painel autentica por sessão (cookie HttpOnly do login com 2FA). O proxy só repassa a chamada e o cookie:
// nenhum token de API passa por aqui nem chega ao navegador. ARARA_API_URL vem do ambiente ou do .env da raiz.
export default defineConfig(({ mode }) => {
  const env = { ...loadEnv(mode, '..', 'ARARA_'), ...process.env }
  const alvo = env.ARARA_API_URL || 'http://127.0.0.1:8085'
  return {
    plugins: [react()],
    build: { sourcemap: false, minify: true },
    server: {
      host: '127.0.0.1',
      port: 5173,
      proxy: { '/api': { target: alvo, changeOrigin: true } },
    },
    test: { environment: 'node' },
  }
})

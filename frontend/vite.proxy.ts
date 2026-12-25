import type { ProxyOptions } from 'vite'

/** Endereço do backend em desenvolvimento quando VITE_API_TARGET não está definida. */
export const DEFAULT_API_TARGET = 'http://localhost:8000'

/**
 * Proxy do servidor de desenvolvimento: o navegador chama /api na mesma origem,
 * o que dispensa CORS e mantém o cookie de refresh (SameSite=Strict) funcionando.
 * O alvo vem só do ambiente do desenvolvedor e nunca entra no bundle.
 */
export function createApiProxy(env: Record<string, string | undefined>): Record<string, ProxyOptions> {
  return {
    '/api': { target: env.VITE_API_TARGET || DEFAULT_API_TARGET, changeOrigin: false },
  }
}

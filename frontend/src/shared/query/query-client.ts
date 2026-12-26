import { QueryClient } from '@tanstack/react-query'

import { ApiError } from '../api/api-error'
import { getAccessToken, subscribe } from '../session/session-store'

const STALE_TIME_MS = 30_000

/** Erros 4xx são respostas de negócio: repeti-los não muda o resultado. Falhas de rede/5xx tentam uma vez mais. */
function shouldRetry(failureCount: number, error: unknown): boolean {
  if (error instanceof ApiError && error.status >= 400 && error.status < 500) return false
  return failureCount < 1
}

/** Cria o cliente de cache de dados do servidor (só em memória, sem persistência). */
export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: { queries: { retry: shouldRetry, staleTime: STALE_TIME_MS } },
  })
}

/**
 * Esvazia o cache quando a sessão termina (token presente → ausente), por logout ou renovação recusada.
 * Renovar o token não esvazia. Devolve a função que desfaz a ligação.
 */
export function bindCacheToSession(client: QueryClient): () => void {
  let hadSession = getAccessToken() !== null
  return subscribe(() => {
    const hasSession = getAccessToken() !== null
    if (hadSession && !hasSession) client.clear()
    hadSession = hasSession
  })
}

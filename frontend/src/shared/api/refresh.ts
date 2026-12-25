import { clearSession, getSessionGeneration, setAccessToken } from '../session/session-store'

export const API_BASE = '/api/v1'

/** renewed: sessão renovada; expired: o backend recusou (sessão encerrada); unavailable: rede ou 5xx (sessão mantida). */
export type RefreshResult = 'expired' | 'renewed' | 'unavailable'

interface RefreshResponse {
  access_token?: unknown
}

let pending: Promise<RefreshResult> | null = null

async function callRefresh(): Promise<RefreshResult> {
  const generation = getSessionGeneration()
  try {
    const response = await fetch(`${API_BASE}/auth/refresh`, { method: 'POST', credentials: 'same-origin' })
    if (response.status === 401 || response.status === 403) return 'expired'
    if (!response.ok) return 'unavailable'
    const body = (await response.json()) as RefreshResponse
    if (typeof body.access_token !== 'string') return 'unavailable'
    // Logout durante a requisição: a resposta não pode reabrir a sessão.
    if (generation !== getSessionGeneration()) return 'expired'
    setAccessToken(body.access_token)
    return 'renewed'
  } catch {
    return 'unavailable'
  }
}

/**
 * Renova a sessão pelo cookie de refresh. Chamadas simultâneas compartilham uma única requisição (single-flight).
 * Só o "não" do backend encerra a sessão em memória; falha de rede ou 5xx mantém a sessão para tentar de novo.
 */
export function refreshSession(): Promise<RefreshResult> {
  pending ??= callRefresh()
    .then((result) => {
      if (result === 'expired') clearSession()
      return result
    })
    .finally(() => {
      pending = null
    })
  return pending
}

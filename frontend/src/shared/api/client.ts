import { getAccessToken } from '../session/session-store'
import { ApiError } from './api-error'
import { API_BASE, refreshSession } from './refresh'

type Method = 'DELETE' | 'GET' | 'PATCH' | 'POST' | 'PUT'

interface RequestOptions {
  body?: unknown
}

async function send(method: Method, path: string, options: RequestOptions): Promise<Response> {
  const headers = new Headers()
  const token = getAccessToken()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (options.body !== undefined) headers.set('Content-Type', 'application/json')

  return fetch(`${API_BASE}${path}`, {
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
    credentials: 'same-origin',
    headers,
    method,
  })
}

async function readDetail(response: Response): Promise<unknown> {
  try {
    return ((await response.json()) as { detail?: unknown }).detail
  } catch {
    return undefined
  }
}

/** Renovação só vale para chamadas autenticadas fora de /auth (login e afins devolvem 401 por outros motivos). */
function canRenew(path: string, hadSession: boolean): boolean {
  return hadSession && !path.startsWith('/auth/')
}

/**
 * Chama a API (JSON, mesma origem). Em 401 de chamada autenticada renova a sessão e repete a requisição uma vez.
 * Devolve o corpo JSON, ou undefined quando não há corpo. Lança ApiError em resposta de erro.
 */
export async function request<T = unknown>(method: Method, path: string, options: RequestOptions = {}): Promise<T> {
  const hadSession = getAccessToken() !== null
  let response = await send(method, path, options)

  if (response.status === 401 && canRenew(path, hadSession) && (await refreshSession()) === 'renewed') {
    response = await send(method, path, options)
  }

  if (!response.ok) throw new ApiError(response.status, await readDetail(response))
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

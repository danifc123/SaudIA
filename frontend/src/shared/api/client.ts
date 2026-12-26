import { getAccessToken } from '../session/session-store'
import { ApiError } from './api-error'
import { API_BASE, refreshSession } from './refresh'

type Method = 'DELETE' | 'GET' | 'PATCH' | 'POST' | 'PUT'

interface RequestOptions {
  /** Objeto (enviado como JSON) ou `FormData` (multipart, enviado como está). */
  body?: unknown
}

async function send(method: Method, path: string, options: RequestOptions): Promise<Response> {
  const headers = new Headers()
  const token = getAccessToken()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  const { body } = options
  const isForm = body instanceof FormData
  if (body !== undefined && !isForm) headers.set('Content-Type', 'application/json')

  return fetch(`${API_BASE}${path}`, {
    body: isForm || body === undefined ? body : JSON.stringify(body),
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

/** Envia a requisição; em 401 de chamada autenticada renova a sessão e repete uma vez. Lança ApiError se não for 2xx. */
async function execute(method: Method, path: string, options: RequestOptions): Promise<Response> {
  const hadSession = getAccessToken() !== null
  let response = await send(method, path, options)

  if (response.status === 401 && canRenew(path, hadSession) && (await refreshSession()) === 'renewed') {
    response = await send(method, path, options)
  }

  if (!response.ok) throw new ApiError(response.status, await readDetail(response))
  return response
}

/**
 * Chama a API (JSON ou multipart, mesma origem) com renovação única do token.
 * Devolve o corpo JSON, ou undefined quando não há corpo. Lança ApiError em resposta de erro.
 */
export async function request<T = unknown>(method: Method, path: string, options: RequestOptions = {}): Promise<T> {
  const response = await execute(method, path, options)
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

/** Baixa um arquivo (GET) e o devolve em memória. Lança ApiError em resposta de erro. */
export async function requestFile(path: string): Promise<Blob> {
  const response = await execute('GET', path, {})
  return response.blob()
}

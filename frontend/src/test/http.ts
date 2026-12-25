import { vi } from 'vitest'

/** Resposta JSON fictícia para os testes do cliente HTTP. */
export function jsonResponse(status: number, body?: unknown): Response {
  return new Response(body === undefined ? null : JSON.stringify(body), {
    status,
    headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
  })
}

/** Troca o fetch global por um mock com as respostas dadas, em ordem. */
export function mockFetch(...responses: Array<Response | (() => Promise<Response>)>) {
  const fila = [...responses]
  const mock = vi.fn(async () => {
    const proxima = fila.shift()
    if (!proxima) throw new Error('Resposta não configurada no mock')
    return typeof proxima === 'function' ? proxima() : proxima
  })
  vi.stubGlobal('fetch', mock)
  return mock
}

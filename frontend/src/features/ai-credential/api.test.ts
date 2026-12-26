import { afterEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '../../shared/api/api-error'
import { clearSession } from '../../shared/session/session-store'
import { jsonResponse, mockFetch } from '../../test/http'
import { deleteAiCredential, getAiCredential, saveAiCredential, testAiCredential } from './api'

afterEach(() => {
  clearSession()
  vi.unstubAllGlobals()
})

const credencial = {
  provider: 'openai_compatible',
  model: 'modelo-ficticio',
  base_url: null,
  masked_key: '****1234',
  updated_at: '2026-01-01T00:00:00Z',
}

function lastCall(fetchMock: ReturnType<typeof mockFetch>) {
  const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit]
  return { url, init }
}

describe('API da credencial de IA', () => {
  it('deveria_devolver_a_credencial_quando_ela_existe', async () => {
    // Arrange
    const fetchMock = mockFetch(jsonResponse(200, credencial))

    // Act
    const resultado = await getAiCredential()

    // Assert
    const { url, init } = lastCall(fetchMock)
    expect(url).toBe('/api/v1/ai-credential')
    expect(init.method).toBe('GET')
    expect(resultado).toEqual(credencial)
  })

  it('deveria_devolver_null_quando_a_api_responde_404_sem_credencial', async () => {
    // Arrange
    mockFetch(jsonResponse(404, { detail: 'Credencial não encontrada' }))

    // Act
    const resultado = await getAiCredential()

    // Assert
    expect(resultado).toBeNull()
  })

  it('deveria_propagar_o_erro_quando_a_consulta_falha_por_outro_motivo', async () => {
    // Arrange
    mockFetch(jsonResponse(500, { detail: 'Erro' }))

    // Act
    const falha = getAiCredential()

    // Assert
    await expect(falha).rejects.toBeInstanceOf(ApiError)
  })

  it('deveria_enviar_a_credencial_por_put_com_a_chave_no_corpo', async () => {
    // Arrange
    const fetchMock = mockFetch(jsonResponse(200, credencial))
    const dados = { provider: 'openai_compatible', model: 'modelo-ficticio', api_key: 'chave-ficticia', base_url: null }

    // Act
    await saveAiCredential(dados)

    // Assert
    const { init } = lastCall(fetchMock)
    expect(init.method).toBe('PUT')
    expect(JSON.parse(init.body as string)).toEqual(dados)
  })

  it('deveria_testar_a_credencial_por_post_e_devolver_o_resultado', async () => {
    // Arrange
    const fetchMock = mockFetch(jsonResponse(200, { ok: false, error: 'ai_invalid_key' }))

    // Act
    const resultado = await testAiCredential()

    // Assert
    const { url, init } = lastCall(fetchMock)
    expect(url).toBe('/api/v1/ai-credential/test')
    expect(init.method).toBe('POST')
    expect(resultado).toEqual({ ok: false, error: 'ai_invalid_key' })
  })

  it('deveria_chamar_delete_quando_remover_a_credencial', async () => {
    // Arrange
    const fetchMock = mockFetch(new Response(null, { status: 204 }))

    // Act
    await deleteAiCredential()

    // Assert
    expect(lastCall(fetchMock).init.method).toBe('DELETE')
  })
})

import { afterEach, describe, expect, it, vi } from 'vitest'

import { jsonResponse, mockFetch } from '../../test/http'
import { makeJwt } from '../../test/jwt'
import { clearSession, getAccessToken, setAccessToken } from '../session/session-store'
import { refreshSession } from './refresh'

const TOKEN_A = makeJwt({ sub: 'usuario-ficticio', role: 'profissional', jti: 'a' })
const TOKEN_B = makeJwt({ sub: 'usuario-ficticio', role: 'profissional', jti: 'b' })

afterEach(() => {
  clearSession()
  vi.unstubAllGlobals()
})

describe('Renovação da sessão', () => {
  it('deveria_abrir_a_sessao_e_devolver_renewed_quando_o_refresh_funciona', async () => {
    // Arrange
    mockFetch(jsonResponse(200, { access_token: TOKEN_B, token_type: 'bearer', expires_in: 900 }))

    // Act
    const resultado = await refreshSession()

    // Assert
    expect(resultado).toBe('renewed')
    expect(getAccessToken()).toBe(TOKEN_B)
  })

  it.each([401, 403])('deveria_encerrar_a_sessao_e_devolver_expired_quando_o_refresh_responde_%i', async (status) => {
    // Arrange
    setAccessToken(TOKEN_A)
    mockFetch(jsonResponse(status, { detail: 'Sessão inválida' }))

    // Act
    const resultado = await refreshSession()

    // Assert
    expect(resultado).toBe('expired')
    expect(getAccessToken()).toBeNull()
  })

  it('deveria_manter_a_sessao_e_devolver_unavailable_quando_o_backend_responde_5xx', async () => {
    // Arrange
    setAccessToken(TOKEN_A)
    mockFetch(jsonResponse(503, { detail: 'Indisponível' }))

    // Act
    const resultado = await refreshSession()

    // Assert
    expect(resultado).toBe('unavailable')
    expect(getAccessToken()).toBe(TOKEN_A)
  })

  it('deveria_manter_a_sessao_e_devolver_unavailable_quando_a_rede_falha', async () => {
    // Arrange
    setAccessToken(TOKEN_A)
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('rede fora do ar')))

    // Act
    const resultado = await refreshSession()

    // Assert
    expect(resultado).toBe('unavailable')
    expect(getAccessToken()).toBe(TOKEN_A)
  })

  it('deveria_nao_reabrir_a_sessao_quando_o_logout_acontece_durante_a_renovacao', async () => {
    // Arrange
    setAccessToken(TOKEN_A)
    let liberar: (resposta: Response) => void = () => undefined
    mockFetch(() => new Promise<Response>((resolve) => (liberar = resolve)))
    const renovacao = refreshSession()

    // Act
    clearSession()
    liberar(jsonResponse(200, { access_token: TOKEN_B, token_type: 'bearer', expires_in: 900 }))
    const resultado = await renovacao

    // Assert
    expect(resultado).toBe('expired')
    expect(getAccessToken()).toBeNull()
  })
})

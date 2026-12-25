import { renderHook, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { jsonResponse, mockFetch } from '../../test/http'
import { makeJwt } from '../../test/jwt'
import { clearSession, getAccessToken, setAccessToken } from './session-store'
import { useSessionRecovery } from './use-session-recovery'

const TOKEN = makeJwt({ sub: 'usuario-ficticio', role: 'profissional' })

afterEach(() => {
  clearSession()
  vi.unstubAllGlobals()
})

describe('Recuperação da sessão ao carregar', () => {
  it('deveria_ficar_carregando_e_abrir_a_sessao_quando_o_refresh_funciona', async () => {
    // Arrange
    const fetchMock = mockFetch(jsonResponse(200, { access_token: TOKEN, token_type: 'bearer', expires_in: 900 }))

    // Act
    const { result } = renderHook(() => useSessionRecovery())
    const inicial = result.current

    // Assert
    expect(inicial).toBe('loading')
    await waitFor(() => expect(result.current).toBe('ready'))
    expect(getAccessToken()).toBe(TOKEN)
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it('deveria_ficar_pronto_sem_sessao_quando_nao_ha_cookie_de_refresh', async () => {
    // Arrange
    mockFetch(jsonResponse(401, { detail: 'Sessão inválida' }))

    // Act
    const { result } = renderHook(() => useSessionRecovery())

    // Assert
    await waitFor(() => expect(result.current).toBe('ready'))
    expect(getAccessToken()).toBeNull()
  })

  it('deveria_ficar_pronto_sem_chamar_a_rede_quando_ja_ha_sessao_em_memoria', () => {
    // Arrange
    setAccessToken(TOKEN)
    const fetchMock = mockFetch()

    // Act
    const { result } = renderHook(() => useSessionRecovery())

    // Assert
    expect(result.current).toBe('ready')
    expect(fetchMock).not.toHaveBeenCalled()
  })
})

import { afterEach, describe, expect, it, vi } from 'vitest'

import { clearSession, getAccessToken, setAccessToken } from '../../shared/session/session-store'
import { jsonResponse, mockFetch } from '../../test/http'
import { makeJwt } from '../../test/jwt'
import { changeRequiredPassword, confirmEnrollment, login, logout, startEnrollment, verifyLogin } from './api'

afterEach(() => {
  clearSession()
  vi.unstubAllGlobals()
})

function corpoEnviado(fetchMock: ReturnType<typeof mockFetch>, indice = 0) {
  const chamada = fetchMock.mock.calls[indice] as unknown as [string, RequestInit]
  return { url: chamada[0], method: chamada[1].method, body: JSON.parse(String(chamada[1].body)) as unknown }
}

describe('Chamadas de autenticação', () => {
  it('deveria_enviar_credenciais_e_devolver_a_proxima_etapa_quando_faz_login', async () => {
    // Arrange
    const fetchMock = mockFetch(jsonResponse(200, { status: 'mfa_required', challenge_token: 'token-temporario-ficticio' }))

    // Act
    const resposta = await login('pessoa@example.com', 'SenhaFicticia123')

    // Assert
    expect(resposta).toEqual({ status: 'mfa_required', challengeToken: 'token-temporario-ficticio' })
    expect(corpoEnviado(fetchMock)).toEqual({
      url: '/api/v1/auth/login',
      method: 'POST',
      body: { email: 'pessoa@example.com', password: 'SenhaFicticia123' },
    })
  })

  it('deveria_enviar_a_nova_senha_com_o_token_temporario_quando_troca_a_senha_obrigatoria', async () => {
    // Arrange
    const fetchMock = mockFetch(
      jsonResponse(200, { status: 'mfa_enrollment_required', challenge_token: 'segundo-token-ficticio' }),
    )

    // Act
    const resposta = await changeRequiredPassword('token-temporario-ficticio', 'NovaSenhaFicticia456')

    // Assert
    expect(resposta).toEqual({ status: 'mfa_enrollment_required', challengeToken: 'segundo-token-ficticio' })
    expect(corpoEnviado(fetchMock)).toEqual({
      url: '/api/v1/auth/password/change-required',
      method: 'POST',
      body: { challenge_token: 'token-temporario-ficticio', new_password: 'NovaSenhaFicticia456' },
    })
  })

  it('deveria_devolver_segredo_e_uri_quando_inicia_o_cadastro_do_2fa', async () => {
    // Arrange
    const fetchMock = mockFetch(jsonResponse(200, { secret: 'SEGREDOFICTICIO', otpauth_uri: 'otpauth://totp/Exemplo' }))

    // Act
    const resposta = await startEnrollment('token-temporario-ficticio')

    // Assert
    expect(resposta).toEqual({ secret: 'SEGREDOFICTICIO', otpauthUri: 'otpauth://totp/Exemplo' })
    expect(corpoEnviado(fetchMock).url).toBe('/api/v1/auth/2fa/enroll')
  })

  it('deveria_devolver_o_token_e_os_codigos_sem_abrir_a_sessao_quando_confirma_o_cadastro_do_2fa', async () => {
    // Arrange
    const token = makeJwt({ sub: 'usuario-ficticio', role: 'profissional' })
    const fetchMock = mockFetch(
      jsonResponse(200, { access_token: token, token_type: 'bearer', expires_in: 900, recovery_codes: ['AAAA-1111'] }),
    )

    // Act
    const resposta = await confirmEnrollment('token-temporario-ficticio', '123456')

    // Assert
    expect(resposta).toEqual({ accessToken: token, recoveryCodes: ['AAAA-1111'] })
    expect(getAccessToken()).toBeNull()
    expect(corpoEnviado(fetchMock)).toEqual({
      url: '/api/v1/auth/2fa/confirm',
      method: 'POST',
      body: { challenge_token: 'token-temporario-ficticio', code: '123456' },
    })
  })

  it('deveria_devolver_o_token_sem_abrir_a_sessao_quando_o_codigo_do_login_e_aceito', async () => {
    // Arrange
    const token = makeJwt({ sub: 'usuario-ficticio', role: 'admin' })
    const fetchMock = mockFetch(jsonResponse(200, { access_token: token, token_type: 'bearer', expires_in: 900 }))

    // Act
    const resposta = await verifyLogin('token-temporario-ficticio', '654321')

    // Assert
    expect(resposta).toBe(token)
    expect(getAccessToken()).toBeNull()
    expect(corpoEnviado(fetchMock).url).toBe('/api/v1/auth/login/2fa')
  })

  it('deveria_chamar_o_logout_e_descartar_a_sessao_quando_sai', async () => {
    // Arrange
    setAccessToken(makeJwt({ sub: 'usuario-ficticio', role: 'admin' }))
    const fetchMock = mockFetch(new Response(null, { status: 204 }))

    // Act
    await logout()

    // Assert
    expect((fetchMock.mock.calls[0] as unknown as [string])[0]).toBe('/api/v1/auth/logout')
    expect(getAccessToken()).toBeNull()
  })

  it('deveria_descartar_a_sessao_mesmo_quando_a_chamada_de_logout_falha', async () => {
    // Arrange
    setAccessToken(makeJwt({ sub: 'usuario-ficticio', role: 'admin' }))
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('rede fora do ar')))

    // Act
    await logout()

    // Assert
    expect(getAccessToken()).toBeNull()
  })
})

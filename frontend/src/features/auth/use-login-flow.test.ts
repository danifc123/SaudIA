import { act, renderHook } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { clearSession, getAccessToken } from '../../shared/session/session-store'
import { jsonResponse, mockFetch } from '../../test/http'
import { makeJwt } from '../../test/jwt'
import { RESTART_MESSAGE, useLoginFlow } from './use-login-flow'

const TOKEN_SESSAO = makeJwt({ sub: 'usuario-ficticio', role: 'profissional' })
const desafio = (status: string, token = 'token-temporario-ficticio') =>
  jsonResponse(200, { status, challenge_token: token })

afterEach(() => {
  clearSession()
  vi.unstubAllGlobals()
})

async function entrar(result: { current: ReturnType<typeof useLoginFlow> }) {
  await act(() => result.current.submitCredentials('pessoa@example.com', 'SenhaFicticia123'))
}

describe('Fluxo de login', () => {
  it('deveria_levar_a_verificacao_quando_o_login_pede_mfa_required', async () => {
    // Arrange
    mockFetch(desafio('mfa_required'))
    const { result } = renderHook(() => useLoginFlow())

    // Act
    await entrar(result)

    // Assert
    expect(result.current.state).toEqual({ step: 'verify', challengeToken: 'token-temporario-ficticio' })
  })

  it('deveria_levar_a_troca_de_senha_quando_o_login_pede_password_change_required', async () => {
    // Arrange
    mockFetch(desafio('password_change_required'))
    const { result } = renderHook(() => useLoginFlow())

    // Act
    await entrar(result)

    // Assert
    expect(result.current.state).toEqual({ step: 'password', challengeToken: 'token-temporario-ficticio' })
  })

  it('deveria_iniciar_o_cadastro_do_2fa_e_mostrar_o_segredo_quando_o_login_pede_mfa_enrollment_required', async () => {
    // Arrange
    mockFetch(
      desafio('mfa_enrollment_required'),
      jsonResponse(200, { secret: 'SEGREDOFICTICIO', otpauth_uri: 'otpauth://totp/Exemplo' }),
    )
    const { result } = renderHook(() => useLoginFlow())

    // Act
    await entrar(result)

    // Assert
    expect(result.current.state).toEqual({
      step: 'enroll',
      challengeToken: 'token-temporario-ficticio',
      enrollment: { secret: 'SEGREDOFICTICIO', otpauthUri: 'otpauth://totp/Exemplo' },
    })
  })

  it('deveria_seguir_da_troca_de_senha_ao_cadastro_do_2fa_quando_a_senha_e_aceita', async () => {
    // Arrange
    mockFetch(
      desafio('password_change_required'),
      desafio('mfa_enrollment_required', 'segundo-token-ficticio'),
      jsonResponse(200, { secret: 'SEGREDOFICTICIO', otpauth_uri: 'otpauth://totp/Exemplo' }),
    )
    const { result } = renderHook(() => useLoginFlow())
    await entrar(result)

    // Act
    await act(() => result.current.submitPassword('NovaSenhaFicticia456'))

    // Assert
    expect(result.current.state.step).toBe('enroll')
  })

  it('deveria_mostrar_credenciais_invalidas_e_ficar_no_login_quando_o_backend_recusa_com_401', async () => {
    // Arrange
    mockFetch(jsonResponse(401, { detail: 'Credenciais inválidas' }))
    const { result } = renderHook(() => useLoginFlow())

    // Act
    await entrar(result)

    // Assert
    expect(result.current.state.step).toBe('credentials')
    expect(result.current.error).toBe('Credenciais inválidas')
  })

  it('deveria_mostrar_o_motivo_recebido_e_ficar_na_etapa_quando_a_senha_e_fraca', async () => {
    // Arrange
    mockFetch(desafio('password_change_required'), jsonResponse(422, { detail: 'A senha deve ter 12 caracteres' }))
    const { result } = renderHook(() => useLoginFlow())
    await entrar(result)

    // Act
    await act(() => result.current.submitPassword('curta'))

    // Assert
    expect(result.current.state.step).toBe('password')
    expect(result.current.error).toBe('A senha deve ter 12 caracteres')
  })

  it('deveria_voltar_ao_login_com_a_mensagem_de_reinicio_quando_o_token_temporario_expira_na_troca_de_senha', async () => {
    // Arrange
    mockFetch(desafio('password_change_required'), jsonResponse(401, { detail: 'Credenciais inválidas' }))
    const { result } = renderHook(() => useLoginFlow())
    await entrar(result)

    // Act
    await act(() => result.current.submitPassword('NovaSenhaFicticia456'))

    // Assert
    expect(result.current.state).toEqual({ step: 'credentials' })
    expect(result.current.error).toBe(RESTART_MESSAGE)
  })

  it('deveria_abrir_a_sessao_e_mostrar_os_codigos_de_recuperacao_quando_o_cadastro_e_confirmado', async () => {
    // Arrange
    mockFetch(
      desafio('mfa_enrollment_required'),
      jsonResponse(200, { secret: 'SEGREDOFICTICIO', otpauth_uri: 'otpauth://totp/Exemplo' }),
      jsonResponse(200, { access_token: TOKEN_SESSAO, token_type: 'bearer', expires_in: 900, recovery_codes: ['AAAA-1111'] }),
    )
    const { result } = renderHook(() => useLoginFlow())
    await entrar(result)

    // Act
    await act(() => result.current.submitEnrollmentCode('123456'))

    // Assert
    expect(getAccessToken()).toBe(TOKEN_SESSAO)
    expect(result.current.state).toEqual({ step: 'recovery', recoveryCodes: ['AAAA-1111'] })
  })

  it('deveria_descartar_os_codigos_e_concluir_quando_o_usuario_confirma_que_guardou', async () => {
    // Arrange
    mockFetch(
      desafio('mfa_enrollment_required'),
      jsonResponse(200, { secret: 'SEGREDOFICTICIO', otpauth_uri: 'otpauth://totp/Exemplo' }),
      jsonResponse(200, { access_token: TOKEN_SESSAO, token_type: 'bearer', expires_in: 900, recovery_codes: ['AAAA-1111'] }),
    )
    const { result } = renderHook(() => useLoginFlow())
    await entrar(result)
    await act(() => result.current.submitEnrollmentCode('123456'))

    // Act
    act(() => result.current.finishRecovery())

    // Assert
    expect(result.current.state).toEqual({ step: 'done' })
    expect(JSON.stringify(result.current.state)).not.toContain('AAAA-1111')
  })

  it('deveria_mostrar_codigo_invalido_e_manter_a_etapa_quando_o_codigo_do_cadastro_e_recusado', async () => {
    // Arrange
    mockFetch(
      desafio('mfa_enrollment_required'),
      jsonResponse(200, { secret: 'SEGREDOFICTICIO', otpauth_uri: 'otpauth://totp/Exemplo' }),
      jsonResponse(401, { detail: 'Credenciais inválidas' }),
    )
    const { result } = renderHook(() => useLoginFlow())
    await entrar(result)

    // Act
    await act(() => result.current.submitEnrollmentCode('000000'))

    // Assert
    expect(result.current.state.step).toBe('enroll')
    expect(result.current.error).toBe('Código inválido')
  })

  it('deveria_concluir_o_fluxo_e_abrir_a_sessao_quando_o_codigo_da_verificacao_e_aceito', async () => {
    // Arrange
    mockFetch(
      desafio('mfa_required'),
      jsonResponse(200, { access_token: TOKEN_SESSAO, token_type: 'bearer', expires_in: 900 }),
    )
    const { result } = renderHook(() => useLoginFlow())
    await entrar(result)

    // Act
    await act(() => result.current.submitVerification('123456'))

    // Assert
    expect(getAccessToken()).toBe(TOKEN_SESSAO)
    expect(result.current.state).toEqual({ step: 'done' })
  })

  it('deveria_mostrar_codigo_invalido_quando_o_codigo_da_verificacao_e_recusado', async () => {
    // Arrange
    mockFetch(desafio('mfa_required'), jsonResponse(401, { detail: 'Credenciais inválidas' }))
    const { result } = renderHook(() => useLoginFlow())
    await entrar(result)

    // Act
    await act(() => result.current.submitVerification('000000'))

    // Assert
    expect(result.current.state.step).toBe('verify')
    expect(result.current.error).toBe('Código inválido')
  })

  it('deveria_informar_o_bloqueio_e_nao_reenviar_quando_o_backend_responde_429', async () => {
    // Arrange
    const fetchMock = mockFetch(desafio('mfa_required'), jsonResponse(429, { detail: 'Muitas tentativas' }))
    const { result } = renderHook(() => useLoginFlow())
    await entrar(result)

    // Act
    await act(() => result.current.submitVerification('000000'))

    // Assert
    expect(result.current.error).toBe('Acesso bloqueado por um tempo após muitas tentativas. Tente novamente mais tarde.')
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })

  it('deveria_voltar_ao_login_descartando_o_token_temporario_quando_o_usuario_reinicia', async () => {
    // Arrange
    mockFetch(desafio('mfa_required'))
    const { result } = renderHook(() => useLoginFlow())
    await entrar(result)

    // Act
    act(() => result.current.restart())

    // Assert
    expect(result.current.state).toEqual({ step: 'credentials' })
    expect(JSON.stringify(result.current.state)).not.toContain('token-temporario-ficticio')
  })

  it('deveria_nao_abrir_a_sessao_nem_mudar_de_etapa_quando_a_resposta_chega_depois_de_voltar_ao_login', async () => {
    // Arrange
    let liberar: (resposta: Response) => void = () => undefined
    mockFetch(desafio('mfa_required'), () => new Promise<Response>((resolve) => (liberar = resolve)))
    const { result } = renderHook(() => useLoginFlow())
    await entrar(result)
    let envio: Promise<void> = Promise.resolve()
    act(() => {
      envio = result.current.submitVerification('123456')
    })

    // Act
    act(() => result.current.restart())
    await act(async () => {
      liberar(jsonResponse(200, { access_token: TOKEN_SESSAO, token_type: 'bearer', expires_in: 900 }))
      await envio
    })

    // Assert
    expect(getAccessToken()).toBeNull()
    expect(result.current.state).toEqual({ step: 'credentials' })
    expect(result.current.pending).toBe(false)
  })

  it('deveria_mostrar_mensagem_de_conexao_quando_a_rede_falha', async () => {
    // Arrange
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('rede fora do ar')))
    const { result } = renderHook(() => useLoginFlow())

    // Act
    await entrar(result)

    // Assert
    expect(result.current.error).toBe('Não foi possível conectar. Verifique sua conexão e tente de novo.')
    expect(result.current.pending).toBe(false)
  })
})

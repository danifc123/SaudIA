import { afterEach, describe, expect, it, vi } from 'vitest'

import { jsonResponse, mockFetch } from '../../test/http'
import { makeJwt } from '../../test/jwt'
import { clearSession, getAccessToken, setAccessToken } from '../session/session-store'
import { ApiError } from './api-error'
import { request, requestFile } from './client'

const TOKEN_A = makeJwt({ sub: 'usuario-ficticio', role: 'profissional', jti: 'a' })
const TOKEN_B = makeJwt({ sub: 'usuario-ficticio', role: 'profissional', jti: 'b' })

afterEach(() => {
  clearSession()
  vi.unstubAllGlobals()
})

function cabecalhosDaChamada(fetchMock: ReturnType<typeof mockFetch>, indice: number) {
  const chamada = fetchMock.mock.calls[indice] as unknown as [string, RequestInit]
  return { url: chamada[0], init: chamada[1], headers: new Headers(chamada[1].headers) }
}

describe('Cliente HTTP', () => {
  it('deveria_injetar_o_authorization_e_enviar_json_quando_ha_sessao', async () => {
    // Arrange
    setAccessToken(TOKEN_A)
    const fetchMock = mockFetch(jsonResponse(200, { ok: true }))

    // Act
    const resposta = await request<{ ok: boolean }>('POST', '/patients', { body: { nome: 'Paciente Ficticio' } })

    // Assert
    const { url, init, headers } = cabecalhosDaChamada(fetchMock, 0)
    expect(resposta).toEqual({ ok: true })
    expect(url).toBe('/api/v1/patients')
    expect(init.credentials).toBe('same-origin')
    expect(headers.get('Authorization')).toBe(`Bearer ${TOKEN_A}`)
    expect(headers.get('Content-Type')).toBe('application/json')
    expect(init.body).toBe(JSON.stringify({ nome: 'Paciente Ficticio' }))
  })

  it('deveria_devolver_undefined_quando_a_resposta_nao_tem_corpo', async () => {
    // Arrange
    mockFetch(new Response(null, { status: 204 }))

    // Act
    const resposta = await request('POST', '/auth/logout')

    // Assert
    expect(resposta).toBeUndefined()
  })

  it('deveria_converter_o_erro_em_api_error_com_o_detail_quando_o_backend_recusa', async () => {
    // Arrange
    mockFetch(jsonResponse(422, { detail: 'A senha é fraca' }))

    // Act
    const falha = await request('POST', '/auth/password/change-required', {
      body: { challenge_token: 'token-temporario-ficticio', new_password: 'SenhaFicticia' },
    }).catch((erro: unknown) => erro)

    // Assert
    expect(falha).toBeInstanceOf(ApiError)
    expect((falha as ApiError).status).toBe(422)
    expect((falha as ApiError).detail).toBe('A senha é fraca')
  })

  it('deveria_nao_ecoar_o_corpo_enviado_na_mensagem_do_erro', async () => {
    // Arrange
    mockFetch(jsonResponse(500, { detail: { entrada: 'SenhaFicticia123' } }))

    // Act
    const falha = (await request('POST', '/auth/login', {
      body: { email: 'pessoa@example.com', password: 'SenhaFicticia123' },
    }).catch((erro: unknown) => erro)) as ApiError

    // Assert
    expect(falha.detail).toBe('Não foi possível concluir a operação.')
    expect(falha.message).not.toContain('SenhaFicticia123')
    expect(falha.message).not.toContain('pessoa@example.com')
  })
})

describe('Renovação da sessão', () => {
  it('deveria_renovar_uma_vez_e_repetir_a_requisicao_quando_recebe_401', async () => {
    // Arrange
    setAccessToken(TOKEN_A)
    const fetchMock = mockFetch(
      jsonResponse(401, { detail: 'Token expirado' }),
      jsonResponse(200, { access_token: TOKEN_B, token_type: 'bearer', expires_in: 900 }),
      jsonResponse(200, { dados: 1 }),
    )

    // Act
    const resposta = await request<{ dados: number }>('GET', '/patients')

    // Assert
    expect(resposta).toEqual({ dados: 1 })
    expect(fetchMock).toHaveBeenCalledTimes(3)
    expect(cabecalhosDaChamada(fetchMock, 1).url).toBe('/api/v1/auth/refresh')
    expect(cabecalhosDaChamada(fetchMock, 2).headers.get('Authorization')).toBe(`Bearer ${TOKEN_B}`)
    expect(getAccessToken()).toBe(TOKEN_B)
  })

  it('deveria_fazer_uma_unica_chamada_de_refresh_quando_varias_requisicoes_recebem_401_juntas', async () => {
    // Arrange
    setAccessToken(TOKEN_A)
    let refreshes = 0
    const fetchMock = vi.fn(async (url: string, init: RequestInit) => {
      if (url === '/api/v1/auth/refresh') {
        refreshes += 1
        return jsonResponse(200, { access_token: TOKEN_B, token_type: 'bearer', expires_in: 900 })
      }
      const autorizado = new Headers(init.headers).get('Authorization') === `Bearer ${TOKEN_B}`
      return autorizado ? jsonResponse(200, { ok: true }) : jsonResponse(401, { detail: 'Token expirado' })
    })
    vi.stubGlobal('fetch', fetchMock)

    // Act
    const respostas = await Promise.all([request('GET', '/a'), request('GET', '/b'), request('GET', '/c')])

    // Assert
    expect(refreshes).toBe(1)
    expect(respostas).toEqual([{ ok: true }, { ok: true }, { ok: true }])
  })

  it('deveria_encerrar_a_sessao_e_falhar_com_401_quando_o_refresh_falha', async () => {
    // Arrange
    setAccessToken(TOKEN_A)
    mockFetch(jsonResponse(401, { detail: 'Token expirado' }), jsonResponse(401, { detail: 'Sessão inválida' }))

    // Act
    const falha = (await request('GET', '/patients').catch((erro: unknown) => erro)) as ApiError

    // Assert
    expect(falha).toBeInstanceOf(ApiError)
    expect(falha.status).toBe(401)
    expect(getAccessToken()).toBeNull()
  })

  it('deveria_manter_a_sessao_e_falhar_com_o_401_original_quando_o_refresh_esta_indisponivel', async () => {
    // Arrange
    setAccessToken(TOKEN_A)
    mockFetch(jsonResponse(401, { detail: 'Token expirado' }), jsonResponse(503, { detail: 'Indisponível' }))

    // Act
    const falha = (await request('GET', '/patients').catch((erro: unknown) => erro)) as ApiError

    // Assert
    expect(falha.status).toBe(401)
    expect(getAccessToken()).toBe(TOKEN_A)
  })

  it('deveria_nao_repetir_mais_de_uma_vez_quando_a_requisicao_continua_com_401_apos_renovar', async () => {
    // Arrange
    setAccessToken(TOKEN_A)
    const fetchMock = mockFetch(
      jsonResponse(401, { detail: 'x' }),
      jsonResponse(200, { access_token: TOKEN_B, token_type: 'bearer', expires_in: 900 }),
      jsonResponse(401, { detail: 'x' }),
    )

    // Act
    const falha = (await request('GET', '/patients').catch((erro: unknown) => erro)) as ApiError

    // Assert
    expect(falha.status).toBe(401)
    expect(fetchMock).toHaveBeenCalledTimes(3)
  })

  it('deveria_nao_renovar_quando_o_401_vem_de_uma_rota_de_auth', async () => {
    // Arrange
    setAccessToken(TOKEN_A)
    const fetchMock = mockFetch(jsonResponse(401, { detail: 'Credenciais inválidas' }))

    // Act
    const falha = (await request('POST', '/auth/login', {
      body: { email: 'pessoa@example.com', password: 'SenhaFicticia123' },
    }).catch((erro: unknown) => erro)) as ApiError

    // Assert
    expect(falha.status).toBe(401)
    expect(fetchMock).toHaveBeenCalledTimes(1)
    expect(getAccessToken()).toBe(TOKEN_A)
  })

  it('deveria_nao_tentar_renovar_quando_nao_havia_sessao', async () => {
    // Arrange
    const fetchMock = mockFetch(jsonResponse(401, { detail: 'Não autenticado' }))

    // Act
    const falha = (await request('GET', '/patients').catch((erro: unknown) => erro)) as ApiError

    // Assert
    expect(falha.status).toBe(401)
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })
})

describe('Envio de arquivo (multipart)', () => {
  it('deveria_enviar_o_formdata_sem_content_type_manual_e_sem_serializar_quando_o_corpo_e_formdata', async () => {
    // Arrange
    setAccessToken(TOKEN_A)
    const fetchMock = mockFetch(jsonResponse(202, { status: 'importing' }))
    const corpo = new FormData()
    corpo.append('name', 'Modelo Ficticio')

    // Act
    await request('POST', '/templates', { body: corpo })

    // Assert
    const { init, headers } = cabecalhosDaChamada(fetchMock, 0)
    expect(init.body).toBe(corpo)
    expect(headers.get('Content-Type')).toBeNull()
    expect(headers.get('Authorization')).toBe(`Bearer ${TOKEN_A}`)
  })

  it('deveria_reenviar_o_mesmo_formdata_quando_a_renovacao_do_token_repete_a_requisicao', async () => {
    // Arrange
    setAccessToken(TOKEN_A)
    const fetchMock = mockFetch(
      jsonResponse(401, { detail: 'Token expirado' }),
      jsonResponse(200, { access_token: TOKEN_B, token_type: 'bearer', expires_in: 900 }),
      jsonResponse(202, { status: 'importing' }),
    )
    const corpo = new FormData()
    corpo.append('name', 'Modelo Ficticio')

    // Act
    await request('POST', '/templates', { body: corpo })

    // Assert
    expect(cabecalhosDaChamada(fetchMock, 0).init.body).toBe(corpo)
    expect(cabecalhosDaChamada(fetchMock, 2).init.body).toBe(corpo)
  })
})

describe('Download de arquivo', () => {
  it('deveria_devolver_o_blob_com_o_token_quando_a_resposta_e_um_arquivo', async () => {
    // Arrange
    setAccessToken(TOKEN_A)
    const fetchMock = mockFetch(new Response('conteudo-ficticio', { status: 200 }))

    // Act
    const arquivo = await requestFile('/templates/id-1/original')

    // Assert
    expect(await arquivo.text()).toBe('conteudo-ficticio')
    expect(cabecalhosDaChamada(fetchMock, 0).headers.get('Authorization')).toBe(`Bearer ${TOKEN_A}`)
  })

  it('deveria_lancar_api_error_quando_o_download_falha', async () => {
    // Arrange
    mockFetch(jsonResponse(404, { detail: 'Modelo não encontrado' }))

    // Act
    const falha = requestFile('/templates/id-1/original')

    // Assert
    await expect(falha).rejects.toMatchObject({ status: 404 })
    await expect(falha).rejects.toBeInstanceOf(ApiError)
  })
})

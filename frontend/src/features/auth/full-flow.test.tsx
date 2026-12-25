import { fireEvent, render, screen } from '@testing-library/react'
import { RouterProvider, createMemoryRouter } from 'react-router'
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest'

import { appRoutes } from '../../app/routes'
import { clearSession } from '../../shared/session/session-store'
import { jsonResponse, mockFetch } from '../../test/http'
import { makeJwt } from '../../test/jwt'

const CODIGO_2FA = '482913'
const CODIGO_RECUPERACAO = 'ZZZZ-9999'
const SEGREDO = 'SEGREDOFICTICIOABC'
const SENHA_NOVA = 'NovaSenhaFicticia456'
const SENHA_TEMPORARIA = 'SenhaTemporariaFicticia1'
const TOKEN_SESSAO = makeJwt({ sub: 'usuario-ficticio', role: 'profissional' })
const TOKEN_TEMPORARIO = 'token-temporario-ficticio'
const URI = 'otpauth://totp/Exemplo?secret=SEGREDOFICTICIOABC'
const SEGREDOS = [SENHA_TEMPORARIA, SENHA_NOVA, CODIGO_2FA, SEGREDO, URI, CODIGO_RECUPERACAO, TOKEN_TEMPORARIO, TOKEN_SESSAO]

interface Observacoes {
  /** Tudo o que foi enviado ao console durante o fluxo. */
  console: string
  /** Texto da tela e endereço logo depois de o usuário confirmar que guardou os códigos. */
  depoisDeContinuar: { endereco: string; texto: string }
  /** Texto da tela, endereço e cookies legíveis ao final, já fora da sessão. */
  final: { cookies: string; endereco: string; texto: string }
  /** Texto da tela no momento em que os códigos de recuperação aparecem. */
  noPainelDeCodigos: string
}

/** Executa login com senha provisória, cadastro do 2FA, "Continuar" e logout, observando o que fica à vista. */
async function executarFluxoCompleto(): Promise<Observacoes> {
  const metodos = ['log', 'info', 'warn', 'error', 'debug'] as const
  const saidas = metodos.map((metodo) => vi.spyOn(console, metodo))
  mockFetch(
    jsonResponse(200, { status: 'password_change_required', challenge_token: TOKEN_TEMPORARIO }),
    jsonResponse(200, { status: 'mfa_enrollment_required', challenge_token: TOKEN_TEMPORARIO }),
    jsonResponse(200, { secret: SEGREDO, otpauth_uri: URI }),
    jsonResponse(200, {
      access_token: TOKEN_SESSAO,
      token_type: 'bearer',
      expires_in: 900,
      recovery_codes: [CODIGO_RECUPERACAO],
    }),
    new Response(null, { status: 204 }),
  )
  const router = createMemoryRouter(appRoutes, { initialEntries: ['/entrar'] })
  render(<RouterProvider router={router} />)
  const endereco = () => `${router.state.location.pathname}${router.state.location.search}${router.state.location.hash}`

  fireEvent.change(screen.getByLabelText(/^E-mail/), { target: { value: 'pessoa@example.com' } })
  fireEvent.change(screen.getByLabelText(/^Senha/), { target: { value: SENHA_TEMPORARIA } })
  fireEvent.click(screen.getByRole('button', { name: 'Entrar' }))
  fireEvent.change(await screen.findByLabelText(/^Nova senha/), { target: { value: SENHA_NOVA } })
  fireEvent.change(screen.getByLabelText(/^Confirmar nova senha/), { target: { value: SENHA_NOVA } })
  fireEvent.click(screen.getByRole('button', { name: 'Salvar nova senha' }))
  await screen.findByText(SEGREDO)
  fireEvent.change(screen.getByLabelText(/^Código do aplicativo/), { target: { value: CODIGO_2FA } })
  fireEvent.click(screen.getByRole('button', { name: 'Confirmar' }))
  await screen.findByText(CODIGO_RECUPERACAO)
  const noPainelDeCodigos = document.body.textContent ?? ''
  fireEvent.click(screen.getByLabelText('Guardei os códigos'))
  fireEvent.click(screen.getByRole('button', { name: 'Continuar' }))
  const botaoSair = await screen.findByRole('button', { name: 'Sair' })
  const depoisDeContinuar = { endereco: endereco(), texto: document.body.textContent ?? '' }
  fireEvent.click(botaoSair)
  await screen.findByRole('heading', { level: 1, name: 'Entrar' })

  return {
    console: JSON.stringify(saidas.flatMap((saida) => saida.mock.calls)),
    depoisDeContinuar,
    final: { cookies: document.cookie, endereco: endereco(), texto: document.body.textContent ?? '' },
    noPainelDeCodigos,
  }
}

afterEach(() => {
  clearSession()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
})

describe('Fluxo completo de acesso', () => {
  beforeAll(() => {
    localStorage.clear()
    sessionStorage.clear()
  })

  it('deveria_nao_gravar_em_local_storage_nem_session_storage_quando_faz_login_cadastra_o_2fa_e_sai', async () => {
    // Arrange
    const gravacoes = vi.spyOn(Storage.prototype, 'setItem')

    // Act
    await executarFluxoCompleto()

    // Assert
    expect(gravacoes).not.toHaveBeenCalled()
    expect(localStorage.length).toBe(0)
    expect(sessionStorage.length).toBe(0)
  })

  it('deveria_nao_mandar_senha_codigo_segredo_nem_token_ao_console_quando_faz_o_fluxo_completo', async () => {
    // Arrange / Act
    const { console: impresso } = await executarFluxoCompleto()

    // Assert
    SEGREDOS.forEach((segredo) => expect(impresso).not.toContain(segredo))
  })

  it('deveria_tirar_segredo_e_codigos_da_tela_quando_o_usuario_sai_da_etapa_em_que_eles_sao_usados', async () => {
    // Arrange / Act
    const { depoisDeContinuar, final, noPainelDeCodigos } = await executarFluxoCompleto()

    // Assert
    expect(noPainelDeCodigos).toContain(CODIGO_RECUPERACAO)
    expect(noPainelDeCodigos).not.toContain(SEGREDO)
    expect(depoisDeContinuar.texto).not.toContain(CODIGO_RECUPERACAO)
    expect(final.texto).not.toContain(CODIGO_RECUPERACAO)
  })

  it('deveria_nao_deixar_token_nem_codigo_em_endereco_nem_em_cookie_legivel_quando_faz_o_fluxo_completo', async () => {
    // Arrange / Act
    const { depoisDeContinuar, final } = await executarFluxoCompleto()

    // Assert
    SEGREDOS.forEach((segredo) => {
      expect(depoisDeContinuar.endereco).not.toContain(segredo)
      expect(final.endereco).not.toContain(segredo)
      expect(final.cookies).not.toContain(segredo)
    })
  })
})

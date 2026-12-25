import { fireEvent, render, screen } from '@testing-library/react'
import { RouterProvider, createMemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { clearSession } from '../../shared/session/session-store'
import { jsonResponse, mockFetch } from '../../test/http'
import { makeJwt } from '../../test/jwt'
import { LoginPage } from './login-page'

const TOKEN_SESSAO = makeJwt({ sub: 'usuario-ficticio', role: 'profissional' })
const desafio = (status: string) => jsonResponse(200, { status, challenge_token: 'token-temporario-ficticio' })
const cadastro = () => jsonResponse(200, { secret: 'SEGREDOFICTICIO', otpauth_uri: 'otpauth://totp/Exemplo' })
const sessao = (extra: object = {}) =>
  jsonResponse(200, { access_token: TOKEN_SESSAO, token_type: 'bearer', expires_in: 900, ...extra })

afterEach(() => {
  clearSession()
  vi.unstubAllGlobals()
})

function renderLogin(from?: string) {
  const router = createMemoryRouter(
    [
      { path: '/entrar', element: <LoginPage /> },
      { path: '/', element: <p>Início</p> },
      { path: '/area', element: <p>Área pedida</p> },
    ],
    { initialEntries: [{ pathname: '/entrar', state: from ? { from } : null }] },
  )
  return render(<RouterProvider router={router} />)
}

async function preencherCredenciais() {
  fireEvent.change(screen.getByLabelText(/^E-mail/), { target: { value: 'pessoa@example.com' } })
  fireEvent.change(screen.getByLabelText(/^Senha/), { target: { value: 'SenhaFicticia123' } })
  fireEvent.click(screen.getByRole('button', { name: 'Entrar' }))
}

describe('Página de login', () => {
  it('deveria_mostrar_credenciais_invalidas_e_permanecer_no_login_quando_o_backend_recusa', async () => {
    // Arrange
    mockFetch(jsonResponse(401, { detail: 'Credenciais inválidas' }))
    renderLogin()

    // Act
    await preencherCredenciais()

    // Assert
    expect(await screen.findByRole('alert')).toHaveTextContent('Credenciais inválidas')
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Entrar')
  })

  it('deveria_entrar_na_area_pedida_quando_o_usuario_com_2fa_informa_o_codigo', async () => {
    // Arrange
    mockFetch(desafio('mfa_required'), sessao())
    renderLogin('/area')
    await preencherCredenciais()

    // Act
    fireEvent.change(await screen.findByLabelText(/^Código do aplicativo/), { target: { value: '123456' } })
    fireEvent.click(screen.getByRole('button', { name: 'Verificar' }))

    // Assert
    expect(await screen.findByText('Área pedida')).toBeInTheDocument()
  })

  it.each(['//evil.example.com', '/\\evil.example.com', 'https://evil.example.com'])(
    'deveria_ignorar_a_rota_de_origem_e_ir_ao_inicio_quando_ela_e_externa_%s',
    async (origem) => {
      // Arrange
      mockFetch(desafio('mfa_required'), sessao())
      renderLogin(origem)
      await preencherCredenciais()

      // Act
      fireEvent.change(await screen.findByLabelText(/^Código do aplicativo/), { target: { value: '123456' } })
      fireEvent.click(screen.getByRole('button', { name: 'Verificar' }))

      // Assert
      expect(await screen.findByText('Início')).toBeInTheDocument()
    },
  )

  it('deveria_mover_o_foco_para_o_titulo_da_nova_etapa_quando_a_etapa_muda', async () => {
    // Arrange
    mockFetch(desafio('mfa_required'))
    renderLogin()

    // Act
    await preencherCredenciais()
    const titulo = await screen.findByRole('heading', { level: 1, name: 'Verificação em duas etapas' })

    // Assert
    expect(titulo).toHaveFocus()
  })

  it('deveria_conduzir_o_primeiro_acesso_da_senha_provisoria_ate_os_codigos_de_recuperacao', async () => {
    // Arrange
    mockFetch(
      desafio('password_change_required'),
      desafio('mfa_enrollment_required'),
      cadastro(),
      sessao({ recovery_codes: ['AAAA-1111', 'BBBB-2222'] }),
    )
    renderLogin()
    await preencherCredenciais()

    // Act
    fireEvent.change(await screen.findByLabelText(/^Nova senha/), { target: { value: 'NovaSenhaFicticia456' } })
    fireEvent.change(screen.getByLabelText(/^Confirmar nova senha/), { target: { value: 'NovaSenhaFicticia456' } })
    fireEvent.click(screen.getByRole('button', { name: 'Salvar nova senha' }))
    expect(await screen.findByText('SEGREDOFICTICIO')).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText(/^Código do aplicativo/), { target: { value: '123456' } })
    fireEvent.click(screen.getByRole('button', { name: 'Confirmar' }))

    // Assert
    expect(await screen.findByText('AAAA-1111')).toBeInTheDocument()
    expect(screen.queryByText('SEGREDOFICTICIO')).toBeNull()
    expect(screen.getByRole('button', { name: 'Continuar' })).toBeDisabled()
    expect(screen.queryByText('Início')).toBeNull()
  })

  it('deveria_ir_ao_inicio_e_sumir_com_os_codigos_quando_o_usuario_confirma_que_os_guardou', async () => {
    // Arrange
    mockFetch(desafio('mfa_enrollment_required'), cadastro(), sessao({ recovery_codes: ['AAAA-1111'] }))
    renderLogin()
    await preencherCredenciais()
    fireEvent.change(await screen.findByLabelText(/^Código do aplicativo/), { target: { value: '123456' } })
    fireEvent.click(screen.getByRole('button', { name: 'Confirmar' }))
    await screen.findByText('AAAA-1111')

    // Act
    fireEvent.click(screen.getByLabelText('Guardei os códigos'))
    fireEvent.click(screen.getByRole('button', { name: 'Continuar' }))

    // Assert
    expect(await screen.findByText('Início')).toBeInTheDocument()
    expect(screen.queryByText('AAAA-1111')).toBeNull()
  })

  it('deveria_voltar_ao_login_com_aviso_quando_o_token_temporario_expira_na_troca_de_senha', async () => {
    // Arrange
    mockFetch(desafio('password_change_required'), jsonResponse(401, { detail: 'Credenciais inválidas' }))
    renderLogin()
    await preencherCredenciais()

    // Act
    fireEvent.change(await screen.findByLabelText(/^Nova senha/), { target: { value: 'NovaSenhaFicticia456' } })
    fireEvent.change(screen.getByLabelText(/^Confirmar nova senha/), { target: { value: 'NovaSenhaFicticia456' } })
    fireEvent.click(screen.getByRole('button', { name: 'Salvar nova senha' }))

    // Assert
    expect(await screen.findByRole('alert')).toHaveTextContent('Seu acesso expirou')
    expect(screen.getByLabelText(/^E-mail/)).toBeInTheDocument()
  })
})

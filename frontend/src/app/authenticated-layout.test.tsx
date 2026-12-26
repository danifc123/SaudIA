import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { RouterProvider, createMemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { clearSession, getAccessToken, setAccessToken } from '../shared/session/session-store'
import { mockFetch } from '../test/http'
import { makeJwt } from '../test/jwt'
import { AuthenticatedLayout } from './authenticated-layout'

afterEach(() => {
  clearSession()
  vi.unstubAllGlobals()
})

function renderLayout(role: 'admin' | 'profissional' = 'profissional') {
  setAccessToken(makeJwt({ sub: 'usuario-ficticio', role }))
  const router = createMemoryRouter(
    [
      { path: '/entrar', element: <p>Tela de entrada</p> },
      { element: <AuthenticatedLayout />, children: [{ path: '/', element: <p>Conteúdo da área</p> }] },
    ],
    { initialEntries: ['/'] },
  )
  return render(<RouterProvider router={router} />)
}

describe('Casca autenticada', () => {
  it('deveria_mostrar_saudacao_neutra_menu_vazio_e_o_botao_sair_quando_o_usuario_logado_e_admin', () => {
    // Arrange
    const papel = 'admin'

    // Act
    renderLayout(papel)

    // Assert
    expect(screen.getByText('Conteúdo da área')).toBeInTheDocument()
    expect(screen.getByText('Bem-vindo ao SaudIA')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Sair' })).toBeInTheDocument()
    expect(screen.getByRole('navigation', { name: 'Menu principal' }).querySelectorAll('a, button')).toHaveLength(0)
  })

  it('deveria_mostrar_os_itens_do_profissional_no_menu_quando_o_usuario_logado_e_profissional', () => {
    // Arrange
    const papel = 'profissional'

    // Act
    renderLayout(papel)

    // Assert
    const menu = screen.getByRole('navigation', { name: 'Menu principal' })
    expect(menu.querySelectorAll('a, button')).toHaveLength(3)
    expect(screen.getByRole('link', { name: 'Pacientes' })).toHaveAttribute('href', '/pacientes')
    expect(screen.getByRole('link', { name: 'Modelos' })).toHaveAttribute('href', '/modelos')
    expect(screen.getByRole('link', { name: 'Credencial de IA' })).toHaveAttribute('href', '/configuracoes/ia')
  })

  it('deveria_chamar_o_logout_descartar_o_token_e_voltar_ao_login_quando_o_usuario_sai', async () => {
    // Arrange
    const fetchMock = mockFetch(new Response(null, { status: 204 }))
    renderLayout()

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Sair' }))

    // Assert
    expect(await screen.findByText('Tela de entrada')).toBeInTheDocument()
    expect((fetchMock.mock.calls[0] as unknown as [string])[0]).toBe('/api/v1/auth/logout')
    expect(getAccessToken()).toBeNull()
  })

  it('deveria_voltar_ao_login_mesmo_quando_a_chamada_de_logout_falha', async () => {
    // Arrange
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('rede fora do ar')))
    renderLayout()

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Sair' }))

    // Assert
    expect(await screen.findByText('Tela de entrada')).toBeInTheDocument()
    await waitFor(() => expect(getAccessToken()).toBeNull())
  })
})

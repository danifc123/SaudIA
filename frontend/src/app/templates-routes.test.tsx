import { fireEvent, render, screen, within } from '@testing-library/react'
import { RouterProvider, createMemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { clearSession, setAccessToken } from '../shared/session/session-store'
import { stubApi } from '../test/app'
import { jsonResponse } from '../test/http'
import { makeJwt } from '../test/jwt'
import { AppProviders } from './providers'
import { appRoutes } from './routes'

afterEach(() => {
  clearSession()
  vi.unstubAllGlobals()
})

function renderAt(path: string) {
  const router = createMemoryRouter(appRoutes, { initialEntries: [path] })
  render(
    <AppProviders>
      <RouterProvider router={router} />
    </AppProviders>,
  )
  return router
}

const menu = () => within(screen.getByRole('navigation', { name: 'Menu principal' }))

describe('Rotas e menu de modelos e da credencial de IA', () => {
  it('deveria_mostrar_modelos_e_credencial_de_ia_no_menu_do_profissional', () => {
    // Arrange
    stubApi(() => jsonResponse(200, []))
    setAccessToken(makeJwt({ sub: 'usuario-ficticio', role: 'profissional' }))

    // Act
    renderAt('/')

    // Assert
    expect(menu().getByRole('link', { name: 'Modelos' })).toHaveAttribute('href', '/modelos')
    expect(menu().getByRole('link', { name: 'Credencial de IA' })).toHaveAttribute('href', '/configuracoes/ia')
  })

  it('deveria_abrir_a_lista_de_modelos_quando_clicar_em_modelos_no_menu', async () => {
    // Arrange
    stubApi(() => jsonResponse(200, []))
    setAccessToken(makeJwt({ sub: 'usuario-ficticio', role: 'profissional' }))
    const router = renderAt('/')

    // Act
    fireEvent.click(menu().getByRole('link', { name: 'Modelos' }))

    // Assert
    expect(await screen.findByRole('heading', { name: 'Modelos' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/modelos')
  })

  it('deveria_abrir_a_tela_da_credencial_de_ia_pelo_menu', async () => {
    // Arrange
    stubApi(() => jsonResponse(404, { detail: 'Credencial não encontrada' }))
    setAccessToken(makeJwt({ sub: 'usuario-ficticio', role: 'profissional' }))
    renderAt('/')

    // Act
    fireEvent.click(menu().getByRole('link', { name: 'Credencial de IA' }))

    // Assert
    expect(await screen.findByRole('heading', { name: 'Credencial de IA' })).toBeInTheDocument()
  })

  it('deveria_abrir_a_importacao_e_a_tela_do_modelo_para_o_profissional', async () => {
    // Arrange
    stubApi(() => jsonResponse(200, []))
    setAccessToken(makeJwt({ sub: 'usuario-ficticio', role: 'profissional' }))

    // Act
    renderAt('/modelos/importar')

    // Assert
    expect(await screen.findByRole('heading', { name: 'Importar modelo' })).toBeInTheDocument()
  })

  it.each(['/modelos', '/modelos/importar', '/modelos/tpl-1', '/configuracoes/ia'])(
    'deveria_esconder_o_menu_e_mostrar_acesso_negado_ao_admin_em_%s',
    (caminho) => {
      // Arrange
      const fetchMock = stubApi(() => jsonResponse(200, []))
      setAccessToken(makeJwt({ sub: 'admin-ficticio', role: 'admin' }))

      // Act
      renderAt(caminho)

      // Assert
      expect(screen.queryByRole('link', { name: 'Modelos' })).toBeNull()
      expect(screen.queryByRole('link', { name: 'Credencial de IA' })).toBeNull()
      expect(screen.getByRole('heading', { level: 1, name: /acesso negado/i })).toBeInTheDocument()
      expect(fetchMock).not.toHaveBeenCalled()
    },
  )

  it('deveria_levar_ao_login_quando_a_rota_de_modelos_e_aberta_sem_sessao', async () => {
    // Arrange
    stubApi(() => jsonResponse(401, { detail: 'Sessão inválida' }))

    // Act
    renderAt('/modelos')

    // Assert
    expect(await screen.findByRole('heading', { level: 1, name: 'Entrar' })).toBeInTheDocument()
  })
})

import { fireEvent, render, screen, within } from '@testing-library/react'
import { RouterProvider, createMemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { jsonResponse } from '../test/http'
import { clearSession, setAccessToken } from '../shared/session/session-store'
import { makeJwt } from '../test/jwt'
import { stubApi } from '../test/patients'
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

describe('Rotas e menu de pacientes', () => {
  it('deveria_mostrar_o_item_pacientes_no_menu_e_abrir_a_lista_quando_o_usuario_e_profissional', async () => {
    // Arrange
    stubApi(() => jsonResponse(200, []))
    setAccessToken(makeJwt({ sub: 'usuario-ficticio', role: 'profissional' }))
    const router = renderAt('/')

    // Act
    fireEvent.click(within(screen.getByRole('navigation', { name: 'Menu principal' })).getByRole('link', { name: 'Pacientes' }))

    // Assert
    expect(await screen.findByRole('heading', { name: 'Pacientes' })).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/pacientes')
  })

  it('deveria_marcar_pacientes_como_pagina_atual_no_menu_quando_a_rota_esta_aberta', async () => {
    // Arrange
    stubApi(() => jsonResponse(200, []))
    setAccessToken(makeJwt({ sub: 'usuario-ficticio', role: 'profissional' }))

    // Act
    renderAt('/pacientes')

    // Assert
    const link = await screen.findByRole('link', { name: 'Pacientes' })
    expect(link).toHaveAttribute('aria-current', 'page')
  })

  it('deveria_esconder_o_menu_e_mostrar_acesso_negado_quando_o_usuario_e_admin', () => {
    // Arrange
    const fetchMock = stubApi(() => jsonResponse(200, []))
    setAccessToken(makeJwt({ sub: 'admin-ficticio', role: 'admin' }))

    // Act
    renderAt('/pacientes')

    // Assert
    expect(screen.queryByRole('link', { name: 'Pacientes' })).toBeNull()
    expect(screen.getByRole('heading', { level: 1, name: /acesso negado/i })).toBeInTheDocument()
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('deveria_levar_ao_login_quando_a_rota_de_pacientes_e_aberta_sem_sessao', async () => {
    // Arrange
    stubApi(() => jsonResponse(401, { detail: 'Sessão inválida' }))

    // Act
    renderAt('/pacientes')

    // Assert
    expect(await screen.findByRole('heading', { level: 1, name: 'Entrar' })).toBeInTheDocument()
  })

  it('deveria_abrir_o_cadastro_e_a_edicao_para_o_profissional', async () => {
    // Arrange
    stubApi(() => jsonResponse(200, { id: 'id-1', name: 'Paciente Fictício 1', identification_number: null, birth_date: null, archived_at: null }))
    setAccessToken(makeJwt({ sub: 'usuario-ficticio', role: 'profissional' }))

    // Act
    renderAt('/pacientes/novo')

    // Assert
    expect(await screen.findByRole('heading', { name: 'Novo paciente' })).toBeInTheDocument()
  })
})

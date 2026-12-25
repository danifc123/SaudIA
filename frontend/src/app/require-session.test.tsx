import { render, screen } from '@testing-library/react'
import { RouterProvider, createMemoryRouter, useLocation } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { clearSession, setAccessToken } from '../shared/session/session-store'
import { jsonResponse, mockFetch } from '../test/http'
import { makeJwt } from '../test/jwt'
import { RequireSession } from './require-session'

const TOKEN = makeJwt({ sub: 'usuario-ficticio', role: 'profissional' })

afterEach(() => {
  clearSession()
  vi.unstubAllGlobals()
})

function LoginFalso() {
  const origem = (useLocation().state as { from?: string } | null)?.from
  return <p>Tela de entrada (voltar para {origem})</p>
}

function renderAt(path: string) {
  const router = createMemoryRouter(
    [
      { path: '/entrar', element: <LoginFalso /> },
      { element: <RequireSession />, children: [{ path: '/area', element: <p>Área protegida</p> }] },
    ],
    { initialEntries: [path] },
  )
  return render(<RouterProvider router={router} />)
}

describe('Proteção por sessão', () => {
  it('deveria_mostrar_carregando_e_depois_a_area_quando_o_refresh_recupera_a_sessao', async () => {
    // Arrange
    mockFetch(jsonResponse(200, { access_token: TOKEN, token_type: 'bearer', expires_in: 900 }))

    // Act
    renderAt('/area')

    // Assert
    expect(screen.getByRole('status')).toHaveTextContent('Carregando')
    expect(await screen.findByText('Área protegida')).toBeInTheDocument()
  })

  it('deveria_ir_ao_login_guardando_a_rota_pedida_quando_nao_ha_sessao', async () => {
    // Arrange
    mockFetch(jsonResponse(401, { detail: 'Sessão inválida' }))

    // Act
    renderAt('/area')

    // Assert
    expect(await screen.findByText('Tela de entrada (voltar para /area)')).toBeInTheDocument()
    expect(screen.queryByText('Área protegida')).toBeNull()
  })

  it('deveria_mostrar_a_area_direto_quando_a_sessao_ja_esta_em_memoria', () => {
    // Arrange
    setAccessToken(TOKEN)

    // Act
    renderAt('/area')

    // Assert
    expect(screen.getByText('Área protegida')).toBeInTheDocument()
  })
})

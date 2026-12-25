import { render, screen } from '@testing-library/react'
import { RouterProvider, createMemoryRouter } from 'react-router'
import { afterEach, describe, expect, it } from 'vitest'

import { ApiError } from '../shared/api/api-error'
import { clearSession, setAccessToken } from '../shared/session/session-store'
import { makeJwt } from '../test/jwt'
import { RequireRole } from './require-role'
import { RouteError } from './route-error'

afterEach(clearSession)

function AreaQueQuebra(): never {
  throw new ApiError(403, 'Sem permissão')
}

function renderAt(path: string) {
  const router = createMemoryRouter(
    [
      {
        errorElement: <RouteError />,
        children: [
          { element: <RequireRole roles={['admin']} />, children: [{ path: '/admin', element: <p>Painel do admin</p> }] },
          { path: '/proibida', element: <AreaQueQuebra /> },
        ],
      },
    ],
    { initialEntries: [path] },
  )
  return render(<RouterProvider router={router} />)
}

describe('Proteção por papel', () => {
  it('deveria_mostrar_acesso_negado_e_nao_carregar_a_area_quando_o_profissional_abre_rota_de_admin', () => {
    // Arrange
    setAccessToken(makeJwt({ sub: 'usuario-ficticio', role: 'profissional' }))

    // Act
    renderAt('/admin')

    // Assert
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Acesso negado')
    expect(screen.queryByText('Painel do admin')).toBeNull()
  })

  it('deveria_mostrar_a_area_quando_o_papel_do_usuario_e_permitido', () => {
    // Arrange
    setAccessToken(makeJwt({ sub: 'usuario-ficticio', role: 'admin' }))

    // Act
    renderAt('/admin')

    // Assert
    expect(screen.getByText('Painel do admin')).toBeInTheDocument()
  })

  it('deveria_mostrar_acesso_negado_quando_o_backend_responde_403', () => {
    // Arrange
    setAccessToken(makeJwt({ sub: 'usuario-ficticio', role: 'profissional' }))

    // Act
    renderAt('/proibida')

    // Assert
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Acesso negado')
  })
})

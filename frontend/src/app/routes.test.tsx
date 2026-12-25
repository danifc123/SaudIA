import { render, screen } from '@testing-library/react'
import { RouterProvider, createMemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import indexHtml from '../../index.html?raw'
import { clearSession, setAccessToken } from '../shared/session/session-store'
import { jsonResponse, mockFetch } from '../test/http'
import { makeJwt } from '../test/jwt'
import { appRoutes } from './routes'

afterEach(() => {
  clearSession()
  vi.unstubAllGlobals()
})

function renderAt(path: string) {
  const router = createMemoryRouter(appRoutes, { initialEntries: [path] })
  return render(<RouterProvider router={router} />)
}

describe('Rotas da aplicação', () => {
  it('deveria_exibir_o_titulo_do_sistema_quando_a_pagina_inicial_for_renderizada', () => {
    // Arrange
    setAccessToken(makeJwt({ sub: 'usuario-ficticio', role: 'profissional' }))
    renderAt('/')

    // Act
    const titulo = screen.getByRole('heading', { level: 1 })

    // Assert
    expect(titulo).toHaveTextContent('SaudIA')
  })

  it('deveria_levar_ao_login_quando_a_pagina_inicial_e_aberta_sem_sessao', async () => {
    // Arrange
    mockFetch(jsonResponse(401, { detail: 'Sessão inválida' }))

    // Act
    renderAt('/')

    // Assert
    expect(await screen.findByRole('heading', { level: 1, name: 'Entrar' })).toBeInTheDocument()
  })

  it('deveria_exibir_pagina_nao_encontrado_em_pt_br_quando_a_rota_nao_existe', () => {
    // Arrange
    renderAt('/rota-que-nao-existe')

    // Act
    const titulo = screen.getByRole('heading', { level: 1 })
    const link = screen.getByRole('link', { name: 'Voltar ao início' })

    // Assert
    expect(titulo).toHaveTextContent('Página não encontrada')
    expect(link).toHaveAttribute('href', '/')
  })

  it('deveria_declarar_idioma_pt_br_no_documento_html', () => {
    // Arrange
    const documento = new DOMParser().parseFromString(indexHtml, 'text/html')

    // Act
    const idioma = documento.documentElement.getAttribute('lang')

    // Assert
    expect(idioma).toBe('pt-BR')
  })
})

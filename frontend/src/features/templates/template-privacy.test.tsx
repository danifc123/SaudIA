import { fireEvent, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { clearSession } from '../../shared/session/session-store'
import { renderRoutes } from '../../test/app'
import { makeDetail, stubTemplateServer } from '../../test/templates'
import { TemplatePage } from './template-page'

afterEach(() => {
  clearSession()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  localStorage.clear()
  sessionStorage.clear()
})

describe('Privacidade dos modelos', () => {
  it('deveria_manter_nome_e_conteudo_fora_de_aviso_titulo_url_console_e_armazenamento', async () => {
    // Arrange
    const espioes = (['log', 'info', 'warn', 'error', 'debug'] as const).map((n) => vi.spyOn(console, n))
    stubTemplateServer(makeDetail(1, { name: 'Nome Secreto do Modelo' }))
    const { router } = renderRoutes([{ path: '/modelos/:id', element: <TemplatePage /> }], '/modelos/tpl-1')
    await screen.findByRole('heading', { name: 'Revisar modelo' })
    fireEvent.change(screen.getByLabelText('Texto do bloco 2'), { target: { value: 'Texto Secreto {{nome}}' } })

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Salvar alterações' }))
    await screen.findByText('Modelo salvo')

    // Assert
    const guardado = JSON.stringify({ ...localStorage }) + JSON.stringify({ ...sessionStorage })
    expect(guardado).not.toMatch(/Secreto|Clínica Fictícia/)
    expect(router.state.location.pathname + router.state.location.search).toBe('/modelos/tpl-1')
    expect(document.title).not.toMatch(/Secreto/)
    expect(screen.queryByText(/Modelo salvo.*Secreto/)).toBeNull()
    espioes.forEach((espiao) => expect(espiao).not.toHaveBeenCalled())
  })
})

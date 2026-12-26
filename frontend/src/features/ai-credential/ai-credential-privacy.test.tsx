import { fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { clearSession } from '../../shared/session/session-store'
import { renderRoutes, stubApi } from '../../test/app'
import { jsonResponse } from '../../test/http'
import { AiCredentialPage } from './ai-credential-page'

afterEach(() => {
  clearSession()
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  localStorage.clear()
  sessionStorage.clear()
})

const CHAVE = 'chave-ficticia-SEGREDO-9999'

describe('Privacidade da credencial de IA', () => {
  it('deveria_manter_a_chave_fora_do_armazenamento_da_url_do_titulo_e_do_console_quando_salva', async () => {
    // Arrange
    const espioes = (['log', 'info', 'warn', 'error', 'debug'] as const).map((n) => vi.spyOn(console, n))
    stubApi((_url, init) =>
      init.method === 'PUT'
        ? jsonResponse(200, { provider: 'openai', model: 'm', base_url: null, masked_key: '****9999', updated_at: 'x' })
        : jsonResponse(404, { detail: 'Credencial não encontrada' }),
    )
    const { router } = renderRoutes([{ path: '/configuracoes/ia', element: <AiCredentialPage /> }], '/configuracoes/ia')
    await screen.findByLabelText(/Modelo/)
    fireEvent.change(screen.getByLabelText(/Modelo/), { target: { value: 'modelo-ficticio' } })
    fireEvent.change(screen.getByLabelText(/Chave de API/), { target: { value: CHAVE } })

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Salvar' }))
    await screen.findByText('Credencial salva')

    // Assert
    const guardado = JSON.stringify({ ...localStorage }) + JSON.stringify({ ...sessionStorage })
    expect(guardado).not.toContain(CHAVE)
    expect(router.state.location.pathname + router.state.location.search).toBe('/configuracoes/ia')
    expect(document.title).not.toContain(CHAVE)
    await waitFor(() => expect(screen.getByLabelText(/Chave de API/)).toHaveValue(''))
    espioes.forEach((espiao) => expect(espiao).not.toHaveBeenCalled())
  })

  it('deveria_usar_campo_de_senha_sem_autopreenchimento_quando_pede_a_chave', async () => {
    // Arrange
    stubApi(() => jsonResponse(404, { detail: 'Credencial não encontrada' }))

    // Act
    renderRoutes([{ path: '/configuracoes/ia', element: <AiCredentialPage /> }], '/configuracoes/ia')
    const campo = await screen.findByLabelText(/Chave de API/)

    // Assert
    expect(campo).toHaveAttribute('type', 'password')
    expect(campo).toHaveAttribute('autocomplete', 'off')
  })
})

import { QueryClient, useQueryClient } from '@tanstack/react-query'
import { act, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'

import { clearSession, setAccessToken } from '../shared/session/session-store'
import { makeJwt } from '../test/jwt'
import { AppProviders } from './providers'

afterEach(() => clearSession())

function CacheProbe() {
  const client = useQueryClient()
  return <p>{client.getQueryCache().getAll().length} consultas</p>
}

describe('Provedores da aplicação', () => {
  it('deveria_renderizar_os_filhos_e_aplicar_a_marca_do_sistema_quando_montado', () => {
    // Arrange
    render(
      <AppProviders>
        <p>Conteúdo de teste</p>
      </AppProviders>,
    )

    // Act
    const texto = screen.getByText('Conteúdo de teste')

    // Assert
    expect(texto).toBeInTheDocument()
    expect(document.documentElement.dataset.brand).toBe('clinica')
  })

  it('deveria_oferecer_o_cache_de_dados_aos_filhos_quando_montado', () => {
    // Arrange / Act
    render(
      <AppProviders>
        <CacheProbe />
      </AppProviders>,
    )

    // Assert
    expect(screen.getByText('0 consultas')).toBeInTheDocument()
  })

  it('deveria_esvaziar_o_cache_quando_a_sessao_termina_com_a_aplicacao_montada', () => {
    // Arrange
    const client = new QueryClient()
    setAccessToken(makeJwt({ sub: 'usuario-ficticio', role: 'profissional' }))
    render(
      <AppProviders queryClient={client}>
        <p>Conteúdo de teste</p>
      </AppProviders>,
    )
    client.setQueryData(['patients', 'list'], [{ id: 'p1' }])

    // Act
    act(() => clearSession())

    // Assert
    expect(client.getQueryCache().getAll()).toHaveLength(0)
  })
})

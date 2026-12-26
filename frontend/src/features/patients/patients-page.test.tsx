import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { clearSession } from '../../shared/session/session-store'
import { jsonResponse } from '../../test/http'
import { makePatient, renderRoutes, stubApi } from '../../test/patients'
import { PatientsPage } from './patients-page'

afterEach(() => {
  clearSession()
  vi.unstubAllGlobals()
  localStorage.clear()
})

const routes = [
  { path: '/pacientes', element: <PatientsPage /> },
  { path: '/pacientes/novo', element: <p>Tela de cadastro</p> },
]

function paramsOf(mock: ReturnType<typeof stubApi>, index: number) {
  const url = (mock.mock.calls[index] as unknown as [string])[0]
  return new URLSearchParams(url.split('?')[1])
}

describe('Lista de pacientes', () => {
  it('deveria_mostrar_nome_numero_nascimento_e_situacao_quando_ha_pacientes', async () => {
    // Arrange
    stubApi(() =>
      jsonResponse(200, [
        makePatient(1, { identification_number: '0123', birth_date: '2015-03-09' }),
        makePatient(2),
      ]),
    )

    // Act
    renderRoutes(routes, '/pacientes')

    // Assert
    const tabela = await screen.findByRole('region', { name: 'Pacientes' })
    expect(within(tabela).getByText('Paciente Fictício 1')).toBeInTheDocument()
    expect(within(tabela).getByText('0123')).toBeInTheDocument()
    expect(within(tabela).getByText('09/03/2015')).toBeInTheDocument()
    expect(within(tabela).getAllByText('Ativo')).toHaveLength(2)
  })

  it('deveria_mostrar_carregando_enquanto_a_lista_nao_chega', () => {
    // Arrange
    stubApi(() => new Promise<Response>(() => undefined))

    // Act
    renderRoutes(routes, '/pacientes')

    // Assert
    expect(screen.getByRole('status', { name: 'Carregando pacientes' })).toBeInTheDocument()
  })

  it('deveria_mostrar_lista_vazia_com_acao_de_cadastrar_o_primeiro_paciente', async () => {
    // Arrange
    stubApi(() => jsonResponse(200, []))
    const { router } = renderRoutes(routes, '/pacientes')

    // Act
    fireEvent.click(await screen.findByRole('button', { name: 'Cadastrar primeiro paciente' }))

    // Assert
    expect(await screen.findByText('Tela de cadastro')).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/pacientes/novo')
  })

  it('deveria_mostrar_erro_generico_e_tentar_de_novo_quando_a_api_falha', async () => {
    // Arrange
    let falhar = true
    const mock = stubApi(() => (falhar ? jsonResponse(500, { detail: 'x' }) : jsonResponse(200, [makePatient(1)])))
    renderRoutes(routes, '/pacientes')
    expect(await screen.findByText('Não foi possível carregar os pacientes.')).toBeInTheDocument()
    falhar = false

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Tentar de novo' }))

    // Assert
    expect(await screen.findByText('Paciente Fictício 1')).toBeInTheDocument()
    expect(mock).toHaveBeenCalledTimes(2)
  })

  it('deveria_enviar_uma_unica_consulta_depois_da_pausa_e_manter_a_busca_fora_da_url', async () => {
    // Arrange
    const mock = stubApi(() => jsonResponse(200, [makePatient(1)]))
    const { router } = renderRoutes(routes, '/pacientes')
    await screen.findByText('Paciente Fictício 1')
    const busca = screen.getByLabelText('Buscar por nome')

    // Act
    fireEvent.change(busca, { target: { value: 'm' } })
    fireEvent.change(busca, { target: { value: 'ma' } })
    fireEvent.change(busca, { target: { value: 'mar' } })

    // Assert
    await waitFor(() => expect(mock).toHaveBeenCalledTimes(2))
    expect(paramsOf(mock, 1).get('q')).toBe('mar')
    expect(router.state.location.pathname).toBe('/pacientes')
    expect(router.state.location.search).toBe('')
    expect(localStorage.length).toBe(0)
    expect(sessionStorage.length).toBe(0)
  })

  it('deveria_mostrar_nenhum_encontrado_sem_repetir_o_texto_buscado', async () => {
    // Arrange
    stubApi((url) => jsonResponse(200, url.searchParams.get('q') ? [] : [makePatient(1)]))
    renderRoutes(routes, '/pacientes')
    await screen.findByText('Paciente Fictício 1')

    // Act
    fireEvent.change(screen.getByLabelText('Buscar por nome'), { target: { value: 'zzz' } })

    // Assert
    expect(await screen.findByText('Nenhum paciente encontrado.')).toBeInTheDocument()
    expect(screen.queryByText(/zzz/, { selector: 'p, h3, span' })).toBeNull()
  })

  it('deveria_mostrar_somente_arquivados_e_voltar_a_primeira_pagina_quando_troca_a_visao', async () => {
    // Arrange
    const mock = stubApi((url) =>
      jsonResponse(
        200,
        url.searchParams.get('include_archived') === 'true'
          ? [makePatient(1), makePatient(2, { archived_at: '2026-01-01T00:00:00Z' })]
          : Array.from({ length: 51 }, (_, i) => makePatient(i + 10)),
      ),
    )
    renderRoutes(routes, '/pacientes')
    await screen.findByText('Paciente Fictício 10')
    fireEvent.click(screen.getByRole('button', { name: 'Próxima' }))
    await screen.findByText('Página 2')

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Arquivados' }))

    // Assert
    expect(await screen.findByText('Paciente Fictício 2')).toBeInTheDocument()
    expect(screen.queryByText('Paciente Fictício 1')).toBeNull()
    expect(screen.getByText('Arquivado')).toBeInTheDocument()
    const ultima = mock.mock.calls.length - 1
    expect(paramsOf(mock, ultima).get('offset')).toBe('0')
  })

  it('deveria_paginar_de_50_em_50_e_desabilitar_proxima_na_ultima_pagina', async () => {
    // Arrange
    const mock = stubApi((url) =>
      jsonResponse(
        200,
        url.searchParams.get('offset') === '0'
          ? Array.from({ length: 51 }, (_, i) => makePatient(i))
          : [makePatient(100)],
      ),
    )
    renderRoutes(routes, '/pacientes')
    await screen.findByText('Paciente Fictício 0')

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Próxima' }))

    // Assert
    expect(await screen.findByText('Paciente Fictício 100')).toBeInTheDocument()
    expect(paramsOf(mock, 1).get('offset')).toBe('50')
    expect(screen.getByRole('button', { name: 'Próxima' })).toBeDisabled()
  })

  it('deveria_voltar_a_primeira_pagina_quando_o_texto_da_busca_muda', async () => {
    // Arrange
    const mock = stubApi((url) =>
      jsonResponse(200, url.searchParams.get('offset') === '0' ? Array.from({ length: 51 }, (_, i) => makePatient(i)) : [makePatient(100)]),
    )
    renderRoutes(routes, '/pacientes')
    await screen.findByText('Paciente Fictício 0')
    fireEvent.click(screen.getByRole('button', { name: 'Próxima' }))
    await screen.findByText('Página 2')

    // Act
    fireEvent.change(screen.getByLabelText('Buscar por nome'), { target: { value: 'ana' } })

    // Assert
    await waitFor(() => {
      const ultima = mock.mock.calls.length - 1
      expect(paramsOf(mock, ultima).get('q')).toBe('ana')
    })
    const ultima = mock.mock.calls.length - 1
    expect(paramsOf(mock, ultima).get('offset')).toBe('0')
    expect(screen.getByText('Página 1')).toBeInTheDocument()
  })
})

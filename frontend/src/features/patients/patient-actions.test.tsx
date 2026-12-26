import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { clearSession } from '../../shared/session/session-store'
import { jsonResponse } from '../../test/http'
import { makePatient, renderRoutes, stubApi } from '../../test/patients'
import { EditPatientPage } from './edit-patient-page'
import { PatientsPage } from './patients-page'

afterEach(() => {
  clearSession()
  vi.unstubAllGlobals()
})

const ARQUIVADO = '2026-01-01T00:00:00Z'
const routes = [
  { path: '/pacientes', element: <PatientsPage /> },
  { path: '/pacientes/:id', element: <EditPatientPage /> },
]

function metodos(mock: ReturnType<typeof stubApi>) {
  return mock.mock.calls.map((c) => {
    const [url, init] = c as unknown as [string, RequestInit]
    return `${init.method} ${url.split('?')[0]}`
  })
}

describe('Arquivar e desarquivar na lista', () => {
  it('deveria_arquivar_o_paciente_ativo_e_avisar_sem_o_nome', async () => {
    // Arrange
    const mock = stubApi((_url, init) =>
      init.method === 'POST' ? jsonResponse(200, makePatient(1, { archived_at: ARQUIVADO })) : jsonResponse(200, [makePatient(1)]),
    )
    renderRoutes(routes, '/pacientes')
    const botao = await screen.findByRole('button', { name: 'Arquivar Paciente Fictício 1' })

    // Act
    fireEvent.click(botao)

    // Assert
    expect(await screen.findByText('Paciente arquivado')).toBeInTheDocument()
    expect(metodos(mock)).toContain('POST /api/v1/patients/id-1/archive')
    expect(screen.queryByText(/Paciente arquivado.*Fictício/)).toBeNull()
  })

  it('deveria_desarquivar_o_paciente_na_visao_arquivados', async () => {
    // Arrange
    const mock = stubApi((_url, init) =>
      init.method === 'POST' ? jsonResponse(200, makePatient(1)) : jsonResponse(200, [makePatient(1, { archived_at: ARQUIVADO })]),
    )
    renderRoutes(routes, '/pacientes')
    fireEvent.click(await screen.findByRole('button', { name: 'Arquivados' }))

    // Act
    fireEvent.click(await screen.findByRole('button', { name: 'Desarquivar Paciente Fictício 1' }))

    // Assert
    expect(await screen.findByText('Paciente desarquivado')).toBeInTheDocument()
    expect(metodos(mock)).toContain('POST /api/v1/patients/id-1/unarchive')
  })

  it('deveria_avisar_erro_generico_quando_o_arquivamento_falha', async () => {
    // Arrange
    stubApi((_url, init) => (init.method === 'POST' ? jsonResponse(500, { detail: 'x' }) : jsonResponse(200, [makePatient(1)])))
    renderRoutes(routes, '/pacientes')

    // Act
    fireEvent.click(await screen.findByRole('button', { name: 'Arquivar Paciente Fictício 1' }))

    // Assert
    expect(await screen.findByText('Não foi possível arquivar o paciente.')).toBeInTheDocument()
  })
})

describe('Exclusão definitiva', () => {
  it('deveria_nao_oferecer_excluir_para_paciente_ativo_na_lista', async () => {
    // Arrange
    stubApi(() => jsonResponse(200, [makePatient(1)]))

    // Act
    renderRoutes(routes, '/pacientes')
    await screen.findByText('Paciente Fictício 1')

    // Assert
    expect(screen.queryByRole('button', { name: /^Excluir/ })).toBeNull()
  })

  it('deveria_pedir_confirmacao_com_aviso_sobre_laudos_e_nao_excluir_antes_de_confirmar', async () => {
    // Arrange
    const mock = stubApi(() => jsonResponse(200, [makePatient(1, { archived_at: ARQUIVADO })]))
    renderRoutes(routes, '/pacientes')
    fireEvent.click(await screen.findByRole('button', { name: 'Arquivados' }))

    // Act
    fireEvent.click(await screen.findByRole('button', { name: 'Excluir Paciente Fictício 1' }))

    // Assert
    const dialogo = await screen.findByRole('dialog')
    expect(within(dialogo).getByText(/laudos deste paciente também serão apagados/)).toBeInTheDocument()
    expect(within(dialogo).getByText(/não pode ser desfeita/)).toBeInTheDocument()
    expect(metodos(mock).some((m) => m.startsWith('DELETE'))).toBe(false)
  })

  it('deveria_excluir_avisar_sem_o_nome_e_atualizar_a_lista_quando_confirma', async () => {
    // Arrange
    let excluido = false
    const mock = stubApi((_url, init) => {
      if (init.method === 'DELETE') {
        excluido = true
        return new Response(null, { status: 204 })
      }
      return jsonResponse(200, excluido ? [] : [makePatient(1, { archived_at: ARQUIVADO })])
    })
    renderRoutes(routes, '/pacientes')
    fireEvent.click(await screen.findByRole('button', { name: 'Arquivados' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Excluir Paciente Fictício 1' }))
    const dialogo = await screen.findByRole('dialog')

    // Act
    fireEvent.click(within(dialogo).getByRole('button', { name: 'Excluir' }))

    // Assert
    expect(await screen.findByText('Paciente excluído')).toBeInTheDocument()
    await waitFor(() => expect(screen.queryByText('Paciente Fictício 1')).toBeNull())
    expect(metodos(mock)).toContain('DELETE /api/v1/patients/id-1')
  })

  it('deveria_nao_enviar_exclusao_quando_cancela', async () => {
    // Arrange
    const mock = stubApi(() => jsonResponse(200, [makePatient(1, { archived_at: ARQUIVADO })]))
    renderRoutes(routes, '/pacientes')
    fireEvent.click(await screen.findByRole('button', { name: 'Arquivados' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Excluir Paciente Fictício 1' }))
    const dialogo = await screen.findByRole('dialog')

    // Act
    fireEvent.click(within(dialogo).getByRole('button', { name: 'Cancelar' }))

    // Assert
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(metodos(mock).some((m) => m.startsWith('DELETE'))).toBe(false)
  })
})

describe('Ações na tela de edição', () => {
  it('deveria_oferecer_arquivar_e_nao_excluir_quando_o_paciente_esta_ativo', async () => {
    // Arrange
    stubApi(() => jsonResponse(200, makePatient(1)))

    // Act
    renderRoutes(routes, '/pacientes/id-1')
    await screen.findByDisplayValue('Paciente Fictício 1')

    // Assert
    expect(screen.getByRole('button', { name: 'Arquivar paciente' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Excluir paciente' })).toBeNull()
  })

  it('deveria_oferecer_desarquivar_e_excluir_quando_o_paciente_esta_arquivado', async () => {
    // Arrange
    stubApi(() => jsonResponse(200, makePatient(1, { archived_at: ARQUIVADO })))

    // Act
    renderRoutes(routes, '/pacientes/id-1')
    await screen.findByDisplayValue('Paciente Fictício 1')

    // Assert
    expect(screen.getByRole('button', { name: 'Desarquivar paciente' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Excluir paciente' })).toBeInTheDocument()
  })

  it('deveria_voltar_a_lista_depois_de_excluir_pela_edicao', async () => {
    // Arrange
    stubApi((_url, init) =>
      init.method === 'DELETE' ? new Response(null, { status: 204 }) : jsonResponse(200, makePatient(1, { archived_at: ARQUIVADO })),
    )
    renderRoutes(routes, '/pacientes/id-1')
    await screen.findByDisplayValue('Paciente Fictício 1')
    fireEvent.click(screen.getByRole('button', { name: 'Excluir paciente' }))
    const dialogo = await screen.findByRole('dialog')

    // Act
    fireEvent.click(within(dialogo).getByRole('button', { name: 'Excluir' }))

    // Assert
    expect(await screen.findByRole('heading', { name: 'Pacientes' })).toBeInTheDocument()
  })
  it('deveria_nao_consultar_de_novo_o_paciente_excluido_quando_exclui_pela_edicao', async () => {
    // Arrange
    const mock = stubApi((_url, init) =>
      init.method === 'DELETE' ? new Response(null, { status: 204 }) : jsonResponse(200, makePatient(1, { archived_at: ARQUIVADO })),
    )
    renderRoutes(routes, '/pacientes/id-1')
    await screen.findByDisplayValue('Paciente Fictício 1')
    fireEvent.click(screen.getByRole('button', { name: 'Excluir paciente' }))
    const dialogo = await screen.findByRole('dialog')

    // Act
    fireEvent.click(within(dialogo).getByRole('button', { name: 'Excluir' }))
    await screen.findByRole('heading', { name: 'Pacientes' })

    // Assert
    const chamadas = metodos(mock)
    const aposExclusao = chamadas.slice(chamadas.findIndex((m) => m.startsWith('DELETE')) + 1)
    expect(aposExclusao.some((m) => m.endsWith('/patients/id-1'))).toBe(false)
  })
})

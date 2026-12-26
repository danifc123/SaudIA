import { fireEvent, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { clearSession } from '../../shared/session/session-store'
import { jsonResponse } from '../../test/http'
import { makePatient, renderRoutes, stubApi } from '../../test/patients'
import { EditPatientPage } from './edit-patient-page'

afterEach(() => {
  clearSession()
  vi.unstubAllGlobals()
  localStorage.clear()
})

const routes = [
  { path: '/pacientes', element: <p>Lista de pacientes</p> },
  { path: '/pacientes/:id', element: <EditPatientPage /> },
]

describe('Edição de paciente', () => {
  it('deveria_preencher_o_formulario_com_os_dados_atuais_quando_o_paciente_existe', async () => {
    // Arrange
    stubApi(() => jsonResponse(200, makePatient(1, { identification_number: '0123', birth_date: '2015-03-09' })))

    // Act
    renderRoutes(routes, '/pacientes/id-1')

    // Assert
    expect(await screen.findByDisplayValue('Paciente Fictício 1')).toBeInTheDocument()
    expect(screen.getByLabelText('Número de identificação')).toHaveValue('0123')
    expect(screen.getByLabelText('Data de nascimento')).toHaveValue('2015-03-09')
  })

  it('deveria_enviar_a_alteracao_voltar_a_lista_e_avisar_sem_o_nome_quando_salva', async () => {
    // Arrange
    const mock = stubApi((_url, init) =>
      init.method === 'PATCH' ? jsonResponse(200, makePatient(1)) : jsonResponse(200, makePatient(1)),
    )
    renderRoutes(routes, '/pacientes/id-1')
    const nome = await screen.findByDisplayValue('Paciente Fictício 1')
    fireEvent.change(nome, { target: { value: 'Paciente Alterado' } })

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Salvar' }))

    // Assert
    expect(await screen.findByText('Lista de pacientes')).toBeInTheDocument()
    const patch = mock.mock.calls.find((c) => (c as unknown as [string, RequestInit])[1].method === 'PATCH')!
    expect(JSON.parse((patch as unknown as [string, RequestInit])[1].body as string)).toEqual({
      name: 'Paciente Alterado',
      identification_number: null,
      birth_date: null,
    })
    expect(await screen.findByText('Paciente atualizado')).toBeInTheDocument()
    expect(screen.queryByText(/Alterado/)).toBeNull()
  })

  it('deveria_anunciar_o_carregamento_como_status_acessivel_enquanto_busca_o_paciente', () => {
    // Arrange
    stubApi(() => new Promise<Response>(() => undefined))

    // Act
    renderRoutes(routes, '/pacientes/id-1')

    // Assert
    expect(screen.getByRole('status', { name: 'Carregando paciente' })).toBeInTheDocument()
  })

  it('deveria_mostrar_nao_encontrado_com_caminho_de_volta_quando_a_api_responde_404', async () => {
    // Arrange
    stubApi(() => jsonResponse(404, { detail: 'Paciente não encontrado' }))
    renderRoutes(routes, '/pacientes/id-de-outro')

    // Act
    expect(await screen.findByText('Paciente não encontrado.')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Voltar à lista' }))

    // Assert
    expect(await screen.findByText('Lista de pacientes')).toBeInTheDocument()
  })

  it('deveria_manter_o_titulo_da_aba_sem_o_nome_do_paciente_quando_a_tela_e_exibida', async () => {
    // Arrange
    stubApi(() => jsonResponse(200, makePatient(1)))
    const tituloAntes = document.title

    // Act
    renderRoutes(routes, '/pacientes/id-1')
    await screen.findByDisplayValue('Paciente Fictício 1')

    // Assert
    expect(document.title).toBe(tituloAntes)
    expect(document.title).not.toContain('Fictício')
  })

  it('deveria_orientar_a_informar_o_numero_quando_a_edicao_gera_homonimo', async () => {
    // Arrange
    stubApi((_url, init) =>
      init.method === 'PATCH'
        ? jsonResponse(409, { detail: 'Já existe um paciente com este nome e número de identificação' })
        : jsonResponse(200, makePatient(1)),
    )
    renderRoutes(routes, '/pacientes/id-1')
    await screen.findByDisplayValue('Paciente Fictício 1')

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Salvar' }))

    // Assert
    expect(await screen.findByText(/Informe o número de identificação para diferenciá-los/)).toBeInTheDocument()
  })
})

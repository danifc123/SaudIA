import { fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { clearSession } from '../../shared/session/session-store'
import { jsonResponse } from '../../test/http'
import { makePatient, renderRoutes, stubApi } from '../../test/patients'
import { CreatePatientPage } from './create-patient-page'

afterEach(() => {
  clearSession()
  vi.unstubAllGlobals()
  localStorage.clear()
})

const routes = [
  { path: '/pacientes', element: <p>Lista de pacientes</p> },
  { path: '/pacientes/novo', element: <CreatePatientPage /> },
]

function preencherNome(valor: string) {
  fireEvent.change(screen.getByLabelText(/^Nome/), { target: { value: valor } })
}

function salvar() {
  fireEvent.click(screen.getByRole('button', { name: 'Salvar' }))
}

describe('Cadastro de paciente', () => {
  it('deveria_criar_o_paciente_voltar_a_lista_e_avisar_sem_o_nome_quando_salva', async () => {
    // Arrange
    const mock = stubApi((_url, init) => (init.method === 'POST' ? jsonResponse(201, makePatient(1)) : jsonResponse(200, [])))
    renderRoutes(routes, '/pacientes/novo')
    preencherNome('  Maria Fictícia ')
    fireEvent.change(screen.getByLabelText('Número de identificação'), { target: { value: '0123' } })
    fireEvent.change(screen.getByLabelText('Data de nascimento'), { target: { value: '2015-03-09' } })

    // Act
    salvar()

    // Assert
    expect(await screen.findByText('Lista de pacientes')).toBeInTheDocument()
    const [, init] = mock.mock.calls[0] as unknown as [string, RequestInit]
    expect(JSON.parse(init.body as string)).toEqual({
      name: 'Maria Fictícia',
      identification_number: '0123',
      birth_date: '2015-03-09',
    })
    expect(await screen.findByText('Paciente cadastrado')).toBeInTheDocument()
    expect(screen.queryByText(/Maria/)).toBeNull()
  })

  it('deveria_enviar_nulos_quando_numero_e_nascimento_ficam_vazios', async () => {
    // Arrange
    const mock = stubApi(() => jsonResponse(201, makePatient(1)))
    renderRoutes(routes, '/pacientes/novo')
    preencherNome('Maria Fictícia')

    // Act
    salvar()

    // Assert
    await screen.findByText('Lista de pacientes')
    const [, init] = mock.mock.calls[0] as unknown as [string, RequestInit]
    expect(JSON.parse(init.body as string)).toEqual({
      name: 'Maria Fictícia',
      identification_number: null,
      birth_date: null,
    })
  })

  it('deveria_mostrar_erro_no_campo_e_nao_enviar_quando_o_nome_esta_em_branco', () => {
    // Arrange
    const mock = stubApi(() => jsonResponse(201, makePatient(1)))
    renderRoutes(routes, '/pacientes/novo')
    preencherNome('   ')

    // Act
    salvar()

    // Assert
    expect(screen.getByText('Informe o nome do paciente.')).toBeInTheDocument()
    expect(mock).not.toHaveBeenCalled()
  })

  it('deveria_mostrar_erro_no_campo_e_nao_enviar_quando_a_data_de_nascimento_e_futura', () => {
    // Arrange
    const mock = stubApi(() => jsonResponse(201, makePatient(1)))
    renderRoutes(routes, '/pacientes/novo')
    preencherNome('Maria Fictícia')
    fireEvent.change(screen.getByLabelText('Data de nascimento'), { target: { value: '2999-01-01' } })

    // Act
    salvar()

    // Assert
    expect(screen.getByText('A data de nascimento não pode ser futura.')).toBeInTheDocument()
    expect(mock).not.toHaveBeenCalled()
  })

  it('deveria_orientar_a_informar_o_numero_e_manter_os_dados_quando_a_api_responde_409', async () => {
    // Arrange
    stubApi(() => jsonResponse(409, { detail: 'Já existe um paciente com este nome e número de identificação' }))
    renderRoutes(routes, '/pacientes/novo')
    preencherNome('Maria Fictícia')

    // Act
    salvar()

    // Assert
    expect(await screen.findByText(/Informe o número de identificação para diferenciá-los/)).toBeInTheDocument()
    expect(screen.getByLabelText(/^Nome/)).toHaveValue('Maria Fictícia')
  })

  it('deveria_mostrar_o_motivo_e_manter_os_dados_quando_a_api_responde_422', async () => {
    // Arrange
    stubApi(() => jsonResponse(422, { detail: 'O nome do paciente é obrigatório' }))
    renderRoutes(routes, '/pacientes/novo')
    preencherNome('Maria Fictícia')

    // Act
    salvar()

    // Assert
    expect(await screen.findByText('O nome do paciente é obrigatório')).toBeInTheDocument()
    expect(screen.getByLabelText(/^Nome/)).toHaveValue('Maria Fictícia')
  })

  it('deveria_mostrar_mensagem_generica_e_manter_os_dados_quando_a_chamada_falha', async () => {
    // Arrange
    stubApi(() => jsonResponse(500, { detail: 'erro' }))
    renderRoutes(routes, '/pacientes/novo')
    preencherNome('Maria Fictícia')

    // Act
    salvar()

    // Assert
    await waitFor(() => expect(screen.getByText('Não foi possível salvar o paciente.')).toBeInTheDocument())
    expect(screen.getByLabelText(/^Nome/)).toHaveValue('Maria Fictícia')
  })

  it('deveria_voltar_a_lista_sem_enviar_nada_quando_cancela', async () => {
    // Arrange
    const mock = stubApi(() => jsonResponse(200, []))
    renderRoutes(routes, '/pacientes/novo')

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Cancelar' }))

    // Assert
    expect(await screen.findByText('Lista de pacientes')).toBeInTheDocument()
    expect(mock).not.toHaveBeenCalled()
  })
})

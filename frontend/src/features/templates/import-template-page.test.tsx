import { fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { clearSession } from '../../shared/session/session-store'
import { renderRoutes, stubApi } from '../../test/app'
import { jsonResponse } from '../../test/http'
import { ImportTemplatePage } from './import-template-page'

afterEach(() => {
  clearSession()
  vi.unstubAllGlobals()
})

const routes = [
  { path: '/modelos/importar', element: <ImportTemplatePage /> },
  { path: '/modelos', element: <p>Lista de modelos</p> },
  { path: '/modelos/:id', element: <p>Tela do modelo</p> },
  { path: '/configuracoes/ia', element: <p>Tela da credencial</p> },
]

const pdf = (nome = 'modelo.pdf', tipo = 'application/pdf', bytes = 1024) =>
  new File([new Uint8Array(bytes)], nome, { type: tipo })

function preencher({ arquivo = pdf(), declaracao = true, nome = 'Modelo Fictício' } = {}) {
  fireEvent.change(screen.getByLabelText(/Nome do modelo/), { target: { value: nome } })
  if (arquivo) fireEvent.change(screen.getByLabelText(/Arquivo PDF/), { target: { files: [arquivo] } })
  if (declaracao) fireEvent.click(screen.getByRole('checkbox', { name: /não contém dado de paciente/ }))
}

function envios(mock: ReturnType<typeof stubApi>) {
  return mock.mock.calls.filter((c) => (c[1] as RequestInit).method === 'POST')
}

describe('Importação de modelo', () => {
  it('deveria_enviar_e_levar_ao_modelo_importando_quando_os_dados_sao_validos', async () => {
    // Arrange
    const mock = stubApi(() => jsonResponse(202, { template_id: 'tpl-9', job_id: 'j', status: 'importing' }))
    renderRoutes(routes, '/modelos/importar')
    preencher()

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Importar' }))

    // Assert
    expect(await screen.findByText('Tela do modelo')).toBeInTheDocument()
    const corpo = (envios(mock)[0][1] as RequestInit).body as FormData
    expect(corpo.get('declaration')).toBe('true')
    expect((corpo.get('file') as File).name).toBe('modelo.pdf')
  })

  it('deveria_avisar_sem_o_nome_do_modelo_nem_do_arquivo_quando_a_importacao_comeca', async () => {
    // Arrange
    stubApi(() => jsonResponse(202, { template_id: 'tpl-9', job_id: 'j', status: 'importing' }))
    renderRoutes(routes, '/modelos/importar')
    preencher({ nome: 'Nome Secreto do Modelo' })

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Importar' }))

    // Assert
    expect(await screen.findByText('Tela do modelo')).toBeInTheDocument()
    expect(screen.getByText('Importação iniciada')).toBeInTheDocument()
    expect(screen.queryByText(/Nome Secreto/)).toBeNull()
    expect(screen.queryByText(/modelo\.pdf/)).toBeNull()
  })

  it('deveria_exigir_a_declaracao_e_nao_enviar_quando_ela_nao_esta_marcada', async () => {
    // Arrange
    const mock = stubApi(() => jsonResponse(202, {}))
    renderRoutes(routes, '/modelos/importar')
    preencher({ declaracao: false })

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Importar' }))

    // Assert
    expect(await screen.findByText('Marque a declaração para continuar.')).toBeInTheDocument()
    expect(envios(mock)).toHaveLength(0)
  })

  it('deveria_pedir_nome_e_arquivo_quando_estao_vazios', async () => {
    // Arrange
    const mock = stubApi(() => jsonResponse(202, {}))
    renderRoutes(routes, '/modelos/importar')

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Importar' }))

    // Assert
    expect(await screen.findByText('Informe o nome do modelo.')).toBeInTheDocument()
    expect(screen.getByText('Escolha o PDF do modelo.')).toBeInTheDocument()
    expect(envios(mock)).toHaveLength(0)
  })

  it('deveria_recusar_no_campo_o_arquivo_que_nao_e_pdf', async () => {
    // Arrange
    const mock = stubApi(() => jsonResponse(202, {}))
    renderRoutes(routes, '/modelos/importar')

    // Act
    preencher({ arquivo: pdf('modelo.docx', 'application/msword') })
    fireEvent.click(screen.getByRole('button', { name: 'Importar' }))

    // Assert
    expect(await screen.findByText('O arquivo precisa ser um PDF.')).toBeInTheDocument()
    expect(envios(mock)).toHaveLength(0)
  })

  it('deveria_recusar_no_campo_o_pdf_com_mais_de_10_mb', async () => {
    // Arrange
    const mock = stubApi(() => jsonResponse(202, {}))
    renderRoutes(routes, '/modelos/importar')

    // Act
    preencher({ arquivo: pdf('grande.pdf', 'application/pdf', 10 * 1024 * 1024 + 1) })
    fireEvent.click(screen.getByRole('button', { name: 'Importar' }))

    // Assert
    expect(await screen.findByText('O PDF não pode passar de 10 MB.')).toBeInTheDocument()
    expect(envios(mock)).toHaveLength(0)
  })

  it('deveria_orientar_a_cadastrar_a_credencial_e_manter_o_nome_quando_a_api_responde_409_sem_credencial', async () => {
    // Arrange
    stubApi(() => jsonResponse(409, { detail: 'Cadastre a credencial de IA antes de importar um modelo' }))
    renderRoutes(routes, '/modelos/importar')
    preencher()

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Importar' }))
    const caminho = await screen.findByRole('button', { name: 'Cadastrar credencial de IA' })

    // Assert
    expect(screen.getByLabelText(/Nome do modelo/)).toHaveValue('Modelo Fictício')
    fireEvent.click(caminho)
    expect(await screen.findByText('Tela da credencial')).toBeInTheDocument()
  })

  it('deveria_pedir_outro_nome_e_manter_os_dados_quando_a_api_responde_409_de_nome_repetido', async () => {
    // Arrange
    stubApi(() => jsonResponse(409, { detail: 'Já existe um modelo com este nome' }))
    renderRoutes(routes, '/modelos/importar')
    preencher()

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Importar' }))

    // Assert
    expect(await screen.findByText('Já existe um modelo com este nome. Escolha outro nome.')).toBeInTheDocument()
    expect(screen.getByLabelText(/Nome do modelo/)).toHaveValue('Modelo Fictício')
  })

  it('deveria_mostrar_o_motivo_quando_a_api_responde_422', async () => {
    // Arrange
    stubApi(() => jsonResponse(422, { detail: 'O PDF excede o máximo de 10 páginas' }))
    renderRoutes(routes, '/modelos/importar')
    preencher()

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Importar' }))

    // Assert
    expect(await screen.findByText('O PDF excede o máximo de 10 páginas')).toBeInTheDocument()
  })

  it('deveria_voltar_a_lista_sem_enviar_nada_quando_cancela', async () => {
    // Arrange
    const mock = stubApi(() => jsonResponse(202, {}))
    renderRoutes(routes, '/modelos/importar')

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Cancelar' }))

    // Assert
    expect(await screen.findByText('Lista de modelos')).toBeInTheDocument()
    await waitFor(() => expect(envios(mock)).toHaveLength(0))
  })
})

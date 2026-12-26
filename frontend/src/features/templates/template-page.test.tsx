import { act, fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { clearSession } from '../../shared/session/session-store'
import { renderRoutes, stubApi } from '../../test/app'
import { jsonResponse } from '../../test/http'
import { makeDetail, stubTemplateServer } from '../../test/templates'
import { TemplatePage } from './template-page'
import { IMPORT_POLL_LIMIT_MS, POLL_INTERVAL_MS } from './use-templates'

afterEach(() => {
  clearSession()
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

const routes = [
  { path: '/modelos/:id', element: <TemplatePage /> },
  { path: '/modelos', element: <p>Lista de modelos</p> },
  { path: '/modelos/importar', element: <p>Tela de importação</p> },
]

describe('Acompanhamento do modelo', () => {
  it('deveria_mostrar_carregando_quando_o_modelo_ainda_esta_sendo_buscado', () => {
    // Arrange
    stubApi(() => new Promise<Response>(() => undefined))

    // Act
    renderRoutes(routes, '/modelos/tpl-1')

    // Assert
    expect(screen.getByRole('status', { name: 'Carregando modelo' })).toBeInTheDocument()
  })

  it('deveria_avisar_que_esta_demorando_e_oferecer_continuar_quando_a_importacao_passa_do_limite', async () => {
    // Arrange
    vi.useFakeTimers({ shouldAdvanceTime: true })
    stubApi(() => jsonResponse(200, makeDetail(1, { status: 'importing', content: null })))
    renderRoutes(routes, '/modelos/tpl-1')
    await screen.findByText(/Importando o modelo/)

    // Act
    await act(async () => {
      await vi.advanceTimersByTimeAsync(IMPORT_POLL_LIMIT_MS + POLL_INTERVAL_MS)
    })

    // Assert
    expect(screen.getByText('A importação está demorando mais que o normal.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Continuar acompanhando' })).toBeInTheDocument()
  })

  it('deveria_mostrar_importando_e_passar_para_a_revisao_quando_a_extracao_termina', async () => {
    // Arrange
    vi.useFakeTimers({ shouldAdvanceTime: true })
    let chamadas = 0
    stubApi(() => {
      chamadas += 1
      return chamadas === 1
        ? jsonResponse(200, makeDetail(1, { status: 'importing', content: null }))
        : jsonResponse(200, makeDetail(1, { status: 'review' }))
    })
    renderRoutes(routes, '/modelos/tpl-1')
    expect(await screen.findByText(/Importando o modelo/)).toBeInTheDocument()

    // Act
    await act(async () => {
      await vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS + 100)
    })

    // Assert
    expect(await screen.findByRole('heading', { name: 'Revisar modelo' })).toBeInTheDocument()
  })

  it('deveria_mostrar_a_mensagem_fixa_do_codigo_e_reimportar_quando_a_importacao_falha', async () => {
    // Arrange
    const { mock } = stubTemplateServer(makeDetail(1, { status: 'failed', error_code: 'ai_invalid_key', content: null }))
    renderRoutes(routes, '/modelos/tpl-1')
    expect(await screen.findByText('O provedor recusou a chave de API.')).toBeInTheDocument()

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Reimportar' }))

    // Assert
    expect(await screen.findByText(/Importando o modelo/)).toBeInTheDocument()
    expect(mock.mock.calls.some((c) => String(c[0]).endsWith('/reimport'))).toBe(true)
  })

  it('deveria_orientar_a_enviar_de_novo_e_nao_oferecer_reimportar_quando_o_original_foi_apagado', async () => {
    // Arrange
    stubTemplateServer(makeDetail(1, { status: 'failed', error_code: 'ai_timeout', has_original: false, content: null }))
    renderRoutes(routes, '/modelos/tpl-1')

    // Act
    const enviar = await screen.findByRole('button', { name: 'Enviar de novo' })

    // Assert
    expect(screen.queryByRole('button', { name: 'Reimportar' })).toBeNull()
    fireEvent.click(enviar)
    expect(await screen.findByText('Tela de importação')).toBeInTheDocument()
  })

  it('deveria_usar_mensagem_generica_quando_o_codigo_de_erro_e_desconhecido', async () => {
    // Arrange
    stubTemplateServer(makeDetail(1, { status: 'failed', error_code: 'codigo_novo', content: null }))

    // Act
    renderRoutes(routes, '/modelos/tpl-1')

    // Assert
    expect(await screen.findByText(/Não foi possível concluir a operação com a IA/)).toBeInTheDocument()
  })

  it('deveria_mostrar_modelo_nao_encontrado_com_caminho_de_volta_quando_a_api_responde_404', async () => {
    // Arrange
    stubApi(() => jsonResponse(404, { detail: 'Modelo não encontrado' }))
    renderRoutes(routes, '/modelos/tpl-x')
    expect(await screen.findByText('Modelo não encontrado.')).toBeInTheDocument()

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Voltar à lista' }))

    // Assert
    expect(await screen.findByText('Lista de modelos')).toBeInTheDocument()
  })

  it('deveria_mostrar_erro_generico_e_tentar_de_novo_quando_a_api_falha', async () => {
    // Arrange
    let falhar = true
    stubApi(() => (falhar ? jsonResponse(500, { detail: 'x' }) : jsonResponse(200, makeDetail(1))))
    renderRoutes(routes, '/modelos/tpl-1')
    expect(await screen.findByText('Não foi possível carregar o modelo.')).toBeInTheDocument()
    falhar = false

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Tentar de novo' }))

    // Assert
    await waitFor(() => expect(screen.getByRole('heading', { name: 'Revisar modelo' })).toBeInTheDocument())
  })
})

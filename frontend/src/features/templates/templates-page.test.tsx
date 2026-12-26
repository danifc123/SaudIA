import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { clearSession } from '../../shared/session/session-store'
import { renderRoutes, stubApi } from '../../test/app'
import { jsonResponse } from '../../test/http'
import { makeTemplate } from '../../test/templates'
import { TemplatesPage } from './templates-page'

afterEach(() => {
  clearSession()
  vi.unstubAllGlobals()
})

const routes = [
  { path: '/modelos', element: <TemplatesPage /> },
  { path: '/modelos/importar', element: <p>Tela de importação</p> },
  { path: '/modelos/:id', element: <p>Tela do modelo</p> },
]

function metodos(mock: ReturnType<typeof stubApi>) {
  return mock.mock.calls.map((c) => {
    const [url, init] = c as unknown as [string, RequestInit]
    return `${init.method} ${url.split('?')[0]}`
  })
}

describe('Lista de modelos', () => {
  it('deveria_mostrar_nome_situacao_e_data_quando_ha_modelos', async () => {
    // Arrange
    stubApi(() =>
      jsonResponse(200, [
        makeTemplate(1, { status: 'confirmed' }),
        makeTemplate(2, { status: 'review' }),
        makeTemplate(3, { status: 'importing' }),
        makeTemplate(4, { status: 'failed', error_code: 'ai_invalid_key' }),
      ]),
    )

    // Act
    renderRoutes(routes, '/modelos')

    // Assert
    expect(await screen.findByText('Modelo Fictício 1')).toBeInTheDocument()
    expect(screen.getByText('Confirmado')).toBeInTheDocument()
    expect(screen.getByText('Em revisão')).toBeInTheDocument()
    expect(screen.getByText('Importando')).toBeInTheDocument()
    expect(screen.getByText('Falhou')).toBeInTheDocument()
    expect(screen.getAllByText('02/03/2026').length).toBeGreaterThan(0)
  })

  it('deveria_mostrar_carregando_quando_a_lista_ainda_nao_chegou', () => {
    // Arrange
    stubApi(() => new Promise<Response>(() => undefined))

    // Act
    renderRoutes(routes, '/modelos')

    // Assert
    expect(screen.getByRole('status', { name: 'Carregando modelos' })).toBeInTheDocument()
  })

  it('deveria_mostrar_lista_vazia_com_acao_de_importar_o_primeiro_modelo', async () => {
    // Arrange
    stubApi(() => jsonResponse(200, []))
    renderRoutes(routes, '/modelos')

    // Act
    fireEvent.click(await screen.findByRole('button', { name: 'Importar primeiro modelo' }))

    // Assert
    expect(await screen.findByText('Tela de importação')).toBeInTheDocument()
  })

  it('deveria_mostrar_erro_generico_e_tentar_de_novo_quando_a_api_falha', async () => {
    // Arrange
    let falhar = true
    stubApi(() => (falhar ? jsonResponse(500, { detail: 'Erro interno' }) : jsonResponse(200, [makeTemplate(1)])))
    renderRoutes(routes, '/modelos')
    expect(await screen.findByText('Não foi possível carregar os modelos.')).toBeInTheDocument()
    falhar = false

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Tentar de novo' }))

    // Assert
    expect(await screen.findByText('Modelo Fictício 1')).toBeInTheDocument()
  })

  it('deveria_abrir_o_modelo_quando_o_usuario_escolhe_abrir', async () => {
    // Arrange
    stubApi(() => jsonResponse(200, [makeTemplate(1)]))
    renderRoutes(routes, '/modelos')

    // Act
    fireEvent.click(await screen.findByRole('button', { name: 'Abrir Modelo Fictício 1' }))

    // Assert
    expect(await screen.findByText('Tela do modelo')).toBeInTheDocument()
  })

  it('deveria_reimportar_avisar_sem_o_nome_e_atualizar_a_lista', async () => {
    // Arrange
    const mock = stubApi((_url, init) =>
      init.method === 'POST'
        ? jsonResponse(202, { template_id: 'tpl-1', job_id: 'j', status: 'importing' })
        : jsonResponse(200, [makeTemplate(1)]),
    )
    renderRoutes(routes, '/modelos')

    // Act
    fireEvent.click(await screen.findByRole('button', { name: 'Reimportar Modelo Fictício 1' }))

    // Assert
    expect(await screen.findByText('Reimportação iniciada')).toBeInTheDocument()
    expect(screen.queryByText(/Reimportação iniciada.*Modelo Fictício/)).toBeNull()
    expect(metodos(mock)).toContain('POST /api/v1/templates/tpl-1/reimport')
  })

  it('deveria_orientar_a_enviar_de_novo_e_atualizar_a_lista_quando_a_reimportacao_responde_409_sem_original', async () => {
    // Arrange
    let listagens = 0
    const mock = stubApi((_url, init) => {
      if (init.method === 'POST') return jsonResponse(409, { detail: 'O PDF original não existe mais' })
      listagens += 1
      return jsonResponse(200, [makeTemplate(1, { has_original: listagens === 1 })])
    })
    renderRoutes(routes, '/modelos')
    const botao = await screen.findByRole('button', { name: 'Reimportar Modelo Fictício 1' })

    // Act
    fireEvent.click(botao)

    // Assert
    expect(await screen.findByText('O PDF original não existe mais. Envie o modelo de novo.')).toBeInTheDocument()
    await waitFor(() => expect(screen.queryByRole('button', { name: /^Reimportar/ })).toBeNull())
    expect(metodos(mock).filter((m) => m === 'GET /api/v1/templates')).toHaveLength(2)
  })

  it('deveria_nao_oferecer_reimportar_quando_o_original_foi_apagado_ou_esta_importando', async () => {
    // Arrange
    stubApi(() =>
      jsonResponse(200, [makeTemplate(1, { has_original: false }), makeTemplate(2, { status: 'importing' })]),
    )

    // Act
    renderRoutes(routes, '/modelos')
    await screen.findByText('Modelo Fictício 1')

    // Assert
    expect(screen.queryByRole('button', { name: /^Reimportar/ })).toBeNull()
  })

  it('deveria_avisar_o_que_sera_apagado_quando_o_usuario_pede_para_excluir', async () => {
    // Arrange
    stubApi(() => jsonResponse(200, [makeTemplate(1)]))
    renderRoutes(routes, '/modelos')
    const botao = await screen.findByRole('button', { name: 'Excluir Modelo Fictício 1' })

    // Act
    fireEvent.click(botao)

    // Assert
    const dialogo = await screen.findByRole('dialog')
    expect(within(dialogo).getByText(/estrutura e o PDF original serão apagados/)).toBeInTheDocument()
  })

  it('deveria_nao_excluir_quando_o_usuario_cancela_a_confirmacao', async () => {
    // Arrange
    const mock = stubApi(() => jsonResponse(200, [makeTemplate(1)]))
    renderRoutes(routes, '/modelos')
    fireEvent.click(await screen.findByRole('button', { name: 'Excluir Modelo Fictício 1' }))
    const dialogo = await screen.findByRole('dialog')

    // Act
    fireEvent.click(within(dialogo).getByRole('button', { name: 'Cancelar' }))

    // Assert
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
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
      return jsonResponse(200, excluido ? [] : [makeTemplate(1)])
    })
    renderRoutes(routes, '/modelos')
    fireEvent.click(await screen.findByRole('button', { name: 'Excluir Modelo Fictício 1' }))
    const dialogo = await screen.findByRole('dialog')

    // Act
    fireEvent.click(within(dialogo).getByRole('button', { name: 'Excluir' }))

    // Assert
    expect(await screen.findByText('Modelo excluído')).toBeInTheDocument()
    await waitFor(() => expect(screen.queryByText('Modelo Fictício 1')).toBeNull())
    expect(metodos(mock)).toContain('DELETE /api/v1/templates/tpl-1')
  })
})

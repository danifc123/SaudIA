import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { clearSession } from '../../shared/session/session-store'
import { renderRoutes, stubApi } from '../../test/app'
import { jsonResponse } from '../../test/http'
import { AiCredentialPage } from './ai-credential-page'

afterEach(() => {
  clearSession()
  vi.unstubAllGlobals()
})

const routes = [{ path: '/configuracoes/ia', element: <AiCredentialPage /> }]
const CHAVE = 'chave-ficticia-SEGREDO-9999'
const credencial = {
  provider: 'openai_compatible',
  model: 'modelo-ficticio',
  base_url: 'http://localhost:11434/v1',
  masked_key: '****1234',
  updated_at: '2026-01-01T00:00:00Z',
}

/** Estado simulado do servidor: guarda a credencial salva e responde às quatro rotas. */
function servidor(inicial: typeof credencial | null, teste: { ok: boolean; error?: string } = { ok: true }) {
  let atual = inicial
  return stubApi((url, init) => {
    if (url.pathname.endsWith('/test')) return jsonResponse(200, teste)
    if (init.method === 'PUT') {
      const corpo = JSON.parse(init.body as string)
      atual = { ...credencial, provider: corpo.provider, model: corpo.model, base_url: corpo.base_url }
      return jsonResponse(200, atual)
    }
    if (init.method === 'DELETE') {
      atual = null
      return new Response(null, { status: 204 })
    }
    return atual ? jsonResponse(200, atual) : jsonResponse(404, { detail: 'Credencial não encontrada' })
  })
}

function preencher(rotulo: string, valor: string) {
  fireEvent.change(screen.getByLabelText(new RegExp(rotulo)), { target: { value: valor } })
}

describe('Credencial de IA', () => {
  it('deveria_mostrar_formulario_vazio_quando_nao_ha_credencial', async () => {
    // Arrange
    servidor(null)

    // Act
    renderRoutes(routes, '/configuracoes/ia')

    // Assert
    expect(await screen.findByLabelText(/Modelo/)).toHaveValue('')
    expect(screen.queryByText(/Chave cadastrada/)).toBeNull()
    expect(screen.queryByRole('button', { name: 'Remover credencial' })).toBeNull()
  })

  it('deveria_mostrar_a_chave_mascarada_e_deixar_o_campo_da_chave_vazio_quando_ha_credencial', async () => {
    // Arrange
    servidor(credencial)

    // Act
    renderRoutes(routes, '/configuracoes/ia')

    // Assert
    expect(await screen.findByText(/\*\*\*\*1234/)).toBeInTheDocument()
    expect(screen.getByLabelText(/Chave de API/)).toHaveValue('')
    expect(screen.getByLabelText(/Modelo/)).toHaveValue('modelo-ficticio')
  })

  it('deveria_pedir_provedor_modelo_e_chave_e_nao_enviar_quando_estao_vazios', async () => {
    // Arrange
    const mock = servidor(null)
    renderRoutes(routes, '/configuracoes/ia')
    await screen.findByLabelText(/Modelo/)

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Salvar' }))

    // Assert
    expect(await screen.findByText('Informe o modelo.')).toBeInTheDocument()
    expect(screen.getByText('Informe a chave de API.')).toBeInTheDocument()
    expect(mock.mock.calls.some((c) => (c[1] as RequestInit).method === 'PUT')).toBe(false)
  })

  it('deveria_salvar_avisar_sem_a_chave_e_esvaziar_o_campo_quando_os_dados_sao_validos', async () => {
    // Arrange
    const mock = servidor(null)
    renderRoutes(routes, '/configuracoes/ia')
    await screen.findByLabelText(/Modelo/)
    preencher('Modelo', 'modelo-ficticio')
    preencher('Chave de API', CHAVE)

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Salvar' }))

    // Assert
    expect(await screen.findByText('Credencial salva')).toBeInTheDocument()
    expect(screen.queryByText(new RegExp(CHAVE))).toBeNull()
    await waitFor(() => expect(screen.getByLabelText(/Chave de API/)).toHaveValue(''))
    const put = mock.mock.calls.find((c) => (c[1] as RequestInit).method === 'PUT')
    expect(JSON.parse((put![1] as RequestInit).body as string).api_key).toBe(CHAVE)
  })

  it('deveria_mostrar_o_motivo_e_manter_os_dados_quando_a_api_responde_422', async () => {
    // Arrange
    stubApi((_url, init) =>
      init.method === 'PUT'
        ? jsonResponse(422, { detail: 'Provedor não suportado' })
        : jsonResponse(404, { detail: 'Credencial não encontrada' }),
    )
    renderRoutes(routes, '/configuracoes/ia')
    await screen.findByLabelText(/Modelo/)
    preencher('Modelo', 'modelo-ficticio')
    preencher('Chave de API', CHAVE)

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Salvar' }))

    // Assert
    expect(await screen.findByText('Provedor não suportado')).toBeInTheDocument()
    expect(screen.getByLabelText(/Modelo/)).toHaveValue('modelo-ficticio')
  })

  it('deveria_manter_a_chave_digitada_quando_o_servidor_recusa_o_salvamento', async () => {
    // Arrange
    stubApi((_url, init) =>
      init.method === 'PUT'
        ? jsonResponse(422, { detail: 'Provedor não suportado' })
        : jsonResponse(404, { detail: 'Credencial não encontrada' }),
    )
    renderRoutes(routes, '/configuracoes/ia')
    await screen.findByLabelText(/Modelo/)
    preencher('Modelo', 'modelo-ficticio')
    preencher('Chave de API', CHAVE)

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Salvar' }))

    // Assert
    expect(await screen.findByText('Provedor não suportado')).toBeInTheDocument()
    expect(screen.getByLabelText(/Chave de API/)).toHaveValue(CHAVE)
  })

  it('deveria_nao_guardar_a_chave_no_cache_de_mutacoes_quando_a_credencial_e_salva', async () => {
    // Arrange
    servidor(null)
    const { queryClient } = renderRoutes(routes, '/configuracoes/ia')
    await screen.findByLabelText(/Modelo/)
    preencher('Modelo', 'modelo-ficticio')
    preencher('Chave de API', CHAVE)

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Salvar' }))

    // Assert
    expect(await screen.findByText('Credencial salva')).toBeInTheDocument()
    await waitFor(() => expect(JSON.stringify(queryClient.getMutationCache().getAll().map((m) => m.state))).not.toContain(CHAVE))
  })

  it('deveria_limpar_o_resultado_do_teste_quando_a_credencial_e_substituida', async () => {
    // Arrange
    servidor(credencial, { ok: true })
    renderRoutes(routes, '/configuracoes/ia')
    fireEvent.click(await screen.findByRole('button', { name: 'Testar credencial' }))
    expect(await screen.findByText('A credencial funciona.')).toBeInTheDocument()
    preencher('Chave de API', CHAVE)

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Salvar' }))

    // Assert
    expect(await screen.findByText('Credencial salva')).toBeInTheDocument()
    expect(screen.queryByText('A credencial funciona.')).toBeNull()
  })

  it('deveria_mostrar_que_a_credencial_funciona_quando_o_teste_da_certo', async () => {
    // Arrange
    servidor(credencial, { ok: true })
    renderRoutes(routes, '/configuracoes/ia')
    const botao = await screen.findByRole('button', { name: 'Testar credencial' })

    // Act
    fireEvent.click(botao)

    // Assert
    expect(await screen.findByText('A credencial funciona.')).toBeInTheDocument()
  })

  it('deveria_mostrar_a_mensagem_fixa_do_codigo_quando_o_teste_falha', async () => {
    // Arrange
    servidor(credencial, { ok: false, error: 'ai_invalid_key' })
    renderRoutes(routes, '/configuracoes/ia')

    // Act
    fireEvent.click(await screen.findByRole('button', { name: 'Testar credencial' }))

    // Assert
    expect(await screen.findByText('O provedor recusou a chave de API.')).toBeInTheDocument()
  })

  it('deveria_remover_e_voltar_ao_formulario_vazio_quando_o_usuario_confirma_a_remocao', async () => {
    // Arrange
    servidor(credencial)
    renderRoutes(routes, '/configuracoes/ia')
    fireEvent.click(await screen.findByRole('button', { name: 'Remover credencial' }))
    const dialogo = await screen.findByRole('dialog')

    // Act
    fireEvent.click(within(dialogo).getByRole('button', { name: 'Remover' }))

    // Assert
    expect(await screen.findByText('Credencial removida')).toBeInTheDocument()
    await waitFor(() => expect(screen.getByLabelText(/Modelo/)).toHaveValue(''))
    expect(screen.queryByRole('button', { name: 'Remover credencial' })).toBeNull()
  })

  it('deveria_nao_enviar_remocao_quando_o_usuario_cancela_a_confirmacao', async () => {
    // Arrange
    const mock = servidor(credencial)
    renderRoutes(routes, '/configuracoes/ia')
    fireEvent.click(await screen.findByRole('button', { name: 'Remover credencial' }))
    const dialogo = await screen.findByRole('dialog')

    // Act
    fireEvent.click(within(dialogo).getByRole('button', { name: 'Cancelar' }))

    // Assert
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(mock.mock.calls.some((c) => (c[1] as RequestInit).method === 'DELETE')).toBe(false)
  })
})

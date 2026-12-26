import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { clearSession } from '../../shared/session/session-store'
import { renderRoutes, stubApi } from '../../test/app'
import { jsonResponse } from '../../test/http'
import { makeContent, makeDetail, stubTemplateServer } from '../../test/templates'
import { REVOKE_DELAY_MS } from './open-original'
import { TemplatePage } from './template-page'

afterEach(() => {
  clearSession()
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

const routes = [
  { path: '/modelos/:id', element: <TemplatePage /> },
  { path: '/modelos', element: <p>Lista de modelos</p> },
]

function patches(mock: ReturnType<typeof stubTemplateServer>['mock']) {
  return mock.mock.calls
    .filter((c) => (c[1] as RequestInit).method === 'PATCH')
    .map((c) => JSON.parse((c[1] as RequestInit).body as string))
}

async function abrir(detail = makeDetail(1)) {
  const server = stubTemplateServer(detail)
  renderRoutes(routes, '/modelos/tpl-1')
  await screen.findByRole('heading', { name: 'Revisar modelo' })
  return server
}

describe('Revisão dos campos', () => {
  it('deveria_listar_os_campos_com_rotulo_tipo_e_se_sao_fixos_ou_variaveis', async () => {
    // Arrange
    const detalhe = makeDetail(1)

    // Act
    await abrir(detalhe)

    // Assert
    expect(screen.getByText('Tipo do laudo')).toBeInTheDocument()
    expect(screen.getByRole('switch', { name: 'Variável: Tipo do laudo' })).not.toBeChecked()
    expect(screen.getByRole('switch', { name: 'Variável: Nome do paciente' })).toBeChecked()
    expect(screen.getByLabelText('Valor: Tipo do laudo')).toHaveValue('avaliação')
    expect(screen.getByLabelText('Instrução para a IA: Nome do paciente')).toHaveValue('Nome completo do paciente')
  })

  it('deveria_tornar_o_campo_variavel_e_enviar_a_estrutura_inteira_sem_o_valor_fixo', async () => {
    // Arrange
    const { mock } = await abrir()
    fireEvent.click(screen.getByRole('switch', { name: 'Variável: Tipo do laudo' }))
    fireEvent.change(screen.getByLabelText('Instrução para a IA: Tipo do laudo'), { target: { value: 'Tipo do laudo' } })

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Salvar alterações' }))

    // Assert
    await waitFor(() => expect(patches(mock)).toHaveLength(1))
    const { content } = patches(mock)[0]
    const campo = content.fields.find((f: { id: string }) => f.id === 'tipo')
    expect(campo).toMatchObject({ kind: 'variable', instruction: 'Tipo do laudo' })
    expect(campo).not.toHaveProperty('value')
    expect(content.blocks).toEqual(makeContent().blocks)
    expect(content.styles).toEqual(makeContent().styles)
    expect(content.page).toEqual(makeContent().page)
  })

  it('deveria_tornar_o_campo_fixo_com_o_valor_informado', async () => {
    // Arrange
    const { mock } = await abrir()
    fireEvent.click(screen.getByRole('switch', { name: 'Variável: Nome do paciente' }))
    fireEvent.change(screen.getByLabelText('Valor: Nome do paciente'), { target: { value: 'Valor Fictício' } })

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Salvar alterações' }))

    // Assert
    await waitFor(() => expect(patches(mock)).toHaveLength(1))
    const campo = patches(mock)[0].content.fields.find((f: { id: string }) => f.id === 'nome')
    expect(campo).toMatchObject({ kind: 'fixed', value: 'Valor Fictício' })
    expect(campo).not.toHaveProperty('instruction')
  })

  it('deveria_mostrar_o_erro_no_campo_e_nao_enviar_quando_falta_valor_ou_instrucao', async () => {
    // Arrange
    const { mock } = await abrir()
    fireEvent.click(screen.getByRole('switch', { name: 'Variável: Tipo do laudo' }))

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Salvar alterações' }))

    // Assert
    expect(await screen.findByText('Informe a instrução para a IA preencher o campo.')).toBeInTheDocument()
    expect(patches(mock)).toHaveLength(0)
  })
})

describe('Revisão do texto dos blocos', () => {
  it('deveria_destacar_os_marcadores_e_editar_so_o_texto_de_titulo_e_texto', async () => {
    // Arrange
    const detalhe = makeDetail(1)

    // Act
    await abrir(detalhe)

    // Assert
    expect(screen.getByLabelText('Texto do bloco 2')).toHaveValue('Paciente: {{nome}}. Clínica {{clinica}}.')
    expect(screen.getAllByText('{{nome}}', { selector: 'mark' }).length).toBeGreaterThan(0)
    expect(screen.queryByLabelText('Texto do bloco 3')).toBeNull()
    expect(screen.getByText('Tabela com 2 colunas e 2 linhas')).toBeInTheDocument()
    expect(screen.getByText('Imagem (logo)')).toBeInTheDocument()
  })

  it('deveria_enviar_o_novo_texto_com_o_marcador_preservado_quando_o_usuario_edita_um_bloco', async () => {
    // Arrange
    const { mock } = await abrir()
    fireEvent.change(screen.getByLabelText('Texto do bloco 2'), { target: { value: 'Nome: {{nome}}.' } })

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Salvar alterações' }))

    // Assert
    await waitFor(() => expect(patches(mock)).toHaveLength(1))
    expect(patches(mock)[0].content.blocks[1].text).toBe('Nome: {{nome}}.')
    expect(patches(mock)[0].content.blocks[2]).toEqual(makeContent().blocks[2])
  })

  it('deveria_mostrar_o_motivo_e_manter_o_digitado_quando_a_api_responde_422', async () => {
    // Arrange
    stubTemplateServer(makeDetail(1), {
      patchResponse: () => jsonResponse(422, { detail: 'O campo ‘nome’ é citado mas não existe' }),
    })
    renderRoutes(routes, '/modelos/tpl-1')
    await screen.findByRole('heading', { name: 'Revisar modelo' })
    fireEvent.change(screen.getByLabelText('Texto do bloco 2'), { target: { value: 'Digitado {{inexistente}}' } })

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Salvar alterações' }))

    // Assert
    expect(await screen.findByText('O campo ‘nome’ é citado mas não existe')).toBeInTheDocument()
    expect(screen.getByLabelText('Texto do bloco 2')).toHaveValue('Digitado {{inexistente}}')
  })

  it('deveria_salvar_o_novo_nome_junto_com_a_estrutura_quando_o_nome_muda', async () => {
    // Arrange
    const { mock } = await abrir()
    fireEvent.change(screen.getByLabelText(/Nome do modelo/), { target: { value: 'Outro Nome Fictício' } })

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Salvar alterações' }))

    // Assert
    await waitFor(() => expect(patches(mock)).toHaveLength(1))
    expect(patches(mock)[0].name).toBe('Outro Nome Fictício')
  })
})

describe('Dados atualizados no servidor', () => {
  it('deveria_mostrar_a_versao_nova_do_modelo_quando_a_consulta_traz_outra_edicao', async () => {
    // Arrange
    let atual = makeDetail(1)
    stubApi(() => jsonResponse(200, atual))
    const { queryClient } = renderRoutes(routes, '/modelos/tpl-1')
    await screen.findByRole('heading', { name: 'Revisar modelo' })
    fireEvent.change(screen.getByLabelText('Texto do bloco 2'), { target: { value: 'Rascunho antigo' } })
    const outraEdicao = makeContent()
    outraEdicao.blocks = outraEdicao.blocks.map((b) => (b.id === 'b2' ? { ...b, text: 'Texto vindo de outra aba {{nome}}' } : b))
    atual = makeDetail(1, { content: outraEdicao, updated_at: '2026-03-09T10:00:00Z' })

    // Act
    await queryClient.invalidateQueries({ queryKey: ['templates'] })

    // Assert
    await waitFor(() => expect(screen.getByLabelText('Texto do bloco 2')).toHaveValue('Texto vindo de outra aba {{nome}}'))
    expect(screen.getByRole('button', { name: 'Salvar alterações' })).toBeDisabled()
  })
})

describe('Estado após salvar', () => {
  it('deveria_liberar_a_confirmacao_depois_de_salvar_quando_o_servidor_devolve_nulos_nos_campos', async () => {
    // Arrange
    await abrir()
    fireEvent.click(screen.getByRole('switch', { name: 'Variável: Tipo do laudo' }))
    fireEvent.change(screen.getByLabelText('Instrução para a IA: Tipo do laudo'), { target: { value: 'Tipo do laudo' } })

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Salvar alterações' }))

    // Assert
    expect(await screen.findByText('Modelo salvo')).toBeInTheDocument()
    await waitFor(() => expect(screen.getByRole('button', { name: 'Confirmar modelo' })).toBeEnabled())
    expect(screen.getByRole('button', { name: 'Salvar alterações' })).toBeDisabled()
  })
})

describe('Confirmação e modelo confirmado', () => {
  it('deveria_confirmar_o_modelo_avisar_sem_o_nome_e_mostrar_a_data', async () => {
    // Arrange
    const { mock } = await abrir()

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Confirmar modelo' }))

    // Assert
    expect(await screen.findByText('Modelo confirmado')).toBeInTheDocument()
    expect(await screen.findByText(/Confirmado em 05\/03\/2026/)).toBeInTheDocument()
    expect(mock.mock.calls.some((c) => String(c[0]).endsWith('/confirm'))).toBe(true)
  })

  it('deveria_pedir_para_salvar_antes_de_confirmar_quando_ha_alteracao_nao_salva', async () => {
    // Arrange
    await abrir()

    // Act
    fireEvent.change(screen.getByLabelText('Texto do bloco 2'), { target: { value: 'Mudou' } })

    // Assert
    expect(screen.getByRole('button', { name: 'Confirmar modelo' })).toBeDisabled()
  })

  it('deveria_avisar_que_volta_para_revisao_sem_enviar_nada_quando_salva_edicao_de_modelo_confirmado', async () => {
    // Arrange
    const { mock } = await abrir(makeDetail(1, { status: 'confirmed', confirmed_at: '2026-03-05T10:00:00Z' }))
    fireEvent.change(screen.getByLabelText('Texto do bloco 2'), { target: { value: 'Mudou {{nome}}' } })

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Salvar alterações' }))

    // Assert
    const dialogo = await screen.findByRole('dialog')
    expect(within(dialogo).getByText(/voltará para revisão e precisará ser confirmado de novo/)).toBeInTheDocument()
    expect(patches(mock)).toHaveLength(0)
  })

  it('deveria_salvar_e_voltar_para_revisao_quando_o_usuario_aceita_o_aviso_do_modelo_confirmado', async () => {
    // Arrange
    const { mock } = await abrir(makeDetail(1, { status: 'confirmed', confirmed_at: '2026-03-05T10:00:00Z' }))
    fireEvent.change(screen.getByLabelText('Texto do bloco 2'), { target: { value: 'Mudou {{nome}}' } })
    fireEvent.click(screen.getByRole('button', { name: 'Salvar alterações' }))
    const dialogo = await screen.findByRole('dialog')

    // Act
    fireEvent.click(within(dialogo).getByRole('button', { name: 'Salvar e voltar para revisão' }))

    // Assert
    await waitFor(() => expect(patches(mock)).toHaveLength(1))
    expect(await screen.findByRole('button', { name: 'Confirmar modelo' })).toBeInTheDocument()
  })

  it('deveria_nao_enviar_nada_quando_cancela_o_aviso_de_modelo_confirmado', async () => {
    // Arrange
    const { mock } = await abrir(makeDetail(1, { status: 'confirmed', confirmed_at: '2026-03-05T10:00:00Z' }))
    fireEvent.change(screen.getByLabelText('Texto do bloco 2'), { target: { value: 'Mudou' } })
    fireEvent.click(screen.getByRole('button', { name: 'Salvar alterações' }))
    const dialogo = await screen.findByRole('dialog')

    // Act
    fireEvent.click(within(dialogo).getByRole('button', { name: 'Cancelar' }))

    // Assert
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(patches(mock)).toHaveLength(0)
  })
})

describe('PDF original e exclusão', () => {
  it('deveria_abrir_o_original_em_memoria_e_revogar_a_url_temporaria', async () => {
    // Arrange
    const criar = vi.fn(() => 'blob:ficticio')
    const revogar = vi.fn()
    vi.stubGlobal('URL', Object.assign(URL, { createObjectURL: criar, revokeObjectURL: revogar }))
    const abrirJanela = vi.fn()
    vi.stubGlobal('open', abrirJanela)
    await abrir()
    vi.useFakeTimers({ shouldAdvanceTime: true })

    // Act
    fireEvent.click(screen.getByRole('button', { name: 'Ver original' }))
    await waitFor(() => expect(abrirJanela).toHaveBeenCalledWith('blob:ficticio', '_blank', 'noopener'))
    expect(revogar).not.toHaveBeenCalled()
    await vi.advanceTimersByTimeAsync(REVOKE_DELAY_MS)

    // Assert
    expect(revogar).toHaveBeenCalledWith('blob:ficticio')
    expect(JSON.stringify({ ...localStorage }) + JSON.stringify({ ...sessionStorage })).not.toContain('blob:')
  })

  it('deveria_esconder_ver_original_quando_o_original_foi_apagado', async () => {
    // Arrange
    const semOriginal = makeDetail(1, { has_original: false })

    // Act
    await abrir(semOriginal)

    // Assert
    expect(screen.queryByRole('button', { name: 'Ver original' })).toBeNull()
    expect(screen.queryByRole('button', { name: 'Apagar PDF original' })).toBeNull()
  })

  it('deveria_apagar_o_original_depois_de_confirmar_e_manter_o_modelo', async () => {
    // Arrange
    const { mock } = await abrir()
    fireEvent.click(screen.getByRole('button', { name: 'Apagar PDF original' }))
    const dialogo = await screen.findByRole('dialog')

    // Act
    fireEvent.click(within(dialogo).getByRole('button', { name: 'Apagar' }))

    // Assert
    expect(await screen.findByText('PDF original apagado')).toBeInTheDocument()
    expect(mock.mock.calls.some((c) => String(c[0]).endsWith('/original') && (c[1] as RequestInit).method === 'DELETE')).toBe(true)
    await waitFor(() => expect(screen.queryByRole('button', { name: 'Ver original' })).toBeNull())
    expect(screen.getByRole('heading', { name: 'Revisar modelo' })).toBeInTheDocument()
  })

  it('deveria_excluir_o_modelo_depois_de_confirmar_e_voltar_a_lista_sem_consultar_de_novo', async () => {
    // Arrange
    const { mock } = await abrir()
    fireEvent.click(screen.getByRole('button', { name: 'Excluir modelo' }))
    const dialogo = await screen.findByRole('dialog')

    // Act
    fireEvent.click(within(dialogo).getByRole('button', { name: 'Excluir' }))

    // Assert
    expect(await screen.findByText('Lista de modelos')).toBeInTheDocument()
    const chamadas = mock.mock.calls.map((c) => `${(c[1] as RequestInit).method} ${String(c[0])}`)
    const apos = chamadas.slice(chamadas.findIndex((m) => m === 'DELETE /api/v1/templates/tpl-1') + 1)
    expect(apos.some((m) => m === 'GET /api/v1/templates/tpl-1')).toBe(false)
  })

  it('deveria_nao_excluir_quando_cancela_a_confirmacao', async () => {
    // Arrange
    const { mock } = await abrir()
    fireEvent.click(screen.getByRole('button', { name: 'Excluir modelo' }))
    const dialogo = await screen.findByRole('dialog')

    // Act
    fireEvent.click(within(dialogo).getByRole('button', { name: 'Cancelar' }))

    // Assert
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull())
    expect(mock.mock.calls.some((c) => (c[1] as RequestInit).method === 'DELETE')).toBe(false)
  })
})

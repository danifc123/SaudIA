import type { TemplateContent, TemplateDetail, TemplateSummary } from '../features/templates/api'
import { stubApi } from './app'
import { jsonResponse } from './http'

/** Modelo fictício para listagem; nenhum dado real. */
export function makeTemplate(n: number, overrides: Partial<TemplateSummary> = {}): TemplateSummary {
  return {
    id: `tpl-${n}`,
    name: `Modelo Fictício ${n}`,
    status: 'review',
    page_count: 1,
    error_code: null,
    confirmed_at: null,
    created_at: '2026-03-01T10:00:00Z',
    updated_at: '2026-03-02T10:00:00Z',
    has_original: true,
    ...overrides,
  }
}

/** Estrutura fictícia rica (tabela, linha, imagem, estilos) para provar que a revisão preserva o que não edita. */
export function makeContent(): TemplateContent {
  return {
    schema_version: 2,
    page: { size: 'A4', orientation: 'portrait', margins_mm: { top: 20, right: 20, bottom: 20, left: 20 }, header: [], footer: [], header_pages: 'all' },
    styles: { fonts: { corpo: { family: 'Arial', size_pt: 11, bold: false, italic: false, color: '#000000' } }, colors: { marca: '#336699' } },
    blocks: [
      { id: 'b1', type: 'heading', level: 1, text: 'Laudo de {{tipo}}', align: 'center' },
      { id: 'b2', type: 'text', text: 'Paciente: {{nome}}. Clínica {{clinica}}.', font: 'corpo' },
      { id: 'b3', type: 'table', columns: ['Item', 'Resultado'], rows: [['A', 'B'], ['C', 'D']], column_weights: [1, 2] },
      { id: 'b4', type: 'image', role: 'logo', width_mm: 30, height_mm: 20, asset_id: null },
      { id: 'b5', type: 'divider', thickness_pt: 1 },
      { id: 'b6', type: 'row', cells: [{ weight: 1, valign: 'top', blocks: [{ id: 'b6a', type: 'text', text: 'Esquerda' }] }, { weight: 1, valign: 'top', blocks: [{ id: 'b6b', type: 'text', text: 'Direita' }] }] },
    ],
    fields: [
      { id: 'tipo', label: 'Tipo do laudo', kind: 'fixed', data_type: 'text', value: 'avaliação' },
      { id: 'nome', label: 'Nome do paciente', kind: 'variable', data_type: 'text', instruction: 'Nome completo do paciente' },
      { id: 'clinica', label: 'Clínica', kind: 'fixed', data_type: 'text', value: 'Clínica Fictícia' },
    ],
  }
}

/** Detalhe fictício (com estrutura). */
export function makeDetail(n: number, overrides: Partial<TemplateDetail> = {}): TemplateDetail {
  return { ...makeTemplate(n), content: makeContent(), ...overrides }
}

/** Servidor simulado de um único modelo: guarda o estado e responde às rotas da tela do modelo. */
export function stubTemplateServer(initial: TemplateDetail, options: { patchResponse?: () => Response } = {}) {
  let atual = initial
  const mock = stubApi((url, init) => {
    const caminho = url.pathname
    if (caminho.endsWith('/original')) {
      if (init.method === 'DELETE') {
        atual = { ...atual, has_original: false }
        return new Response(null, { status: 204 })
      }
      return new Response('%PDF-ficticio', { status: 200, headers: { 'Content-Type': 'application/pdf' } })
    }
    if (caminho.endsWith('/confirm')) {
      atual = { ...atual, status: 'confirmed', confirmed_at: '2026-03-05T10:00:00Z' }
      return jsonResponse(200, atual)
    }
    if (caminho.endsWith('/reimport')) {
      atual = { ...atual, status: 'importing', content: null, error_code: null }
      return jsonResponse(202, { template_id: atual.id, job_id: 'j', status: 'importing' })
    }
    if (init.method === 'PATCH') {
      if (options.patchResponse) return options.patchResponse()
      const corpo = JSON.parse(init.body as string)
      atual = {
        ...atual,
        ...(corpo.name ? { name: corpo.name } : {}),
        ...(corpo.content ? { content: comoServidor(corpo.content), status: 'review' as const, confirmed_at: null } : {}),
      }
      return jsonResponse(200, atual)
    }
    if (init.method === 'DELETE') return new Response(null, { status: 204 })
    return jsonResponse(200, atual)
  })
  return { mock, current: () => atual }
}

/** O servidor devolve `value`/`instruction` como null nos campos em que não se aplicam. */
function comoServidor(content: TemplateContent): TemplateContent {
  return {
    ...content,
    fields: content.fields.map((field) => ({ instruction: null, value: null, ...field })),
  } as TemplateContent
}

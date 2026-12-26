import { afterEach, describe, expect, it, vi } from 'vitest'

import { clearSession } from '../../shared/session/session-store'
import { jsonResponse, mockFetch } from '../../test/http'
import { makeContent, makeDetail, makeTemplate } from '../../test/templates'
import {
  confirmTemplate,
  deleteOriginal,
  deleteTemplate,
  downloadOriginal,
  getTemplate,
  importTemplate,
  listTemplates,
  reimportTemplate,
  updateTemplate,
} from './api'

afterEach(() => {
  clearSession()
  vi.unstubAllGlobals()
})

function lastCall(fetchMock: ReturnType<typeof mockFetch>) {
  const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit]
  return { url, init }
}

describe('API de modelos', () => {
  it('deveria_listar_os_modelos_quando_o_profissional_tem_modelos', async () => {
    // Arrange
    const fetchMock = mockFetch(jsonResponse(200, [makeTemplate(1)]))

    // Act
    const lista = await listTemplates()

    // Assert
    const { url, init } = lastCall(fetchMock)
    expect(url.startsWith('/api/v1/templates')).toBe(true)
    expect(init.method).toBe('GET')
    expect(lista).toEqual([makeTemplate(1)])
  })

  it('deveria_consultar_um_modelo_pelo_identificador', async () => {
    // Arrange
    const fetchMock = mockFetch(jsonResponse(200, makeDetail(1)))

    // Act
    const modelo = await getTemplate('tpl-1')

    // Assert
    expect(lastCall(fetchMock).url).toBe('/api/v1/templates/tpl-1')
    expect(modelo.content).toEqual(makeContent())
  })

  it('deveria_importar_com_formdata_contendo_nome_arquivo_e_declaracao', async () => {
    // Arrange
    const fetchMock = mockFetch(jsonResponse(202, { template_id: 'tpl-9', job_id: 'j1', status: 'importing' }))
    const arquivo = new File(['%PDF-ficticio'], 'modelo.pdf', { type: 'application/pdf' })

    // Act
    const aceito = await importTemplate({ name: 'Modelo Fictício', file: arquivo, declaration: true })

    // Assert
    const { url, init } = lastCall(fetchMock)
    const corpo = init.body as FormData
    expect(url).toBe('/api/v1/templates')
    expect(init.method).toBe('POST')
    expect(corpo.get('name')).toBe('Modelo Fictício')
    expect(corpo.get('declaration')).toBe('true')
    expect((corpo.get('file') as File).name).toBe('modelo.pdf')
    expect(aceito.template_id).toBe('tpl-9')
  })

  it('deveria_enviar_a_estrutura_inteira_por_patch_quando_edita', async () => {
    // Arrange
    const fetchMock = mockFetch(jsonResponse(200, makeDetail(1)))

    // Act
    await updateTemplate('tpl-1', { content: makeContent() })

    // Assert
    const { url, init } = lastCall(fetchMock)
    expect(url).toBe('/api/v1/templates/tpl-1')
    expect(init.method).toBe('PATCH')
    expect(JSON.parse(init.body as string)).toEqual({ content: makeContent() })
  })

  it('deveria_confirmar_reimportar_e_apagar_pelos_caminhos_certos', async () => {
    // Arrange
    const fetchMock = mockFetch(
      jsonResponse(200, makeDetail(1)),
      jsonResponse(202, { template_id: 'tpl-1', job_id: 'j', status: 'importing' }),
      new Response(null, { status: 204 }),
      new Response(null, { status: 204 }),
    )

    // Act
    await confirmTemplate('tpl-1')
    await reimportTemplate('tpl-1')
    await deleteOriginal('tpl-1')
    await deleteTemplate('tpl-1')

    // Assert
    const chamadas = fetchMock.mock.calls.map((c) => {
      const [url, init] = c as unknown as [string, RequestInit]
      return `${init.method} ${url}`
    })
    expect(chamadas).toEqual([
      'POST /api/v1/templates/tpl-1/confirm',
      'POST /api/v1/templates/tpl-1/reimport',
      'DELETE /api/v1/templates/tpl-1/original',
      'DELETE /api/v1/templates/tpl-1',
    ])
  })

  it('deveria_devolver_um_blob_quando_baixar_o_original', async () => {
    // Arrange
    mockFetch(new Response('pdf-ficticio', { status: 200 }))

    // Act
    const arquivo = await downloadOriginal('tpl-1')

    // Assert
    expect(await arquivo.text()).toBe('pdf-ficticio')
  })
})

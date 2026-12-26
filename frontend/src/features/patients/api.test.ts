import { afterEach, describe, expect, it, vi } from 'vitest'

import { ApiError } from '../../shared/api/api-error'
import { clearSession } from '../../shared/session/session-store'
import { jsonResponse, mockFetch } from '../../test/http'
import {
  archivePatient,
  createPatient,
  deletePatient,
  getPatient,
  listPatients,
  unarchivePatient,
  updatePatient,
} from './api'

afterEach(() => {
  clearSession()
  vi.unstubAllGlobals()
})

const paciente = {
  id: 'id-ficticio-1',
  name: 'Maria Fictícia',
  identification_number: null,
  birth_date: null,
  archived_at: null,
}

function lastCall(fetchMock: ReturnType<typeof mockFetch>) {
  const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit]
  return { url, init }
}

describe('API de pacientes', () => {
  it('deveria_listar_com_busca_limite_e_deslocamento_quando_informados', async () => {
    // Arrange
    const fetchMock = mockFetch(jsonResponse(200, [paciente]))

    // Act
    const lista = await listPatients({ query: 'mar', includeArchived: true, limit: 51, offset: 50 })

    // Assert
    const { url, init } = lastCall(fetchMock)
    expect(init.method).toBe('GET')
    expect(url.startsWith('/api/v1/patients?')).toBe(true)
    const params = new URLSearchParams(url.split('?')[1])
    expect(Object.fromEntries(params)).toEqual({ q: 'mar', include_archived: 'true', limit: '51', offset: '50' })
    expect(lista).toEqual([paciente])
  })

  it('deveria_omitir_a_busca_quando_ela_esta_vazia', async () => {
    // Arrange
    const fetchMock = mockFetch(jsonResponse(200, []))

    // Act
    await listPatients({ query: '  ', includeArchived: false, limit: 51, offset: 0 })

    // Assert
    const params = new URLSearchParams(lastCall(fetchMock).url.split('?')[1])
    expect(params.has('q')).toBe(false)
    expect(params.get('include_archived')).toBe('false')
  })

  it('deveria_consultar_um_paciente_pelo_identificador', async () => {
    // Arrange
    const fetchMock = mockFetch(jsonResponse(200, paciente))

    // Act
    const resultado = await getPatient('id-ficticio-1')

    // Assert
    expect(lastCall(fetchMock).url).toBe('/api/v1/patients/id-ficticio-1')
    expect(resultado).toEqual(paciente)
  })

  it('deveria_criar_paciente_enviando_os_campos_do_cadastro', async () => {
    // Arrange
    const fetchMock = mockFetch(jsonResponse(201, paciente))

    // Act
    await createPatient({ name: 'Maria Fictícia', identification_number: '0123', birth_date: '2015-03-09' })

    // Assert
    const { url, init } = lastCall(fetchMock)
    expect(url).toBe('/api/v1/patients')
    expect(init.method).toBe('POST')
    expect(JSON.parse(init.body as string)).toEqual({
      name: 'Maria Fictícia',
      identification_number: '0123',
      birth_date: '2015-03-09',
    })
  })

  it('deveria_editar_paciente_por_patch_com_os_campos_enviados', async () => {
    // Arrange
    const fetchMock = mockFetch(jsonResponse(200, paciente))

    // Act
    await updatePatient('id-ficticio-1', { name: 'Maria Ficticia', birth_date: null })

    // Assert
    const { url, init } = lastCall(fetchMock)
    expect(url).toBe('/api/v1/patients/id-ficticio-1')
    expect(init.method).toBe('PATCH')
    expect(JSON.parse(init.body as string)).toEqual({ name: 'Maria Ficticia', birth_date: null })
  })

  it('deveria_arquivar_e_desarquivar_pelos_endpoints_proprios', async () => {
    // Arrange
    const fetchMock = mockFetch(jsonResponse(200, paciente), jsonResponse(200, paciente))

    // Act
    await archivePatient('id-ficticio-1')
    await unarchivePatient('id-ficticio-1')

    // Assert
    const urls = fetchMock.mock.calls.map((call) => (call as unknown as [string, RequestInit])[0])
    expect(urls).toEqual(['/api/v1/patients/id-ficticio-1/archive', '/api/v1/patients/id-ficticio-1/unarchive'])
  })

  it('deveria_excluir_paciente_por_delete_sem_corpo', async () => {
    // Arrange
    const fetchMock = mockFetch(new Response(null, { status: 204 }))

    // Act
    const resultado = await deletePatient('id-ficticio-1')

    // Assert
    const { url, init } = lastCall(fetchMock)
    expect(url).toBe('/api/v1/patients/id-ficticio-1')
    expect(init.method).toBe('DELETE')
    expect(resultado).toBeUndefined()
  })

  it('deveria_lancar_api_error_com_status_e_motivo_quando_a_api_recusa', async () => {
    // Arrange
    mockFetch(jsonResponse(409, { detail: 'Já existe um paciente com este nome e número de identificação' }))

    // Act
    const erro = await createPatient({ name: 'Maria Fictícia' }).catch((e: unknown) => e)

    // Assert
    expect(erro).toBeInstanceOf(ApiError)
    expect((erro as ApiError).status).toBe(409)
  })
})

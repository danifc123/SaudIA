import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { clearSession } from '../../shared/session/session-store'
import { jsonResponse, mockFetch } from '../../test/http'
import type { Patient } from './api'
import { PAGE_SIZE, useArchivePatient, useCreatePatient, useDeletePatient, usePatientList } from './use-patients'

afterEach(() => {
  clearSession()
  vi.unstubAllGlobals()
})

function makePatient(n: number, archived = false): Patient {
  return {
    id: `id-${n}`,
    name: `Paciente Fictício ${n}`,
    identification_number: null,
    birth_date: null,
    archived_at: archived ? '2026-01-01T00:00:00Z' : null,
  }
}

function setup() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  )
  return { client, wrapper }
}

function urlOf(fetchMock: ReturnType<typeof mockFetch>, index = 0) {
  return (fetchMock.mock.calls[index] as unknown as [string])[0]
}

describe('Lista de pacientes', () => {
  it('deveria_exibir_50_e_marcar_proxima_pagina_quando_a_api_devolve_51', async () => {
    // Arrange
    const raw = Array.from({ length: PAGE_SIZE + 1 }, (_, i) => makePatient(i))
    const fetchMock = mockFetch(jsonResponse(200, raw))
    const { wrapper } = setup()

    // Act
    const { result } = renderHook(() => usePatientList({ query: '', view: 'active', page: 1 }), { wrapper })
    await waitFor(() => expect(result.current.isSuccess).toBe(true))

    // Assert
    expect(result.current.patients).toHaveLength(PAGE_SIZE)
    expect(result.current.hasNext).toBe(true)
    const params = new URLSearchParams(urlOf(fetchMock).split('?')[1])
    expect(params.get('limit')).toBe('51')
    expect(params.get('offset')).toBe('0')
  })

  it('deveria_nao_marcar_proxima_pagina_quando_a_api_devolve_50_ou_menos', async () => {
    // Arrange
    mockFetch(jsonResponse(200, Array.from({ length: PAGE_SIZE }, (_, i) => makePatient(i))))
    const { wrapper } = setup()

    // Act
    const { result } = renderHook(() => usePatientList({ query: '', view: 'active', page: 1 }), { wrapper })
    await waitFor(() => expect(result.current.isSuccess).toBe(true))

    // Assert
    expect(result.current.hasNext).toBe(false)
  })

  it('deveria_calcular_o_deslocamento_pela_pagina_e_pedir_so_ativos_na_visao_ativos', async () => {
    // Arrange
    const fetchMock = mockFetch(jsonResponse(200, []))
    const { wrapper } = setup()

    // Act
    const { result } = renderHook(() => usePatientList({ query: 'mar', view: 'active', page: 3 }), { wrapper })
    await waitFor(() => expect(result.current.isSuccess).toBe(true))

    // Assert
    const params = new URLSearchParams(urlOf(fetchMock).split('?')[1])
    expect(params.get('offset')).toBe('100')
    expect(params.get('q')).toBe('mar')
    expect(params.get('include_archived')).toBe('false')
  })

  it('deveria_exibir_somente_arquivados_quando_a_visao_e_arquivados', async () => {
    // Arrange
    mockFetch(jsonResponse(200, [makePatient(1), makePatient(2, true), makePatient(3, true)]))
    const { wrapper } = setup()

    // Act
    const { result } = renderHook(() => usePatientList({ query: '', view: 'archived', page: 1 }), { wrapper })
    await waitFor(() => expect(result.current.isSuccess).toBe(true))

    // Assert
    expect(result.current.patients.map((p) => p.id)).toEqual(['id-2', 'id-3'])
  })
})

describe('Mutações de paciente', () => {
  it('deveria_invalidar_as_consultas_de_pacientes_quando_cadastra_com_sucesso', async () => {
    // Arrange
    mockFetch(jsonResponse(201, makePatient(1)))
    const { client, wrapper } = setup()
    const invalidate = vi.spyOn(client, 'invalidateQueries')
    const { result } = renderHook(() => useCreatePatient(), { wrapper })

    // Act
    await act(() => result.current.mutateAsync({ name: 'Paciente Fictício 1' }))

    // Assert
    expect(invalidate).toHaveBeenCalledWith({ queryKey: ['patients'] })
  })

  it('deveria_invalidar_as_consultas_de_pacientes_quando_arquiva_e_quando_exclui', async () => {
    // Arrange
    mockFetch(jsonResponse(200, makePatient(1, true)), new Response(null, { status: 204 }))
    const { client, wrapper } = setup()
    const invalidate = vi.spyOn(client, 'invalidateQueries')
    const arquivar = renderHook(() => useArchivePatient(), { wrapper })
    const excluir = renderHook(() => useDeletePatient(), { wrapper })

    // Act
    await act(() => arquivar.result.current.mutateAsync('id-1'))
    await act(() => excluir.result.current.mutateAsync('id-1'))

    // Assert
    expect(invalidate).toHaveBeenCalledTimes(2)
  })
})

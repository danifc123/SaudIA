import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { clearSession } from '../../shared/session/session-store'
import { jsonResponse, mockFetch } from '../../test/http'
import { makeDetail, makeTemplate } from '../../test/templates'
import { IMPORT_POLL_LIMIT_MS, POLL_INTERVAL_MS, pollingInterval, useTemplate, useTemplateList } from './use-templates'

afterEach(() => {
  clearSession()
  vi.useRealTimers()
  vi.unstubAllGlobals()
})

function setup() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>{children}</QueryClientProvider>
  )
  return { wrapper }
}

describe('Intervalo de acompanhamento', () => {
  it('deveria_consultar_de_tempos_em_tempos_somente_quando_algum_modelo_esta_importando', () => {
    // Arrange
    const importando = [makeTemplate(1, { status: 'importing' }), makeTemplate(2)]
    const parados = [makeTemplate(1), makeTemplate(2, { status: 'failed' })]

    // Act
    const comImportacao = pollingInterval(importando)
    const semImportacao = pollingInterval(parados)

    // Assert
    expect(comImportacao).toBe(POLL_INTERVAL_MS)
    expect(semImportacao).toBe(false)
  })

  it('deveria_aceitar_um_unico_modelo_ou_nenhum_dado_ainda', () => {
    // Arrange
    const importando = makeTemplate(1, { status: 'importing' })

    // Act
    const resultados = [pollingInterval(importando), pollingInterval(makeTemplate(1)), pollingInterval(undefined)]

    // Assert
    expect(resultados).toEqual([POLL_INTERVAL_MS, false, false])
  })
})

describe('Consulta de modelos', () => {
  it('deveria_consultar_de_novo_enquanto_importa_e_parar_quando_vai_para_revisao', async () => {
    // Arrange
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const fetchMock = mockFetch(
      jsonResponse(200, makeDetail(1, { status: 'importing', content: null })),
      jsonResponse(200, makeDetail(1, { status: 'review' })),
      jsonResponse(200, makeDetail(1, { status: 'review' })),
    )
    const { wrapper } = setup()

    // Act
    const { result } = renderHook(() => useTemplate('tpl-1'), { wrapper })
    await waitFor(() => expect(result.current.data?.status).toBe('importing'))
    await vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS + 100)
    await waitFor(() => expect(result.current.data?.status).toBe('review'))
    await vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS * 3)

    // Assert
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })

  it('deveria_listar_sem_consultar_de_novo_quando_nenhum_modelo_esta_importando', async () => {
    // Arrange
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const fetchMock = mockFetch(jsonResponse(200, [makeTemplate(1)]), jsonResponse(200, [makeTemplate(1)]))
    const { wrapper } = setup()

    // Act
    const { result } = renderHook(() => useTemplateList(), { wrapper })
    await waitFor(() => expect(result.current.isSuccess).toBe(true))
    await vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS * 3)

    // Assert
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })
})

describe('Limite do acompanhamento', () => {
  it('deveria_parar_de_consultar_e_avisar_quando_a_importacao_passa_do_limite_de_tempo', async () => {
    // Arrange
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const fetchMock = vi.fn(async () => jsonResponse(200, makeDetail(1, { status: 'importing', content: null })))
    vi.stubGlobal('fetch', fetchMock)
    const { wrapper } = setup()
    const { result } = renderHook(() => useTemplate('tpl-1'), { wrapper })
    await waitFor(() => expect(result.current.data?.status).toBe('importing'))

    // Act
    await vi.advanceTimersByTimeAsync(IMPORT_POLL_LIMIT_MS + POLL_INTERVAL_MS)
    const chamadasNoLimite = fetchMock.mock.calls.length
    await vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS * 5)

    // Assert
    expect(result.current.stalled).toBe(true)
    expect(fetchMock).toHaveBeenCalledTimes(chamadasNoLimite)
  })

  it('deveria_voltar_a_consultar_quando_o_usuario_pede_para_continuar_acompanhando', async () => {
    // Arrange
    vi.useFakeTimers({ shouldAdvanceTime: true })
    const fetchMock = vi.fn(async () => jsonResponse(200, makeDetail(1, { status: 'importing', content: null })))
    vi.stubGlobal('fetch', fetchMock)
    const { wrapper } = setup()
    const { result } = renderHook(() => useTemplate('tpl-1'), { wrapper })
    await waitFor(() => expect(result.current.data?.status).toBe('importing'))
    await vi.advanceTimersByTimeAsync(IMPORT_POLL_LIMIT_MS + POLL_INTERVAL_MS)
    const chamadasNoLimite = fetchMock.mock.calls.length

    // Act
    await act(async () => {
      result.current.resumePolling()
    })
    await vi.advanceTimersByTimeAsync(POLL_INTERVAL_MS * 3)

    // Assert
    expect(result.current.stalled).toBe(false)
    expect(fetchMock.mock.calls.length).toBeGreaterThan(chamadasNoLimite)
  })
})

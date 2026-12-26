import { act, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { useDebouncedValue } from './use-debounced-value'

beforeEach(() => {
  vi.useFakeTimers()
})

afterEach(() => {
  vi.useRealTimers()
})

describe('useDebouncedValue', () => {
  it('deveria_devolver_o_valor_inicial_de_imediato_quando_montado', () => {
    // Arrange
    const render = () => renderHook(() => useDebouncedValue('abc', 300))

    // Act
    const { result } = render()

    // Assert
    expect(result.current).toBe('abc')
  })

  it('deveria_atualizar_o_valor_somente_depois_do_atraso_quando_o_valor_muda', () => {
    // Arrange
    const { result, rerender } = renderHook(({ value }) => useDebouncedValue(value, 300), {
      initialProps: { value: 'a' },
    })

    // Act
    rerender({ value: 'ab' })
    act(() => vi.advanceTimersByTime(299))
    const antes = result.current
    act(() => vi.advanceTimersByTime(1))

    // Assert
    expect(antes).toBe('a')
    expect(result.current).toBe('ab')
  })

  it('deveria_publicar_apenas_o_ultimo_valor_quando_muda_varias_vezes_em_sequencia', () => {
    // Arrange
    const { result, rerender } = renderHook(({ value }) => useDebouncedValue(value, 300), {
      initialProps: { value: '' },
    })

    // Act
    rerender({ value: 'm' })
    act(() => vi.advanceTimersByTime(200))
    rerender({ value: 'ma' })
    act(() => vi.advanceTimersByTime(200))
    rerender({ value: 'mar' })
    act(() => vi.advanceTimersByTime(300))

    // Assert
    expect(result.current).toBe('mar')
  })

  it('deveria_cancelar_o_temporizador_quando_desmontado', () => {
    // Arrange
    const { rerender, unmount } = renderHook(({ value }) => useDebouncedValue(value, 300), {
      initialProps: { value: 'a' },
    })
    rerender({ value: 'ab' })

    // Act
    unmount()

    // Assert
    expect(vi.getTimerCount()).toBe(0)
  })
})

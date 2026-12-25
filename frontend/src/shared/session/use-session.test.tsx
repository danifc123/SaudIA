import { act, renderHook } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'

import { makeJwt } from '../../test/jwt'
import { clearSession, setAccessToken } from './session-store'
import { useRole } from './use-session'

afterEach(clearSession)

describe('Hook de sessão', () => {
  it('deveria_atualizar_o_papel_quando_a_sessao_abre_e_fecha', () => {
    // Arrange
    const { result } = renderHook(() => useRole())
    expect(result.current).toBeNull()

    // Act
    act(() => setAccessToken(makeJwt({ sub: 'usuario-ficticio', role: 'admin' })))
    const aberto = result.current
    act(() => clearSession())

    // Assert
    expect(aberto).toBe('admin')
    expect(result.current).toBeNull()
  })
})

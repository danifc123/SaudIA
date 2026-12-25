import { afterEach, describe, expect, it, vi } from 'vitest'

import { makeJwt } from '../../test/jwt'
import { clearSession, getAccessToken, getRole, setAccessToken, subscribe } from './session-store'

afterEach(() => {
  clearSession()
  vi.restoreAllMocks()
})

describe('Store de sessão', () => {
  it('deveria_guardar_o_token_e_expor_o_papel_quando_o_token_e_valido', () => {
    // Arrange
    const token = makeJwt({ sub: 'usuario-ficticio', role: 'profissional' })

    // Act
    setAccessToken(token)

    // Assert
    expect(getAccessToken()).toBe(token)
    expect(getRole()).toBe('profissional')
  })

  it('deveria_notificar_os_ouvintes_quando_a_sessao_muda', () => {
    // Arrange
    const ouvinte = vi.fn()
    const cancelar = subscribe(ouvinte)

    // Act
    setAccessToken(makeJwt({ sub: 'usuario-ficticio', role: 'admin' }))
    clearSession()
    cancelar()
    setAccessToken(makeJwt({ sub: 'usuario-ficticio', role: 'admin' }))

    // Assert
    expect(ouvinte).toHaveBeenCalledTimes(2)
  })

  it.each([
    ['sem partes', 'texto-qualquer'],
    ['payload que não é JSON', 'a.bm9fanNvbg.c'],
    ['sem o papel', makeJwt({ sub: 'usuario-ficticio' })],
    ['com papel desconhecido', makeJwt({ sub: 'usuario-ficticio', role: 'root' })],
  ])('deveria_tratar_como_sem_sessao_quando_o_token_e_malformado_%s', (_caso, token) => {
    // Arrange
    setAccessToken(makeJwt({ sub: 'usuario-ficticio', role: 'admin' }))

    // Act
    setAccessToken(token)

    // Assert
    expect(getAccessToken()).toBeNull()
    expect(getRole()).toBeNull()
  })

  it('deveria_descartar_o_token_e_o_papel_quando_a_sessao_e_encerrada', () => {
    // Arrange
    setAccessToken(makeJwt({ sub: 'usuario-ficticio', role: 'admin' }))

    // Act
    clearSession()

    // Assert
    expect(getAccessToken()).toBeNull()
    expect(getRole()).toBeNull()
  })

  it('deveria_nao_gravar_nada_em_local_storage_nem_session_storage_quando_guarda_o_token', () => {
    // Arrange
    const gravarLocal = vi.spyOn(Storage.prototype, 'setItem')

    // Act
    setAccessToken(makeJwt({ sub: 'usuario-ficticio', role: 'profissional' }))

    // Assert
    expect(gravarLocal).not.toHaveBeenCalled()
    expect(localStorage.length).toBe(0)
    expect(sessionStorage.length).toBe(0)
  })
})

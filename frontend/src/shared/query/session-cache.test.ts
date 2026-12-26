import { QueryClient, QueryObserver } from '@tanstack/react-query'
import { afterEach, describe, expect, it } from 'vitest'

import { clearSession, setAccessToken } from '../session/session-store'
import { makeJwt } from '../../test/jwt'
import { bindCacheToSession } from './query-client'

const token = () => makeJwt({ sub: 'usuario-ficticio', role: 'profissional' })

let unbind: (() => void) | undefined

afterEach(() => {
  unbind?.()
  unbind = undefined
  clearSession()
})

function setup() {
  const client = new QueryClient()
  client.setQueryData(['patients', 'list'], [{ id: 'p1' }])
  unbind = bindCacheToSession(client)
  return client
}

describe('Cache de dados ligado à sessão', () => {
  it('deveria_esvaziar_o_cache_quando_a_sessao_e_encerrada', () => {
    // Arrange
    const client = setup()
    setAccessToken(token())
    client.setQueryData(['patients', 'list'], [{ id: 'p1' }])

    // Act
    clearSession()

    // Assert
    expect(client.getQueryCache().getAll()).toHaveLength(0)
  })

  it('deveria_manter_o_cache_quando_o_token_e_apenas_renovado', () => {
    // Arrange
    const client = setup()
    setAccessToken(token())

    // Act
    setAccessToken(token())

    // Assert
    expect(client.getQueryData(['patients', 'list'])).toEqual([{ id: 'p1' }])
  })

  it('deveria_deixar_de_esvaziar_o_cache_quando_a_ligacao_e_desfeita', () => {
    // Arrange
    const client = setup()
    setAccessToken(token())
    unbind?.()
    unbind = undefined

    // Act
    clearSession()

    // Assert
    expect(client.getQueryData(['patients', 'list'])).toEqual([{ id: 'p1' }])
  })
})

describe('Cache de dados com consulta em andamento', () => {
  it('deveria_descartar_a_resposta_de_consulta_em_andamento_quando_a_sessao_e_encerrada', async () => {
    // Arrange
    const client = new QueryClient()
    unbind = bindCacheToSession(client)
    setAccessToken(token())
    let resolve: (value: unknown) => void = () => undefined
    const pendente = new Promise((r) => {
      resolve = r
    })
    const observer = new QueryObserver(client, { queryFn: () => pendente, queryKey: ['patients', 'list'] })
    const recebidos: unknown[] = []
    const stop = observer.subscribe((result) => recebidos.push(result.data))

    // Act
    clearSession()
    resolve([{ id: 'p-sessao-anterior' }])
    await new Promise((r) => setTimeout(r, 0))
    stop()

    // Assert
    expect(client.getQueryCache().getAll().filter((q) => q.state.data !== undefined)).toHaveLength(0)
    expect(recebidos.filter((d) => d !== undefined)).toHaveLength(0)
  })
})

import { describe, expect, it } from 'vitest'

import { ApiError } from '../api/api-error'
import { createQueryClient } from './query-client'

function retryOf(failureCount: number, error: unknown): boolean {
  const retry = createQueryClient().getDefaultOptions().queries?.retry as (n: number, e: unknown) => boolean
  return retry(failureCount, error)
}

describe('Opções padrão do cache de dados', () => {
  it('deveria_nao_repetir_a_consulta_quando_o_erro_e_de_negocio_4xx', () => {
    // Arrange
    const erro = new ApiError(404, 'Paciente não encontrado')

    // Act
    const repete = retryOf(0, erro)

    // Assert
    expect(repete).toBe(false)
  })

  it('deveria_tentar_mais_uma_vez_quando_a_falha_e_de_rede', () => {
    // Arrange
    const erro = new TypeError('Failed to fetch')

    // Act
    const primeira = retryOf(0, erro)
    const segunda = retryOf(1, erro)

    // Assert
    expect(primeira).toBe(true)
    expect(segunda).toBe(false)
  })

  it('deveria_tentar_mais_uma_vez_quando_o_erro_e_5xx', () => {
    // Arrange
    const erro = new ApiError(503, 'Serviço indisponível')

    // Act
    const repete = retryOf(0, erro)

    // Assert
    expect(repete).toBe(true)
  })
})

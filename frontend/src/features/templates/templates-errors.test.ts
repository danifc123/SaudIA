import { describe, expect, it } from 'vitest'

import { ApiError } from '../../shared/api/api-error'
import { describeImportError } from './import-error'
import { describeSaveError } from './save-error'

const LISTA_PADRAO = [{ input: 'Texto Secreto Ficticio', msg: 'campo inválido' }]

describe('Mensagens de erro dos modelos', () => {
  it('deveria_mostrar_a_mensagem_generica_do_salvamento_quando_o_422_vem_como_lista_padrao', () => {
    // Arrange
    const error = new ApiError(422, LISTA_PADRAO)

    // Act
    const message = describeSaveError(error)

    // Assert
    expect(message).toBe('Não foi possível salvar o modelo.')
  })

  it('deveria_mostrar_a_mensagem_generica_da_importacao_quando_o_422_vem_como_lista_padrao', () => {
    // Arrange
    const error = new ApiError(422, LISTA_PADRAO)

    // Act
    const failure = describeImportError(error)

    // Assert
    expect(failure).toEqual({ kind: 'message', message: 'Não foi possível importar o modelo.' })
  })
})

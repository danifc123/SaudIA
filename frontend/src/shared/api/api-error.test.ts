import { describe, expect, it } from 'vitest'

import { ApiError } from './api-error'

describe('ApiError', () => {
  it('deveria_marcar_o_detalhe_como_informativo_quando_o_backend_manda_um_texto', () => {
    // Arrange
    const detail = 'O PDF excede o máximo de 10 páginas'

    // Act
    const error = new ApiError(422, detail)

    // Assert
    expect(error.hasDetail).toBe(true)
    expect(error.detail).toBe(detail)
  })

  it('deveria_descartar_o_detalhe_quando_o_backend_manda_uma_lista_com_o_valor_enviado', () => {
    // Arrange
    const detail = [{ input: 'Texto Secreto Ficticio', msg: 'campo inválido' }]

    // Act
    const error = new ApiError(422, detail)

    // Assert
    expect(error.hasDetail).toBe(false)
    expect(error.detail).not.toContain('Secreto')
  })
})

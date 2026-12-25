import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import { AppProviders } from './providers'

describe('Provedores da aplicação', () => {
  it('deveria_renderizar_os_filhos_e_aplicar_a_marca_do_sistema_quando_montado', () => {
    // Arrange
    render(
      <AppProviders>
        <p>Conteúdo de teste</p>
      </AppProviders>,
    )

    // Act
    const texto = screen.getByText('Conteúdo de teste')

    // Assert
    expect(texto).toBeInTheDocument()
    expect(document.documentElement.dataset.brand).toBe('clinica')
  })
})

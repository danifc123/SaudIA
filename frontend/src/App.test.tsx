import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import indexHtml from '../index.html?raw'
import App from './App'

describe('Página inicial', () => {
  it('deveria_exibir_o_titulo_do_sistema_quando_a_pagina_inicial_for_renderizada', () => {
    // Arrange
    render(<App />)

    // Act
    const titulo = screen.getByRole('heading', { level: 1 })

    // Assert
    expect(titulo).toHaveTextContent('SaudIA')
  })

  it('deveria_declarar_idioma_pt_br_no_documento_html', () => {
    // Arrange
    const documento = new DOMParser().parseFromString(indexHtml, 'text/html')

    // Act
    const idioma = documento.documentElement.getAttribute('lang')

    // Assert
    expect(idioma).toBe('pt-BR')
  })
})

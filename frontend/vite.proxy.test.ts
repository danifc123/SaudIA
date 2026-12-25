import { describe, expect, it } from 'vitest'

import { DEFAULT_API_TARGET, createApiProxy } from './vite.proxy'

describe('Proxy da API no servidor de desenvolvimento', () => {
  it('deveria_encaminhar_api_para_o_backend_local_quando_nao_ha_variavel_de_ambiente', () => {
    // Arrange
    const env = {}

    // Act
    const proxy = createApiProxy(env)

    // Assert
    expect(proxy['/api'].target).toBe(DEFAULT_API_TARGET)
    expect(DEFAULT_API_TARGET).toBe('http://localhost:8000')
  })

  it('deveria_usar_o_alvo_informado_quando_vite_api_target_esta_definida', () => {
    // Arrange
    const env = { VITE_API_TARGET: 'http://backend:8000' }

    // Act
    const proxy = createApiProxy(env)

    // Assert
    expect(proxy['/api'].target).toBe('http://backend:8000')
  })

  it('deveria_manter_o_host_de_origem_quando_encaminha_para_o_backend', () => {
    // Arrange / Act
    const proxy = createApiProxy({})

    // Assert
    expect(proxy['/api'].changeOrigin).toBe(false)
  })
})

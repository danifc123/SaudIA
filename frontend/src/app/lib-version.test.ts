import { describe, expect, it } from 'vitest'

import packageJson from '../../package.json?raw'

const LIB_NAME = 'libpersonal-ui'
const EXACT_TAG = /^github:danifc123\/libPersonal#v\d+\.\d+\.\d+$/

describe('Versão da libPersonal', () => {
  it('deveria_fixar_a_libpersonal_em_uma_tag_exata_quando_o_package_json_for_lido', () => {
    // Arrange
    const dependencias = JSON.parse(packageJson).dependencies as Record<string, string>

    // Act
    const versao = dependencias[LIB_NAME]

    // Assert
    expect(versao).toMatch(EXACT_TAG)
  })
})

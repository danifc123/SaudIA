import { describe, expect, it } from 'vitest'

import { makeContent } from '../../test/templates'
import type { TemplateContent } from './api'
import {
  setBlockText,
  splitMarkers,
  summarizeBlock,
  switchFieldKind,
  updateField,
  validateFields,
} from './edit-content'

describe('Edição de campos da estrutura', () => {
  it('deveria_remover_o_valor_e_pedir_instrucao_quando_o_campo_fixo_vira_variavel', () => {
    // Arrange
    const content = makeContent()

    // Act
    const editado = switchFieldKind(content, 'tipo', 'variable')

    // Assert
    const campo = editado.fields.find((f) => f.id === 'tipo')
    expect(campo).toMatchObject({ kind: 'variable', instruction: '' })
    expect(campo).not.toHaveProperty('value')
  })

  it('deveria_remover_a_instrucao_e_pedir_valor_quando_o_campo_variavel_vira_fixo', () => {
    // Arrange
    const content = makeContent()

    // Act
    const editado = switchFieldKind(content, 'nome', 'fixed')

    // Assert
    const campo = editado.fields.find((f) => f.id === 'nome')
    expect(campo).toMatchObject({ kind: 'fixed', value: '' })
    expect(campo).not.toHaveProperty('instruction')
  })

  it('deveria_atualizar_so_o_campo_pedido_sem_alterar_o_original', () => {
    // Arrange
    const content = makeContent()
    const copiaDoOriginal = structuredClone(content)

    // Act
    const editado = updateField(content, 'clinica', { value: 'Outra Clínica Fictícia' })

    // Assert
    expect(editado.fields.find((f) => f.id === 'clinica')?.value).toBe('Outra Clínica Fictícia')
    expect(content).toEqual(copiaDoOriginal)
  })

  it('deveria_apontar_campo_fixo_sem_valor_e_variavel_sem_instrucao', () => {
    // Arrange
    let content = switchFieldKind(makeContent(), 'tipo', 'variable')
    content = switchFieldKind(content, 'nome', 'fixed')

    // Act
    const erros = validateFields(content)

    // Assert
    expect(erros).toEqual({
      nome: 'Informe o valor do campo fixo.',
      tipo: 'Informe a instrução para a IA preencher o campo.',
    })
  })

  it('deveria_tratar_espacos_como_vazio_na_validacao', () => {
    // Arrange
    const content = updateField(makeContent(), 'clinica', { value: '   ' })

    // Act
    const erros = validateFields(content)

    // Assert
    expect(erros).toEqual({ clinica: 'Informe o valor do campo fixo.' })
  })

  it('deveria_nao_apontar_erro_quando_todos_os_campos_estao_completos', () => {
    // Arrange
    const content = makeContent()

    // Act
    const erros = validateFields(content)

    // Assert
    expect(erros).toEqual({})
  })
})

describe('Edição do texto dos blocos', () => {
  it('deveria_trocar_o_texto_do_bloco_pedido_e_manter_os_marcadores_quando_o_usuario_edita', () => {
    // Arrange
    const content = makeContent()

    // Act
    const editado = setBlockText(content, 'b2', 'Nome: {{nome}}.')

    // Assert
    expect(editado.blocks.find((b) => b.id === 'b2')?.text).toBe('Nome: {{nome}}.')
  })

  it.each([1, 2])(
    'deveria_manter_identicos_os_blocos_estilos_e_pagina_que_a_tela_nao_edita_na_versao_%i',
    (versao) => {
      // Arrange
      const original: TemplateContent = { ...makeContent(), schema_version: versao }
      const referencia = structuredClone(original)

      // Act
      let editado = setBlockText(original, 'b1', 'Novo título {{tipo}}')
      editado = switchFieldKind(editado, 'tipo', 'variable')
      editado = updateField(editado, 'tipo', { instruction: 'Tipo do laudo' })

      // Assert
      expect(editado.page).toEqual(referencia.page)
      expect(editado.styles).toEqual(referencia.styles)
      expect(editado.schema_version).toBe(versao)
      expect(editado.blocks.filter((b) => b.id !== 'b1')).toEqual(referencia.blocks.filter((b) => b.id !== 'b1'))
      expect(editado.blocks.find((b) => b.id === 'b1')).toEqual({ ...referencia.blocks[0], text: 'Novo título {{tipo}}' })
      expect(editado.fields.filter((f) => f.id !== 'tipo')).toEqual(referencia.fields.filter((f) => f.id !== 'tipo'))
      expect(original).toEqual(referencia)
    },
  )

  it('deveria_manter_campos_desconhecidos_do_bloco_quando_edita_o_texto', () => {
    // Arrange
    const content = makeContent()
    content.blocks[1] = { ...content.blocks[1], campo_futuro: { x: 1 } }

    // Act
    const editado = setBlockText(content, 'b2', 'Outro texto')

    // Assert
    expect(editado.blocks[1]).toMatchObject({ campo_futuro: { x: 1 }, text: 'Outro texto' })
  })
})

describe('Marcadores de campo no texto', () => {
  it('deveria_separar_o_texto_e_destacar_so_os_marcadores_de_campo', () => {
    // Arrange
    const texto = 'Paciente: {{nome}} em {{pagina}}.'

    // Act
    const partes = splitMarkers(texto)

    // Assert
    expect(partes).toEqual([
      { marker: false, text: 'Paciente: ' },
      { marker: true, text: '{{nome}}' },
      { marker: false, text: ' em ' },
      { marker: true, text: '{{pagina}}' },
      { marker: false, text: '.' },
    ])
  })

  it('deveria_devolver_uma_parte_sem_marcador_quando_o_texto_nao_tem_marcadores', () => {
    // Arrange
    const texto = 'Texto simples'

    // Act
    const partes = splitMarkers(texto)

    // Assert
    expect(partes).toEqual([{ marker: false, text: 'Texto simples' }])
  })
})

describe('Resumo dos blocos não editáveis', () => {
  it('deveria_resumir_cada_tipo_de_bloco_sem_expor_o_conteudo', () => {
    // Arrange
    const [, , tabela, imagem, divisoria, linha] = makeContent().blocks

    // Act
    const resumos = [tabela, imagem, divisoria, linha].map(summarizeBlock)

    // Assert
    expect(resumos).toEqual(['Tabela com 2 colunas e 2 linhas', 'Imagem (logo)', 'Linha divisória', 'Linha com 2 células'])
  })
})

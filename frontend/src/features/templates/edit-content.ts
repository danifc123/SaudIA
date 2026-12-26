import type { TemplateBlock, TemplateContent, TemplateField } from './api'

const MARKER = /(\{\{[^{}]+\}\})/g

export interface TextPart {
  marker: boolean
  text: string
}

// region Edição (cópias; o original nunca é alterado)
/** Troca o texto de um bloco de título ou texto; os demais blocos e propriedades ficam idênticos. */
export function setBlockText(content: TemplateContent, blockId: string, text: string): TemplateContent {
  return { ...content, blocks: content.blocks.map((block) => (block.id === blockId ? { ...block, text } : block)) }
}

/**
 * Alterna o campo entre fixo e variável. Fixo guarda valor e não tem instrução; variável tem instrução
 * e nunca guarda valor. O que não vale mais para o novo tipo é removido da cópia.
 */
export function switchFieldKind(content: TemplateContent, fieldId: string, kind: TemplateField['kind']): TemplateContent {
  return mapField(content, fieldId, (field) => {
    const { instruction, value, ...rest } = field
    return kind === 'fixed' ? { ...rest, kind, value: value ?? '' } : { ...rest, instruction: instruction ?? '', kind }
  })
}

/** Altera propriedades de um campo (valor ou instrução). */
export function updateField(content: TemplateContent, fieldId: string, patch: Partial<TemplateField>): TemplateContent {
  return mapField(content, fieldId, (field) => ({ ...field, ...patch }))
}

/** Aplica `change` só ao campo `fieldId`; o restante do conteúdo é reaproveitado. */
function mapField(
  content: TemplateContent,
  fieldId: string,
  change: (field: TemplateField) => TemplateField,
): TemplateContent {
  return { ...content, fields: content.fields.map((field) => (field.id === fieldId ? change(field) : field)) }
}
// endregion

// region Validação e exibição
/** Aponta, por campo, o que falta: valor no fixo e instrução no variável (espaços contam como vazio). */
export function validateFields(content: TemplateContent): Record<string, string> {
  const errors: Record<string, string> = {}
  for (const field of content.fields) {
    if (field.kind === 'fixed' && !(field.value ?? '').trim()) errors[field.id] = 'Informe o valor do campo fixo.'
    if (field.kind === 'variable' && !(field.instruction ?? '').trim()) {
      errors[field.id] = 'Informe a instrução para a IA preencher o campo.'
    }
  }
  return errors
}

/** Separa o texto em partes, marcando os `{{marcadores}}` para destacá-los na tela. */
export function splitMarkers(text: string): TextPart[] {
  return text
    .split(MARKER)
    .filter((part) => part !== '')
    .map((part) => ({ marker: part.startsWith('{{') && part.endsWith('}}'), text: part }))
}

/** Resumo de uma linha dos blocos que a tela não edita, sem expor o conteúdo. */
export function summarizeBlock(block: TemplateBlock): string {
  switch (block.type) {
    case 'divider':
      return 'Linha divisória'
    case 'image':
      return block.role === 'logo' ? 'Imagem (logo)' : 'Imagem'
    case 'row':
      return `Linha com ${Array.isArray(block.cells) ? block.cells.length : 0} células`
    case 'table': {
      const columns = Array.isArray(block.columns) ? block.columns.length : 0
      const rows = Array.isArray(block.rows) ? block.rows.length : 0
      return `Tabela com ${columns} colunas e ${rows} linhas`
    }
    default:
      return 'Bloco não editável'
  }
}

/** Blocos cujo texto a tela edita. */
export function isTextBlock(block: TemplateBlock): boolean {
  return block.type === 'heading' || block.type === 'text'
}
// endregion

// region Comparação
/** Chave estável do conteúdo: ignora null (o servidor devolve null onde o rascunho omite) e a ordem das chaves. */
export function contentSignature(content: TemplateContent): string {
  return JSON.stringify(content, (_key, value: unknown) => {
    if (value === null || typeof value !== 'object' || Array.isArray(value)) return value
    const entries = Object.entries(value).filter(([, item]) => item !== null && item !== undefined)
    return Object.fromEntries(entries.sort(([a], [b]) => a.localeCompare(b)))
  })
}
// endregion

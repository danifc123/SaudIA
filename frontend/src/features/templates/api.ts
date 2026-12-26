import { request, requestFile } from '../../shared/api/client'

const PATH = '/templates'

export type TemplateStatus = 'confirmed' | 'failed' | 'importing' | 'review'

/** Modelo na listagem, sem a estrutura. */
export interface TemplateSummary {
  confirmed_at: string | null
  created_at: string
  error_code: string | null
  has_original: boolean
  id: string
  name: string
  page_count: number
  status: TemplateStatus
  updated_at: string
}

/** Campo do modelo: fixo (valor guardado) ou variável (preenchido por paciente). */
export interface TemplateField {
  data_type: 'date' | 'long_text' | 'number' | 'text'
  id: string
  instruction?: string | null
  kind: 'fixed' | 'variable'
  label: string
  value?: string | null
}

/** Bloco do modelo. Só `id`, `type` e `text` são lidos; o resto passa intacto para o PATCH. */
export interface TemplateBlock {
  [extra: string]: unknown
  id: string
  text?: string
  type: string
}

/** Estrutura do modelo. Só `blocks` e `fields` são lidos; página e estilos passam intactos. */
export interface TemplateContent {
  [extra: string]: unknown
  blocks: TemplateBlock[]
  fields: TemplateField[]
  schema_version: number
}

/** Modelo completo; `content` é null enquanto a importação não termina. */
export interface TemplateDetail extends TemplateSummary {
  content: TemplateContent | null
}

/** Resposta 202 do envio e da reimportação. */
export interface TemplateAccepted {
  job_id: string | null
  status: string
  template_id: string
}

export interface ImportTemplateInput {
  declaration: boolean
  file: File
  name: string
}

export interface UpdateTemplateInput {
  content?: TemplateContent
  name?: string
}

/** Lista os modelos do profissional logado. */
export function listTemplates(): Promise<TemplateSummary[]> {
  return request<TemplateSummary[]>('GET', PATH)
}

/** Consulta um modelo; lança ApiError 404 se não existir ou for de outro dono. */
export function getTemplate(id: string): Promise<TemplateDetail> {
  return request<TemplateDetail>('GET', `${PATH}/${id}`)
}

/** Envia o PDF do modelo (multipart); a extração roda em segundo plano. */
export function importTemplate({ declaration, file, name }: ImportTemplateInput): Promise<TemplateAccepted> {
  const body = new FormData()
  body.append('name', name)
  body.append('file', file)
  body.append('declaration', String(declaration))
  return request<TemplateAccepted>('POST', PATH, { body })
}

/** Repete a extração a partir do PDF original guardado. */
export function reimportTemplate(id: string): Promise<TemplateAccepted> {
  return request<TemplateAccepted>('POST', `${PATH}/${id}/reimport`)
}

/** Altera o nome e/ou a estrutura inteira (editar a estrutura devolve o modelo para revisão). */
export function updateTemplate(id: string, changes: UpdateTemplateInput): Promise<TemplateDetail> {
  return request<TemplateDetail>('PATCH', `${PATH}/${id}`, { body: changes })
}

/** Confirma o modelo em revisão. */
export function confirmTemplate(id: string): Promise<TemplateDetail> {
  return request<TemplateDetail>('POST', `${PATH}/${id}/confirm`)
}

/** Baixa o PDF original, em memória. */
export function downloadOriginal(id: string): Promise<Blob> {
  return requestFile(`${PATH}/${id}/original`)
}

/** Apaga só o PDF original; o modelo continua. */
export function deleteOriginal(id: string): Promise<void> {
  return request<void>('DELETE', `${PATH}/${id}/original`)
}

/** Exclui o modelo, com a estrutura e o PDF original. */
export function deleteTemplate(id: string): Promise<void> {
  return request<void>('DELETE', `${PATH}/${id}`)
}

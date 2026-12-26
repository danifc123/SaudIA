import { ApiError } from '../../shared/api/api-error'

const GENERIC = 'Não foi possível importar o modelo.'
const DUPLICATE_NAME = 'Já existe um modelo com este nome. Escolha outro nome.'

export type ImportFailure = { kind: 'credential' } | { kind: 'message'; message: string }

/**
 * Traduz a falha do envio. 409 sem credencial de IA pede um caminho próprio (cadastrar a credencial);
 * os demais viram mensagem. O `detail` do backend é fixo e não traz conteúdo do PDF nem do modelo.
 */
export function describeImportError(error: unknown): ImportFailure {
  if (!(error instanceof ApiError)) return { kind: 'message', message: GENERIC }
  if (error.status === 409) {
    return /credencial/i.test(error.detail) ? { kind: 'credential' } : { kind: 'message', message: DUPLICATE_NAME }
  }
  if (error.status === 422 && error.hasDetail) return { kind: 'message', message: error.detail }
  return { kind: 'message', message: GENERIC }
}

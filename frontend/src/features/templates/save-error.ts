import { ApiError } from '../../shared/api/api-error'

const GENERIC = 'Não foi possível salvar o modelo.'
const DUPLICATE_NAME = 'Já existe um modelo com este nome. Escolha outro nome.'

/**
 * Traduz a falha ao salvar o modelo. O `detail` do backend é um motivo fixo da validação
 * (sem o conteúdo enviado); qualquer outra falha vira mensagem genérica.
 */
export function describeSaveError(error: unknown): string {
  if (!(error instanceof ApiError)) return GENERIC
  if (error.status === 409) return DUPLICATE_NAME
  if (error.status === 422 && error.hasDetail) return error.detail
  return GENERIC
}

import { ApiError } from '../../shared/api/api-error'

const GENERIC = 'Não foi possível salvar o paciente.'
const DUPLICATE =
  'Já existe um paciente com este nome e número de identificação. Informe o número de identificação para diferenciá-los.'

/**
 * Traduz a falha de cadastro/edição em mensagem para o formulário. O `detail` do backend para 422
 * é um motivo fixo (sem dado do paciente); qualquer outra falha vira mensagem genérica.
 */
export function describeSaveError(error: unknown): string {
  if (!(error instanceof ApiError)) return GENERIC
  if (error.status === 409) return DUPLICATE
  if (error.status === 422 && error.detail) return error.detail
  return GENERIC
}

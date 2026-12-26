import { ApiError } from '../../shared/api/api-error'
import { request } from '../../shared/api/client'

const PATH = '/ai-credential'

/** Credencial como a API devolve: só a chave mascarada, nunca a chave. */
export interface AiCredential {
  base_url: string | null
  masked_key: string
  model: string
  provider: string
  updated_at: string
}

/** Dados enviados ao salvar; a chave só trafega neste envio. */
export interface AiCredentialInput {
  api_key: string
  base_url: string | null
  model: string
  provider: string
}

/** Resultado do teste: `error` é um código padronizado, nunca texto livre do provedor. */
export interface AiCredentialTestResult {
  error?: string | null
  ok: boolean
}

/** Consulta a credencial do profissional; devolve null quando ainda não há (404). */
export async function getAiCredential(): Promise<AiCredential | null> {
  try {
    return await request<AiCredential>('GET', PATH)
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null
    throw error
  }
}

/** Cadastra ou substitui a credencial. */
export function saveAiCredential(input: AiCredentialInput): Promise<AiCredential> {
  return request<AiCredential>('PUT', PATH, { body: input })
}

/** Testa a credencial cadastrada com uma chamada mínima ao provedor. */
export function testAiCredential(): Promise<AiCredentialTestResult> {
  return request<AiCredentialTestResult>('POST', `${PATH}/test`)
}

/** Remove a credencial. */
export function deleteAiCredential(): Promise<void> {
  return request<void>('DELETE', PATH)
}

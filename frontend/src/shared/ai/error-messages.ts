const GENERIC = 'Não foi possível concluir a operação com a IA. Tente de novo mais tarde.'

const MESSAGES: Record<string, string> = {
  ai_invalid_key: 'O provedor recusou a chave de API.',
  ai_invalid_response: 'O provedor devolveu uma resposta inesperada.',
  ai_rate_limit: 'O provedor atingiu o limite de uso. Tente de novo em alguns minutos.',
  ai_timeout: 'O provedor demorou demais para responder.',
  ai_unavailable: 'O provedor está indisponível no momento.',
  ai_unsupported_provider: 'Este provedor não é suportado.',
  credential_missing: 'Cadastre a credencial de IA e reimporte o modelo.',
  pdf_unreadable: 'Não foi possível ler o PDF. Verifique se não está corrompido ou protegido.',
}

/** Traduz o código padronizado de erro da IA ou da importação em mensagem fixa; código desconhecido vira mensagem genérica. */
export function describeAiError(code: string | null | undefined): string {
  return (code && MESSAGES[code]) || GENERIC
}

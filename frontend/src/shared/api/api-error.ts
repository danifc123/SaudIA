const GENERIC_DETAIL = 'Não foi possível concluir a operação.'

/** Erro de uma chamada à API: status HTTP e o `detail` em texto devolvido pelo backend (nunca o corpo enviado). */
export class ApiError extends Error {
  readonly detail: string
  /** Verdadeiro só quando o backend mandou um texto; listas de validação (que podem ecoar o enviado) são descartadas. */
  readonly hasDetail: boolean
  readonly status: number

  constructor(status: number, detail: unknown) {
    const text = typeof detail === 'string' && detail ? detail : GENERIC_DETAIL
    super(text)
    this.name = 'ApiError'
    this.status = status
    this.detail = text
    this.hasDetail = typeof detail === 'string' && detail.length > 0
  }
}

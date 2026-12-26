import { downloadOriginal } from './api'

/** Quanto tempo a URL temporária do PDF fica válida (tempo de a nova aba carregar o arquivo). */
export const REVOKE_DELAY_MS = 30_000

/**
 * Baixa o PDF original em memória e o abre em outra aba por uma URL temporária,
 * revogada depois. Nada é gravado no armazenamento do navegador.
 */
export async function openOriginal(id: string): Promise<void> {
  const blob = await downloadOriginal(id)
  const url = URL.createObjectURL(blob)
  window.open(url, '_blank', 'noopener')
  setTimeout(() => URL.revokeObjectURL(url), REVOKE_DELAY_MS)
}

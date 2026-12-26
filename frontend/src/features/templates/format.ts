import type { TemplateStatus } from './api'

/** Texto e tom do selo de cada estado do modelo. */
export const STATUS_LABELS: Record<TemplateStatus, { label: string; tone: 'danger' | 'info' | 'neutral' | 'success' }> = {
  confirmed: { label: 'Confirmado', tone: 'success' },
  failed: { label: 'Falhou', tone: 'danger' },
  importing: { label: 'Importando', tone: 'info' },
  review: { label: 'Em revisão', tone: 'neutral' },
}

/** Converte um instante ISO em `DD/MM/AAAA` a partir da parte da data, sem passar por Date. */
export function formatDate(iso: string): string {
  const [year, month, day] = iso.slice(0, 10).split('-')
  return `${day}/${month}/${year}`
}

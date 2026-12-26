/** Converte `AAAA-MM-DD` em `DD/MM/AAAA` sem passar por Date (evita deslocamento de fuso). Vazio vira "—". */
export function formatBirthDate(isoDate: string | null): string {
  if (!isoDate) return '—'
  const [year, month, day] = isoDate.split('-')
  return `${day}/${month}/${year}`
}

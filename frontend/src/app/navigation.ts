import type { Role } from '../shared/session/session-store'

export interface NavigationItem {
  id: string
  label: string
  path: string
  /** Papéis que enxergam o item (a autorização real continua no backend). */
  roles: readonly Role[]
}

/** Itens do menu lateral, por funcionalidade. */
export const NAVIGATION_ITEMS: readonly NavigationItem[] = [
  { id: 'patients', label: 'Pacientes', path: '/pacientes', roles: ['profissional'] },
]

/** Itens que o papel informado pode ver; sem papel, nenhum. */
export function itemsForRole(role: Role | null): NavigationItem[] {
  return role ? NAVIGATION_ITEMS.filter((item) => item.roles.includes(role)) : []
}

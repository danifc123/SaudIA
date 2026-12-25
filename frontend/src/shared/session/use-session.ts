import { useSyncExternalStore } from 'react'

import { getRole, subscribe } from './session-store'
import type { Role } from './session-store'

/** Papel do usuário logado (ou null sem sessão); re-renderiza quando a sessão muda. */
export function useRole(): Role | null {
  return useSyncExternalStore(subscribe, getRole)
}

import { useEffect, useState } from 'react'

import { refreshSession } from '../api/refresh'
import { getAccessToken } from './session-store'

export type RecoveryState = 'loading' | 'ready'

/**
 * Recupera a sessão ao carregar a página (o cookie de refresh vai sozinho).
 * "loading" enquanto tenta; "ready" quando terminou, com ou sem sessão. Já havendo sessão em memória, não chama a rede.
 */
export function useSessionRecovery(): RecoveryState {
  const [state, setState] = useState<RecoveryState>(() => (getAccessToken() ? 'ready' : 'loading'))

  useEffect(() => {
    if (state === 'ready') return
    let active = true
    void refreshSession().then(() => {
      if (active) setState('ready')
    })
    return () => {
      active = false
    }
  }, [state])

  return state
}

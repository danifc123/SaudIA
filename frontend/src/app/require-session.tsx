import { Navigate, Outlet, useLocation } from 'react-router'

import { useRole } from '../shared/session/use-session'
import { useSessionRecovery } from '../shared/session/use-session-recovery'

/** Libera as rotas filhas só com sessão. Recupera a sessão ao carregar; sem ela, vai ao login guardando a rota pedida. */
export function RequireSession() {
  const recovery = useSessionRecovery()
  const role = useRole()
  const location = useLocation()

  if (recovery === 'loading') return <p role="status">Carregando…</p>
  if (!role) return <Navigate replace state={{ from: `${location.pathname}${location.search}` }} to="/entrar" />
  return <Outlet />
}

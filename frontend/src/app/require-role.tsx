import { Outlet } from 'react-router'

import type { Role } from '../shared/session/session-store'
import { useRole } from '../shared/session/use-session'
import { AccessDeniedPage } from './access-denied-page'

interface RequireRoleProps {
  roles: readonly Role[]
}

/**
 * Libera as rotas filhas só aos papéis informados. O papel vem do token e serve apenas para decidir o que exibir:
 * a autorização de verdade é a do backend.
 */
export function RequireRole({ roles }: RequireRoleProps) {
  const role = useRole()
  return role && roles.includes(role) ? <Outlet /> : <AccessDeniedPage />
}

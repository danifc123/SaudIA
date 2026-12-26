import type { RouteObject } from 'react-router'

import { aiCredentialRoutes } from '../features/ai-credential/routes'
import { authRoutes } from '../features/auth/routes'
import { patientRoutes } from '../features/patients/routes'
import { templateRoutes } from '../features/templates/routes'
import { AuthenticatedLayout } from './authenticated-layout'
import { HomePage } from './home-page'
import { NotFoundPage } from './not-found-page'
import { RequireRole } from './require-role'
import { RequireSession } from './require-session'
import { RouteError } from './route-error'

/**
 * Mapa de rotas: agrega as rotas de cada funcionalidade. Públicas: as de acesso (/entrar) e "*". Autenticadas: dentro de RequireSession, com a casca.
 * Rotas por papel entram como filhas de <RequireRole roles={[...]} /> dentro da casca (a ordem importa: "*" por último).
 */
export const appRoutes: RouteObject[] = [
  ...authRoutes,
  {
    element: <RequireSession />,
    errorElement: <RouteError />,
    children: [
      {
        element: <AuthenticatedLayout />,
        children: [
          { path: '/', element: <HomePage /> },
          { element: <RequireRole roles={['profissional']} />, children: [...patientRoutes, ...templateRoutes, ...aiCredentialRoutes] },
        ],
      },
    ],
  },
  { path: '*', element: <NotFoundPage /> },
]

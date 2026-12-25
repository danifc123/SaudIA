import type { RouteObject } from 'react-router'

import { LoginPage } from './login-page'

/** Rotas públicas da funcionalidade de acesso; o roteador da aplicação só as agrega. */
export const authRoutes: RouteObject[] = [{ path: '/entrar', element: <LoginPage /> }]

import type { RouteObject } from 'react-router'

import { AiCredentialPage } from './ai-credential-page'

/** Rotas da credencial de IA (só do profissional). O roteador da aplicação as agrega sob a guarda de papel. */
export const aiCredentialRoutes: RouteObject[] = [{ path: '/configuracoes/ia', element: <AiCredentialPage /> }]

import type { RouteObject } from 'react-router'

import { ImportTemplatePage } from './import-template-page'
import { TemplatePage } from './template-page'
import { TemplatesPage } from './templates-page'

/** Rotas de modelos (só do profissional). A rota estática de importação vem antes de `:id`. */
export const templateRoutes: RouteObject[] = [
  { path: '/modelos', element: <TemplatesPage /> },
  { path: '/modelos/importar', element: <ImportTemplatePage /> },
  { path: '/modelos/:id', element: <TemplatePage /> },
]

import { QueryClient } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import { RouterProvider, createMemoryRouter, type RouteObject } from 'react-router'
import { vi } from 'vitest'

import { AppProviders } from '../app/providers'
import type { Patient } from '../features/patients/api'

/** Paciente fictício para os testes; nenhum dado real. */
export function makePatient(n: number, overrides: Partial<Patient> = {}): Patient {
  return {
    id: `id-${n}`,
    name: `Paciente Fictício ${n}`,
    identification_number: null,
    birth_date: null,
    archived_at: null,
    ...overrides,
  }
}

export type ApiHandler = (url: URL, init: RequestInit) => Response | Promise<Response>

/** Troca o fetch global por um roteador de respostas por URL; devolve o mock para inspecionar as chamadas. */
export function stubApi(handler: ApiHandler) {
  const mock = vi.fn(async (input: string, init: RequestInit = {}) =>
    handler(new URL(input, 'http://localhost'), init),
  )
  vi.stubGlobal('fetch', mock)
  return mock
}

/** Renderiza rotas em memória dentro dos provedores da aplicação (cache novo por teste). */
export function renderRoutes(routes: RouteObject[], initialPath: string) {
  const router = createMemoryRouter(routes, { initialEntries: [initialPath] })
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const utils = render(
    <AppProviders queryClient={queryClient}>
      <RouterProvider router={router} />
    </AppProviders>,
  )
  return { ...utils, queryClient, router }
}

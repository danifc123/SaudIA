import type { Patient } from '../features/patients/api'

export { renderRoutes, stubApi } from './app'
export type { ApiHandler } from './app'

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

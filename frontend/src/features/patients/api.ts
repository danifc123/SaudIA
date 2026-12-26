import { request } from '../../shared/api/client'

const PATH = '/patients'

/** Paciente como a API devolve (nunca inclui o dono). */
export interface Patient {
  archived_at: string | null
  birth_date: string | null
  id: string
  identification_number: string | null
  name: string
}

/** Campos do cadastro mínimo de paciente. */
export interface PatientInput {
  birth_date?: string | null
  identification_number?: string | null
  name: string
}

export interface ListPatientsParams {
  includeArchived: boolean
  limit: number
  offset: number
  query?: string
}

/** Lista pacientes do profissional logado (ordem alfabética), com busca por nome e paginação por deslocamento. */
export function listPatients({ includeArchived, limit, offset, query }: ListPatientsParams): Promise<Patient[]> {
  const params = new URLSearchParams()
  const text = query?.trim()
  if (text) params.set('q', text)
  params.set('include_archived', String(includeArchived))
  params.set('limit', String(limit))
  params.set('offset', String(offset))
  return request<Patient[]>('GET', `${PATH}?${params.toString()}`)
}

/** Consulta um paciente do profissional; lança ApiError 404 se não existir ou for de outro dono. */
export function getPatient(id: string): Promise<Patient> {
  return request<Patient>('GET', `${PATH}/${id}`)
}

/** Cadastra um paciente. */
export function createPatient(input: PatientInput): Promise<Patient> {
  return request<Patient>('POST', PATH, { body: input })
}

/** Altera só os campos enviados. */
export function updatePatient(id: string, changes: Partial<PatientInput>): Promise<Patient> {
  return request<Patient>('PATCH', `${PATH}/${id}`, { body: changes })
}

/** Arquiva o paciente (sai da listagem de ativos). */
export function archivePatient(id: string): Promise<Patient> {
  return request<Patient>('POST', `${PATH}/${id}/archive`)
}

/** Devolve o paciente arquivado aos ativos. */
export function unarchivePatient(id: string): Promise<Patient> {
  return request<Patient>('POST', `${PATH}/${id}/unarchive`)
}

/** Exclui definitivamente um paciente arquivado (apaga também os laudos dele). */
export function deletePatient(id: string): Promise<void> {
  return request<void>('DELETE', `${PATH}/${id}`)
}

import { keepPreviousData, useMutation, useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query'

import {
  archivePatient,
  createPatient,
  deletePatient,
  getPatient,
  listPatients,
  unarchivePatient,
  updatePatient,
  type Patient,
  type PatientInput,
} from './api'

/** Pacientes exibidos por página. A API é consultada com um a mais para saber se há próxima página. */
export const PAGE_SIZE = 50

export type PatientView = 'active' | 'archived'

export interface PatientListParams {
  /** Página atual, a partir de 1. */
  page: number
  /** Texto da busca por nome (já com atraso aplicado). */
  query: string
  view: PatientView
}

// region Chaves de consulta
const ROOT_KEY = ['patients'] as const
const listKey = (params: PatientListParams) => [...ROOT_KEY, 'list', params] as const
const detailKey = (id: string) => [...ROOT_KEY, 'detail', id] as const
// endregion

// region Consultas
/** Consulta um paciente pelo identificador. */
export function usePatient(id: string) {
  return useQuery({ queryFn: () => getPatient(id), queryKey: detailKey(id), retry: false })
}

/**
 * Lista uma página de pacientes. A visão "arquivados" pede ao servidor ativos e arquivados
 * (a API não filtra só arquivados) e mantém apenas os arquivados.
 */
export function usePatientList(params: PatientListParams) {
  const query = useQuery({
    queryFn: () =>
      listPatients({
        includeArchived: params.view === 'archived',
        limit: PAGE_SIZE + 1,
        offset: (params.page - 1) * PAGE_SIZE,
        query: params.query,
      }),
    placeholderData: keepPreviousData,
    queryKey: listKey(params),
  })

  const raw = query.data ?? []
  const page = raw.slice(0, PAGE_SIZE)
  const patients: Patient[] = params.view === 'archived' ? page.filter((p) => p.archived_at !== null) : page

  return {
    hasNext: raw.length > PAGE_SIZE,
    isError: query.isError,
    isPending: query.isPending,
    isPlaceholderData: query.isPlaceholderData,
    isSuccess: query.isSuccess,
    patients,
    refetch: query.refetch,
  }
}
// endregion

// region Mutações
/**
 * Cria a mutação com a invalidação de todas as consultas de pacientes ao concluir.
 * `beforeInvalidate` roda antes, para descartar do cache o que não deve ser consultado de novo.
 */
function usePatientMutation<TVariables, TResult>(
  mutationFn: (variables: TVariables) => Promise<TResult>,
  beforeInvalidate?: (client: QueryClient, variables: TVariables) => void,
) {
  const client = useQueryClient()
  return useMutation({
    mutationFn,
    onSuccess: (_result, variables) => {
      beforeInvalidate?.(client, variables)
      return client.invalidateQueries({ queryKey: ROOT_KEY })
    },
  })
}

export function useArchivePatient() {
  return usePatientMutation((id: string) => archivePatient(id))
}

export function useCreatePatient() {
  return usePatientMutation((input: PatientInput) => createPatient(input))
}

export function useDeletePatient() {
  // O detalhe do paciente excluído sai do cache: refazê-lo daria 404 enquanto a tela de edição ainda está montada.
  return usePatientMutation(
    (id: string) => deletePatient(id),
    (client, id) => client.removeQueries({ queryKey: detailKey(id) }),
  )
}

export function useUnarchivePatient() {
  return usePatientMutation((id: string) => unarchivePatient(id))
}

export function useUpdatePatient() {
  return usePatientMutation(({ changes, id }: { changes: Partial<PatientInput>; id: string }) =>
    updatePatient(id, changes),
  )
}
// endregion

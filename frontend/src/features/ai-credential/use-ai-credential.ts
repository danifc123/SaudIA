import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import {
  deleteAiCredential,
  getAiCredential,
  saveAiCredential,
  testAiCredential,
  type AiCredentialInput,
} from './api'

const KEY = ['ai-credential'] as const

/** Consulta a credencial do profissional (null quando não há). */
export function useAiCredential() {
  return useQuery({ queryFn: getAiCredential, queryKey: KEY })
}

/** Remove a credencial e atualiza a consulta. */
export function useDeleteAiCredential() {
  const client = useQueryClient()
  return useMutation({ mutationFn: deleteAiCredential, onSuccess: () => client.invalidateQueries({ queryKey: KEY }) })
}

/** Salva a credencial e atualiza a consulta. */
export function useSaveAiCredential() {
  const client = useQueryClient()
  // gcTime 0: as variáveis da mutação (com a chave) não ficam no cache do TanStack Query.
  return useMutation({
    gcTime: 0,
    mutationFn: (input: AiCredentialInput) => saveAiCredential(input),
    onSuccess: () => client.invalidateQueries({ queryKey: KEY }),
  })
}

/** Testa a credencial cadastrada. */
export function useTestAiCredential() {
  return useMutation({ mutationFn: testAiCredential })
}

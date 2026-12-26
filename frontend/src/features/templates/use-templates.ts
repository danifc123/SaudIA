import { useMutation, useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'

import {
  confirmTemplate,
  deleteOriginal,
  deleteTemplate,
  getTemplate,
  importTemplate,
  listTemplates,
  reimportTemplate,
  updateTemplate,
  type ImportTemplateInput,
  type TemplateSummary,
  type UpdateTemplateInput,
} from './api'

/** Tempo máximo de acompanhamento automático de uma importação (depois disso o usuário decide). */
export const IMPORT_POLL_LIMIT_MS = 5 * 60 * 1000

/** Intervalo entre consultas enquanto a importação está em andamento. */
export const POLL_INTERVAL_MS = 3000

// region Chaves de consulta
export const TEMPLATES_KEY = ['templates'] as const
const ROOT_KEY = TEMPLATES_KEY
const listKey = [...ROOT_KEY, 'list'] as const
const detailKey = (id: string) => [...ROOT_KEY, 'detail', id] as const
// endregion

/** Consulta de novo só enquanto algum modelo estiver "importando"; senão não consulta. */
export function pollingInterval(data: TemplateSummary | TemplateSummary[] | undefined): number | false {
  const models = Array.isArray(data) ? data : data ? [data] : []
  return models.some((model) => model.status === 'importing') ? POLL_INTERVAL_MS : false
}

// region Limite do acompanhamento
/** Guarda se o acompanhamento passou do limite; o intervalo das consultas lê `stalledRef`. */
function usePollingLimit() {
  const [round, setRound] = useState(0)
  const [stalled, setStalled] = useState(false)
  const stalledRef = useRef(false)
  return { resume: () => setRound((current) => current + 1), round, setStalled, stalled, stalledRef }
}

/** Dispara o aviso de demora quando a importação passa de `IMPORT_POLL_LIMIT_MS`; reinicia a cada `resume`. */
function useStallTimer(limit: ReturnType<typeof usePollingLimit>, importing: boolean) {
  const { round, setStalled, stalledRef } = limit
  useEffect(() => {
    if (!importing) return undefined
    const timer = setTimeout(() => {
      stalledRef.current = true
      setStalled(true)
    }, IMPORT_POLL_LIMIT_MS)
    return () => {
      clearTimeout(timer)
      stalledRef.current = false
      setStalled(false)
    }
  }, [importing, round, setStalled, stalledRef])
}
// endregion

// region Consultas
/** Lista os modelos, acompanhando as importações em andamento (até o limite de tempo). */
export function useTemplateList() {
  const limit = usePollingLimit()
  const query = useQuery({
    queryFn: listTemplates,
    queryKey: listKey,
    refetchInterval: (current) => (limit.stalledRef.current ? false : pollingInterval(current.state.data)),
  })
  useStallTimer(limit, query.data?.some((model) => model.status === 'importing') ?? false)
  return query
}

/**
 * Consulta um modelo, acompanhando a importação enquanto ela roda (até o limite de tempo).
 * `stalled` indica que passou do limite; `resumePolling` volta a acompanhar.
 */
export function useTemplate(id: string) {
  const limit = usePollingLimit()
  const query = useQuery({
    queryFn: () => getTemplate(id),
    queryKey: detailKey(id),
    refetchInterval: (current) => (limit.stalledRef.current ? false : pollingInterval(current.state.data)),
    retry: false,
  })
  useStallTimer(limit, query.data?.status === 'importing')
  return { ...query, resumePolling: limit.resume, stalled: limit.stalled }
}
// endregion

// region Mutações
/**
 * Cria a mutação com a invalidação de todas as consultas de modelos ao concluir.
 * `beforeInvalidate` roda antes, para descartar do cache o que não deve ser consultado de novo.
 */
function useTemplateMutation<TVariables, TResult>(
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

/** Confirma o modelo revisado e atualiza as consultas. */
export function useConfirmTemplate() {
  return useTemplateMutation((id: string) => confirmTemplate(id))
}

/** Apaga o PDF original do modelo e atualiza as consultas. */
export function useDeleteOriginal() {
  return useTemplateMutation((id: string) => deleteOriginal(id))
}

/** Exclui o modelo e tira o detalhe dele do cache. */
export function useDeleteTemplate() {
  // O detalhe do modelo excluído sai do cache: refazê-lo daria 404 enquanto a tela ainda está montada.
  return useTemplateMutation(
    (id: string) => deleteTemplate(id),
    (client, id) => client.removeQueries({ queryKey: detailKey(id) }),
  )
}

/** Envia o PDF para importação e atualiza as consultas. */
export function useImportTemplate() {
  return useTemplateMutation((input: ImportTemplateInput) => importTemplate(input))
}

/** Reinicia a importação a partir do PDF original guardado. */
export function useReimportTemplate() {
  return useTemplateMutation((id: string) => reimportTemplate(id))
}

/** Salva nome e/ou estrutura do modelo (a estrutura vai inteira). */
export function useUpdateTemplate() {
  return useTemplateMutation(({ changes, id }: { changes: UpdateTemplateInput; id: string }) =>
    updateTemplate(id, changes),
  )
}
// endregion

import { useQueryClient } from '@tanstack/react-query'
import { useToast } from 'libpersonal-ui'

import { ApiError } from '../../shared/api/api-error'
import { TEMPLATES_KEY, useDeleteTemplate, useReimportTemplate } from './use-templates'

const REIMPORT_FAILED = 'Não foi possível reimportar o modelo.'
const ORIGINAL_GONE = 'O PDF original não existe mais. Envie o modelo de novo.'

/**
 * Ações de reimportar e excluir com aviso de sucesso ou de falha.
 * Os avisos são fixos por ação: nunca citam o modelo. Cada ação devolve se deu certo.
 */
export function useTemplateActions() {
  const client = useQueryClient()
  const { toast } = useToast()
  const reimportMutation = useReimportTemplate()
  const deleteMutation = useDeleteTemplate()

  /** Executa a operação e avisa o resultado com texto fixo; devolve se deu certo. */
  async function run(
    operation: () => Promise<unknown>,
    success: string,
    failure: string | ((error: unknown) => string),
  ): Promise<boolean> {
    try {
      await operation()
    } catch (error) {
      toast({ title: typeof failure === 'function' ? failure(error) : failure, tone: 'danger' })
      return false
    }
    toast({ title: success, tone: 'success' })
    return true
  }

  return {
    isBusy: reimportMutation.isPending || deleteMutation.isPending,
    reimport: (id: string) =>
      run(() => reimportMutation.mutateAsync(id), 'Reimportação iniciada', (error) => {
        // 409: o original já foi apagado; atualiza as consultas para a tela parar de oferecer a reimportação.
        const gone = error instanceof ApiError && error.status === 409
        if (gone) void client.invalidateQueries({ queryKey: TEMPLATES_KEY })
        return gone ? ORIGINAL_GONE : REIMPORT_FAILED
      }),
    remove: (id: string) =>
      run(() => deleteMutation.mutateAsync(id), 'Modelo excluído', 'Não foi possível excluir o modelo.'),
  }
}

import { useToast } from 'libpersonal-ui'

import { useArchivePatient, useDeletePatient, useUnarchivePatient } from './use-patients'

/**
 * Ações de arquivar, desarquivar e excluir com aviso de sucesso ou de falha.
 * Os avisos são fixos por ação: nunca citam o paciente. Cada ação devolve se deu certo.
 */
export function usePatientActions() {
  const { toast } = useToast()
  const archiveMutation = useArchivePatient()
  const unarchiveMutation = useUnarchivePatient()
  const deleteMutation = useDeletePatient()

  /** Executa a operação e avisa o resultado com texto fixo; devolve se deu certo. */
  async function run(operation: () => Promise<unknown>, success: string, failure: string): Promise<boolean> {
    try {
      await operation()
    } catch {
      toast({ title: failure, tone: 'danger' })
      return false
    }
    toast({ title: success, tone: 'success' })
    return true
  }

  return {
    archive: (id: string) =>
      run(() => archiveMutation.mutateAsync(id), 'Paciente arquivado', 'Não foi possível arquivar o paciente.'),
    isBusy: archiveMutation.isPending || unarchiveMutation.isPending || deleteMutation.isPending,
    remove: (id: string) =>
      run(() => deleteMutation.mutateAsync(id), 'Paciente excluído', 'Não foi possível excluir o paciente.'),
    unarchive: (id: string) =>
      run(() => unarchiveMutation.mutateAsync(id), 'Paciente desarquivado', 'Não foi possível desarquivar o paciente.'),
  }
}

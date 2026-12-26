import { Button, Modal, Text } from 'libpersonal-ui'

import type { Patient } from './api'

interface DeletePatientDialogProps {
  onCancel: () => void
  onConfirm: () => void
  pending: boolean
  /** Paciente a excluir; null mantém o diálogo fechado. */
  patient: Patient | null
}

/** Confirmação da exclusão definitiva: avisa que os laudos também serão apagados e que não há volta. */
export function DeletePatientDialog({ onCancel, onConfirm, pending, patient }: DeletePatientDialogProps) {
  return (
    <Modal
      footer={
        <>
          <Button disabled={pending} onClick={onCancel} variant="ghost">
            Cancelar
          </Button>
          <Button disabled={pending} loading={pending} onClick={onConfirm} variant="danger">
            Excluir
          </Button>
        </>
      }
      onClose={onCancel}
      open={patient !== null}
      title="Excluir paciente definitivamente"
    >
      <Text>
        Os laudos deste paciente também serão apagados. Esta ação não pode ser desfeita.
      </Text>
      {patient && <Text variant="muted">Paciente: {patient.name}</Text>}
    </Modal>
  )
}

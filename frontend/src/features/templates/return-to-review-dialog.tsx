import { Button, Modal, Text } from 'libpersonal-ui'

interface ReturnToReviewDialogProps {
  onCancel: () => void
  onConfirm: () => void
  open: boolean
  pending: boolean
}

/** Aviso ao salvar edição de modelo confirmado: ele volta para revisão e precisa ser confirmado de novo. */
export function ReturnToReviewDialog({ onCancel, onConfirm, open, pending }: ReturnToReviewDialogProps) {
  return (
    <Modal
      footer={
        <>
          <Button disabled={pending} onClick={onCancel} variant="ghost">
            Cancelar
          </Button>
          <Button disabled={pending} loading={pending} onClick={onConfirm}>
            Salvar e voltar para revisão
          </Button>
        </>
      }
      onClose={onCancel}
      open={open}
      title="Editar modelo confirmado"
    >
      <Text>Este modelo voltará para revisão e precisará ser confirmado de novo antes de gerar laudos.</Text>
    </Modal>
  )
}

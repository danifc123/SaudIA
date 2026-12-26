import { Button, Modal, Text } from 'libpersonal-ui'

interface DeleteOriginalDialogProps {
  onCancel: () => void
  onConfirm: () => void
  open: boolean
  pending: boolean
}

/** Confirmação de apagar só o PDF original: o modelo continua, mas não dá mais para reimportar. */
export function DeleteOriginalDialog({ onCancel, onConfirm, open, pending }: DeleteOriginalDialogProps) {
  return (
    <Modal
      footer={
        <>
          <Button disabled={pending} onClick={onCancel} variant="ghost">
            Cancelar
          </Button>
          <Button disabled={pending} loading={pending} onClick={onConfirm} variant="danger">
            Apagar
          </Button>
        </>
      }
      onClose={onCancel}
      open={open}
      title="Apagar o PDF original"
    >
      <Text>O modelo continua, mas não será mais possível reimportá-lo a partir deste PDF.</Text>
    </Modal>
  )
}

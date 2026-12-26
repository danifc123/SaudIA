import { Button, Modal, Text } from 'libpersonal-ui'

interface RemoveAiCredentialDialogProps {
  onCancel: () => void
  onConfirm: () => void
  open: boolean
  pending: boolean
}

/** Confirmação da remoção da credencial: sem ela, importar modelos e gerar laudos deixa de funcionar. */
export function RemoveAiCredentialDialog({ onCancel, onConfirm, open, pending }: RemoveAiCredentialDialogProps) {
  return (
    <Modal
      footer={
        <>
          <Button disabled={pending} onClick={onCancel} variant="ghost">
            Cancelar
          </Button>
          <Button disabled={pending} loading={pending} onClick={onConfirm} variant="danger">
            Remover
          </Button>
        </>
      }
      onClose={onCancel}
      open={open}
      title="Remover credencial de IA"
    >
      <Text>Sem a credencial não é possível importar modelos nem gerar laudos até cadastrar outra.</Text>
    </Modal>
  )
}

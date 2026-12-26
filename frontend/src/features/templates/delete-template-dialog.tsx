import { Button, Modal, Text } from 'libpersonal-ui'

interface DeleteTemplateDialogProps {
  onCancel: () => void
  onConfirm: () => void
  open: boolean
  pending: boolean
}

/** Confirmação da exclusão definitiva: avisa que estrutura e PDF original somem e que não há volta. */
export function DeleteTemplateDialog({ onCancel, onConfirm, open, pending }: DeleteTemplateDialogProps) {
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
      open={open}
      title="Excluir modelo definitivamente"
    >
      <Text>A estrutura e o PDF original serão apagados. Esta ação não pode ser desfeita.</Text>
    </Modal>
  )
}

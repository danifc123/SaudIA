import { Alert, Badge, Button, Container, Field, Form, Input, PageHeader, Row, Stack, Text, useToast } from 'libpersonal-ui'
import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router'

import type { TemplateContent, TemplateDetail } from './api'
import { BlockList } from './block-list'
import { DeleteOriginalDialog } from './delete-original-dialog'
import { DeleteTemplateDialog } from './delete-template-dialog'
import { contentSignature, setBlockText, switchFieldKind, updateField, validateFields } from './edit-content'
import { FieldEditor } from './field-editor'
import { STATUS_LABELS, formatDate } from './format'
import { openOriginal } from './open-original'
import { ReturnToReviewDialog } from './return-to-review-dialog'
import { describeSaveError } from './save-error'
import { useTemplateActions } from './use-template-actions'
import { useConfirmTemplate, useDeleteOriginal, useUpdateTemplate } from './use-templates'

interface TemplateReviewProps {
  content: TemplateContent
  detail: TemplateDetail
}

/** Revisão do essencial: nome, campos fixos/variáveis e texto dos blocos; confirma, abre o original e exclui. */
export function TemplateReview({ content, detail }: TemplateReviewProps) {
  const navigate = useNavigate()
  const { toast } = useToast()
  const update = useUpdateTemplate()
  const confirm = useConfirmTemplate()
  const deleteOriginal = useDeleteOriginal()
  const actions = useTemplateActions()
  const [draft, setDraft] = useState(content)
  const [name, setName] = useState(detail.name)
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})
  const [nameError, setNameError] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [askingReturn, setAskingReturn] = useState(false)
  const [askingDeleteOriginal, setAskingDeleteOriginal] = useState(false)
  const [askingDelete, setAskingDelete] = useState(false)

  const savedSignature = useMemo(() => contentSignature(content), [content])
  const draftSignature = useMemo(() => contentSignature(draft), [draft])
  const dirty = draftSignature !== savedSignature || name.trim() !== detail.name
  const status = STATUS_LABELS[detail.status]

  /** Valida e salva; modelo confirmado pede antes a confirmação de que voltará para revisão. */
  function handleSave() {
    const errors = validateFields(draft)
    const invalidName = name.trim() ? null : 'Informe o nome do modelo.'
    setFieldErrors(errors)
    setNameError(invalidName)
    if (invalidName || Object.keys(errors).length > 0) return
    if (detail.status === 'confirmed') setAskingReturn(true)
    else void save()
  }

  /** Envia a estrutura (e o nome, se mudou); em falha mostra o motivo e mantém o rascunho. */
  async function save() {
    setError(null)
    setAskingReturn(false)
    const trimmed = name.trim()
    try {
      await update.mutateAsync({
        changes: { content: draft, ...(trimmed !== detail.name ? { name: trimmed } : {}) },
        id: detail.id,
      })
    } catch (failure) {
      setError(describeSaveError(failure))
      return
    }
    toast({ title: 'Modelo salvo', tone: 'success' })
  }

  /** Confirma o modelo revisado e avisa o resultado. */
  async function handleConfirm() {
    try {
      await confirm.mutateAsync(detail.id)
      toast({ title: 'Modelo confirmado', tone: 'success' })
    } catch {
      toast({ title: 'Não foi possível confirmar o modelo.', tone: 'danger' })
    }
  }

  /** Abre o PDF original em outra aba; avisa se não for possível. */
  async function handleOpenOriginal() {
    try {
      await openOriginal(detail.id)
    } catch {
      toast({ title: 'Não foi possível abrir o PDF original.', tone: 'danger' })
    }
  }

  /** Apaga o PDF original (o modelo continua) e fecha o diálogo. */
  async function handleDeleteOriginal() {
    try {
      await deleteOriginal.mutateAsync(detail.id)
      toast({ title: 'PDF original apagado', tone: 'success' })
    } catch {
      toast({ title: 'Não foi possível apagar o PDF original.', tone: 'danger' })
    }
    setAskingDeleteOriginal(false)
  }

  /** Exclui o modelo inteiro e volta para a lista. */
  async function handleDelete() {
    const done = await actions.remove(detail.id)
    setAskingDelete(false)
    if (done) void navigate('/modelos')
  }

  return (
    <Container>
      <Stack gap={4}>
        <PageHeader
          actions={
            <Row gap={2}>
              {detail.has_original && (
                <>
                  <Button onClick={() => void handleOpenOriginal()} variant="outline">
                    Ver original
                  </Button>
                  <Button onClick={() => setAskingDeleteOriginal(true)} variant="ghost">
                    Apagar PDF original
                  </Button>
                </>
              )}
              <Button onClick={() => setAskingDelete(true)} variant="danger">
                Excluir modelo
              </Button>
            </Row>
          }
          title="Revisar modelo"
        />
        <Row gap={2}>
          <Badge tone={status.tone}>{status.label}</Badge>
          {detail.confirmed_at && <Text variant="muted">Confirmado em {formatDate(detail.confirmed_at)}</Text>}
        </Row>
        <Form onSubmit={(event) => event.preventDefault()}>
          {error && <Alert tone="danger">{error}</Alert>}
          <Field error={nameError} label="Nome do modelo" required>
            <Input autoComplete="off" onChange={(event) => setName(event.target.value)} value={name} />
          </Field>
        </Form>
        <Stack gap={3}>
          <Text variant="lead">Campos</Text>
          {draft.fields.map((field) => (
            <FieldEditor
              error={fieldErrors[field.id]}
              field={field}
              key={field.id}
              onToggleKind={(kind) => setDraft((current) => switchFieldKind(current, field.id, kind))}
              onValueChange={(patch) => setDraft((current) => updateField(current, field.id, patch))}
            />
          ))}
        </Stack>
        <Stack gap={3}>
          <Text variant="lead">Blocos</Text>
          <BlockList blocks={draft.blocks} onTextChange={(id, text) => setDraft((current) => setBlockText(current, id, text))} />
        </Stack>
        <Row gap={2}>
          <Button disabled={update.isPending || !dirty} loading={update.isPending} onClick={handleSave}>
            Salvar alterações
          </Button>
          {detail.status === 'review' && (
            <Button disabled={dirty || confirm.isPending} loading={confirm.isPending} onClick={() => void handleConfirm()} variant="outline">
              Confirmar modelo
            </Button>
          )}
        </Row>
        {dirty && detail.status === 'review' && <Text variant="muted">Salve as alterações antes de confirmar.</Text>}
      </Stack>
      <ReturnToReviewDialog onCancel={() => setAskingReturn(false)} onConfirm={() => void save()} open={askingReturn} pending={update.isPending} />
      <DeleteOriginalDialog
        onCancel={() => setAskingDeleteOriginal(false)}
        onConfirm={() => void handleDeleteOriginal()}
        open={askingDeleteOriginal}
        pending={deleteOriginal.isPending}
      />
      <DeleteTemplateDialog onCancel={() => setAskingDelete(false)} onConfirm={() => void handleDelete()} open={askingDelete} pending={actions.isBusy} />
    </Container>
  )
}

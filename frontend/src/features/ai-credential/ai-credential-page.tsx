import { Alert, Button, Card, CardBody, Container, PageHeader, Row, Skeleton, Stack, Text, useToast } from 'libpersonal-ui'
import { useState } from 'react'

import { describeAiError } from '../../shared/ai/error-messages'
import { ApiError } from '../../shared/api/api-error'
import { AiCredentialForm } from './ai-credential-form'
import type { AiCredential, AiCredentialInput } from './api'
import { RemoveAiCredentialDialog } from './remove-ai-credential-dialog'
import { useAiCredential, useDeleteAiCredential, useSaveAiCredential, useTestAiCredential } from './use-ai-credential'

const SAVE_ERROR = 'Não foi possível salvar a credencial.'

/** Motivo de 422 do servidor (fixo, sem dado sensível); qualquer outra falha vira mensagem genérica. */
function describeSaveError(error: unknown): string {
  return error instanceof ApiError && error.status === 422 && error.hasDetail ? error.detail : SAVE_ERROR
}

/** Tela da credencial de IA do profissional: cadastrar, testar e remover, sem nunca exibir a chave. */
export function AiCredentialPage() {
  const credential = useAiCredential()

  if (credential.isPending) {
    return (
      <Container>
        <div aria-label="Carregando credencial" role="status">
          <Skeleton height="12rem" />
        </div>
      </Container>
    )
  }

  if (credential.isError) {
    return (
      <Container>
        <Stack gap={3}>
          <Alert tone="danger">Não foi possível carregar a credencial.</Alert>
          <Button onClick={() => void credential.refetch()} variant="outline">
            Tentar de novo
          </Button>
        </Stack>
      </Container>
    )
  }

  return <AiCredentialContent credential={credential.data} />
}

/** Cartão da credencial cadastrada (se houver) e formulário de cadastro/substituição. */
function AiCredentialContent({ credential }: { credential: AiCredential | null }) {
  const { toast } = useToast()
  const save = useSaveAiCredential()
  const remove = useDeleteAiCredential()
  const test = useTestAiCredential()
  const [error, setError] = useState<string | null>(null)
  const [confirmingRemoval, setConfirmingRemoval] = useState(false)

  /** Salva a credencial; devolve false (com o erro na tela) quando o servidor recusa. */
  async function handleSave(input: AiCredentialInput): Promise<boolean> {
    setError(null)
    try {
      await save.mutateAsync(input)
    } catch (failure) {
      setError(describeSaveError(failure))
      return false
    }
    save.reset()
    test.reset()
    toast({ title: 'Credencial salva', tone: 'success' })
    return true
  }

  /** Remove a credencial depois da confirmação; avisa o resultado e fecha o diálogo. */
  async function handleRemove() {
    try {
      await remove.mutateAsync()
      test.reset()
      toast({ title: 'Credencial removida', tone: 'success' })
    } catch {
      toast({ title: 'Não foi possível remover a credencial.', tone: 'danger' })
    }
    setConfirmingRemoval(false)
  }

  return (
    <Container>
      <Stack gap={4}>
        <PageHeader
          description="Usada para importar modelos e gerar laudos. A chave nunca é exibida de volta."
          title="Credencial de IA"
        />
        {credential && (
          <Card>
            <CardBody>
              <Stack gap={3}>
                <Text>
                  {credential.provider} · {credential.model}
                </Text>
                <Text variant="muted">Chave cadastrada: {credential.masked_key}</Text>
                <Row gap={2}>
                  <Button disabled={test.isPending} loading={test.isPending} onClick={() => test.mutate()} variant="outline">
                    Testar credencial
                  </Button>
                  <Button onClick={() => setConfirmingRemoval(true)} variant="danger">
                    Remover credencial
                  </Button>
                </Row>
                {test.data?.ok && <Alert tone="success">A credencial funciona.</Alert>}
                {test.data && !test.data.ok && <Alert tone="danger">{describeAiError(test.data.error)}</Alert>}
                {test.isError && <Alert tone="danger">{describeAiError(null)}</Alert>}
              </Stack>
            </CardBody>
          </Card>
        )}
        <AiCredentialForm
          error={error}
          initialValues={
            credential
              ? { baseUrl: credential.base_url ?? '', model: credential.model, provider: credential.provider }
              : undefined
          }
          key={credential?.updated_at ?? 'novo'}
          onSubmit={handleSave}
          pending={save.isPending}
        />
      </Stack>
      <RemoveAiCredentialDialog
        onCancel={() => setConfirmingRemoval(false)}
        onConfirm={() => void handleRemove()}
        open={confirmingRemoval}
        pending={remove.isPending}
      />
    </Container>
  )
}

import {
  Alert,
  Badge,
  Button,
  Container,
  EmptyState,
  PageHeader,
  Row,
  Skeleton,
  Stack,
  Table,
  Td,
  Th,
} from 'libpersonal-ui'
import { useState } from 'react'
import { useNavigate } from 'react-router'

import type { TemplateSummary } from './api'
import { DeleteTemplateDialog } from './delete-template-dialog'
import { STATUS_LABELS, formatDate } from './format'
import { useTemplateActions } from './use-template-actions'
import { useTemplateList } from './use-templates'

/** Lista de modelos do profissional, com abrir, reimportar e excluir. */
export function TemplatesPage() {
  const navigate = useNavigate()
  const list = useTemplateList()
  const actions = useTemplateActions()
  const [toDelete, setToDelete] = useState<string | null>(null)

  /** Exclui o modelo escolhido no diálogo e fecha o diálogo, com sucesso ou não. */
  async function confirmDelete() {
    if (!toDelete) return
    await actions.remove(toDelete)
    setToDelete(null)
  }

  return (
    <Container>
      <Stack gap={4}>
        <PageHeader
          actions={<Button onClick={() => void navigate('/modelos/importar')}>Importar modelo</Button>}
          title="Modelos"
        />
        <TemplatesContent
          busy={actions.isBusy}
          isError={list.isError}
          onDelete={(template) => setToDelete(template.id)}
          onImport={() => void navigate('/modelos/importar')}
          onOpen={(template) => void navigate(`/modelos/${template.id}`)}
          onReimport={(template) => void actions.reimport(template.id)}
          onRetry={() => void list.refetch()}
          templates={list.data}
        />
      </Stack>
      <DeleteTemplateDialog
        onCancel={() => setToDelete(null)}
        onConfirm={() => void confirmDelete()}
        open={toDelete !== null}
        pending={actions.isBusy}
      />
    </Container>
  )
}

interface TemplatesContentProps {
  busy: boolean
  isError: boolean
  onDelete: (template: TemplateSummary) => void
  onImport: () => void
  onOpen: (template: TemplateSummary) => void
  onReimport: (template: TemplateSummary) => void
  onRetry: () => void
  /** Indefinido enquanto a primeira consulta não terminou. */
  templates: TemplateSummary[] | undefined
}

/** Corpo da lista conforme o estado: carregando, erro, vazio ou tabela. */
function TemplatesContent({
  busy,
  isError,
  onDelete,
  onImport,
  onOpen,
  onReimport,
  onRetry,
  templates,
}: TemplatesContentProps) {
  if (templates === undefined && !isError) {
    return (
      <div aria-label="Carregando modelos" role="status">
        <Stack gap={2}>
          <Skeleton height="2rem" />
          <Skeleton height="2rem" />
          <Skeleton height="2rem" />
        </Stack>
      </div>
    )
  }

  if (isError || templates === undefined) {
    return (
      <Alert tone="danger">
        <Stack gap={2}>
          <span>Não foi possível carregar os modelos.</span>
          <Button onClick={onRetry} variant="outline">
            Tentar de novo
          </Button>
        </Stack>
      </Alert>
    )
  }

  if (templates.length === 0) {
    return (
      <EmptyState
        action={<Button onClick={onImport}>Importar primeiro modelo</Button>}
        description="Importe o PDF do seu modelo de laudo para começar."
        title="Nenhum modelo por aqui ainda."
      />
    )
  }

  return (
    <Table caption="Modelos">
      <thead>
        <tr>
          <Th>Nome</Th>
          <Th>Situação</Th>
          <Th>Atualizado em</Th>
          <Th>Ações</Th>
        </tr>
      </thead>
      <tbody>
        {templates.map((template) => {
          const status = STATUS_LABELS[template.status]
          const canReimport = template.has_original && template.status !== 'importing'
          return (
            <tr key={template.id}>
              <Td>{template.name}</Td>
              <Td>
                <Badge tone={status.tone}>{status.label}</Badge>
              </Td>
              <Td>{formatDate(template.updated_at)}</Td>
              <Td>
                <Row gap={2}>
                  <Button aria-label={`Abrir ${template.name}`} onClick={() => onOpen(template)} size="sm" variant="ghost">
                    Abrir
                  </Button>
                  {canReimport && (
                    <Button
                      aria-label={`Reimportar ${template.name}`}
                      disabled={busy}
                      onClick={() => onReimport(template)}
                      size="sm"
                      variant="outline"
                    >
                      Reimportar
                    </Button>
                  )}
                  <Button
                    aria-label={`Excluir ${template.name}`}
                    disabled={busy}
                    onClick={() => onDelete(template)}
                    size="sm"
                    variant="danger"
                  >
                    Excluir
                  </Button>
                </Row>
              </Td>
            </tr>
          )
        })}
      </tbody>
    </Table>
  )
}

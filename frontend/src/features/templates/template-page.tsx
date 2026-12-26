import { Alert, Button, Container, PageHeader, Row, Skeleton, Stack } from 'libpersonal-ui'
import { useNavigate, useParams } from 'react-router'

import { describeAiError } from '../../shared/ai/error-messages'
import { ApiError } from '../../shared/api/api-error'
import type { TemplateDetail } from './api'
import { TemplateReview } from './template-review'
import { useTemplateActions } from './use-template-actions'
import { useTemplate } from './use-templates'

/** Tela do modelo: acompanha a importação e, pronta a extração, mostra a revisão. */
export function TemplatePage() {
  const { id = '' } = useParams()
  const navigate = useNavigate()
  const template = useTemplate(id)
  const backToList = () => void navigate('/modelos')

  if (template.isPending) {
    return (
      <Container>
        <div aria-label="Carregando modelo" role="status">
          <Skeleton height="12rem" />
        </div>
      </Container>
    )
  }

  if (template.error instanceof ApiError && template.error.status === 404) {
    return (
      <Container>
        <Stack gap={3}>
          <Alert tone="warning">Modelo não encontrado.</Alert>
          <Button onClick={backToList} variant="outline">
            Voltar à lista
          </Button>
        </Stack>
      </Container>
    )
  }

  if (template.isError) {
    return (
      <Container>
        <Stack gap={3}>
          <Alert tone="danger">Não foi possível carregar o modelo.</Alert>
          <Button onClick={() => void template.refetch()} variant="outline">
            Tentar de novo
          </Button>
        </Stack>
      </Container>
    )
  }

  return (
    <TemplateByStatus
      detail={template.data}
      onBack={backToList}
      onResume={() => {
        template.resumePolling()
        void template.refetch()
      }}
      stalled={template.stalled}
    />
  )
}

interface TemplateByStatusProps {
  detail: TemplateDetail
  onBack: () => void
  /** Volta a acompanhar uma importação que passou do limite de tempo. */
  onResume: () => void
  stalled: boolean
}

/** Escolhe a tela pelo estado: importando, falhou ou revisão/confirmado. */
function TemplateByStatus({ detail, onBack, onResume, stalled }: TemplateByStatusProps) {
  const navigate = useNavigate()
  const actions = useTemplateActions()

  if (detail.status === 'importing') {
    return (
      <Container>
        <Stack gap={4}>
          <PageHeader title="Importando modelo" />
          <div role="status">
            <Alert tone="info">Importando o modelo. Isso pode levar alguns instantes.</Alert>
          </div>
          {stalled && (
            <Stack gap={3}>
              <Alert tone="warning">A importação está demorando mais que o normal.</Alert>
              <Row gap={2}>
                <Button onClick={onResume}>Continuar acompanhando</Button>
                <Button onClick={onBack} variant="outline">
                  Voltar à lista
                </Button>
              </Row>
            </Stack>
          )}
        </Stack>
      </Container>
    )
  }

  if (detail.status === 'failed' || !detail.content) {
    return (
      <Container>
        <Stack gap={4}>
          <PageHeader title="Importação do modelo" />
          <Alert tone="danger">{describeAiError(detail.error_code)}</Alert>
          <Row gap={2}>
            {detail.has_original ? (
              <Button disabled={actions.isBusy} loading={actions.isBusy} onClick={() => void actions.reimport(detail.id)}>
                Reimportar
              </Button>
            ) : (
              <Button onClick={() => void navigate('/modelos/importar')}>Enviar de novo</Button>
            )}
            <Button onClick={onBack} variant="outline">
              Voltar à lista
            </Button>
          </Row>
        </Stack>
      </Container>
    )
  }

  // A key refaz o rascunho quando o servidor traz outra versão do modelo.
  return <TemplateReview content={detail.content} detail={detail} key={`${detail.updated_at}-${detail.status}`} />
}

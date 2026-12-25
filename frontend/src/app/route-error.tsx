import { Container, Heading, Stack, Text } from 'libpersonal-ui'
import { Link, useRouteError } from 'react-router'

import { ApiError } from '../shared/api/api-error'
import { AccessDeniedPage } from './access-denied-page'

/** Erro de rota: 403 do backend vira "acesso negado"; qualquer outro vira uma mensagem genérica, sem detalhes técnicos. */
export function RouteError() {
  const error = useRouteError()

  if (error instanceof ApiError && error.status === 403) return <AccessDeniedPage />

  return (
    <Container>
      <Stack gap={3}>
        <Heading level={1}>Algo deu errado</Heading>
        <Text variant="muted">Não foi possível carregar esta página. Tente novamente.</Text>
        <Link to="/">Voltar ao início</Link>
      </Stack>
    </Container>
  )
}

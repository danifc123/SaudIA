import { Container, Heading, Stack, Text } from 'libpersonal-ui'
import { Link } from 'react-router'

/** Exibida quando o papel do usuário não permite a área, ou quando o backend responde 403. */
export function AccessDeniedPage() {
  return (
    <Container>
      <Stack gap={3}>
        <Heading level={1}>Acesso negado</Heading>
        <Text variant="muted">Você não tem permissão para acessar esta área.</Text>
        <Link to="/">Voltar ao início</Link>
      </Stack>
    </Container>
  )
}

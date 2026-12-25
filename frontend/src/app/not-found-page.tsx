import { Container, Heading, Stack, Text } from 'libpersonal-ui'
import { Link } from 'react-router'

/** Página exibida para qualquer endereço sem rota. */
export function NotFoundPage() {
  return (
    <Container>
      <Stack gap={3}>
        <Heading level={1}>Página não encontrada</Heading>
        <Text variant="muted">O endereço que você tentou abrir não existe.</Text>
        <Link to="/">Voltar ao início</Link>
      </Stack>
    </Container>
  )
}

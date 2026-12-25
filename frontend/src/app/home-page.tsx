import { Container, Heading, Stack, Text } from 'libpersonal-ui'

/** Página inicial provisória; as áreas por funcionalidade entram em src/features/. */
export function HomePage() {
  return (
    <Container>
      <Stack gap={3}>
        <Heading level={1}>SaudIA</Heading>
        <Text variant="muted">Laudos para profissionais da saúde, sempre com revisão humana.</Text>
      </Stack>
    </Container>
  )
}

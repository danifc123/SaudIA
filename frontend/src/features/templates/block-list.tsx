import { Card, CardBody, Field, Stack, Text, Textarea } from 'libpersonal-ui'

import type { TemplateBlock } from './api'
import { isTextBlock, splitMarkers, summarizeBlock } from './edit-content'

interface BlockListProps {
  blocks: TemplateBlock[]
  onTextChange: (blockId: string, text: string) => void
}

/** Blocos do modelo: título e texto editáveis (marcadores destacados); os demais só em resumo. */
export function BlockList({ blocks, onTextChange }: BlockListProps) {
  return (
    <Stack gap={3}>
      {blocks.map((block, index) =>
        isTextBlock(block) ? (
          <Card key={block.id}>
            <CardBody>
              <Stack gap={2}>
                <Text variant="small">
                  {splitMarkers(block.text ?? '').map((part, position) =>
                    part.marker ? <mark key={position}>{part.text}</mark> : <span key={position}>{part.text}</span>,
                  )}
                </Text>
                <Field label={`Texto do bloco ${index + 1}`}>
                  <Textarea onChange={(event) => onTextChange(block.id, event.target.value)} value={block.text ?? ''} />
                </Field>
              </Stack>
            </CardBody>
          </Card>
        ) : (
          <Text key={block.id} variant="muted">
            {summarizeBlock(block)}
          </Text>
        ),
      )}
    </Stack>
  )
}

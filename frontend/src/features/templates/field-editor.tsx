import { Card, CardBody, Field, Input, Stack, Switch, Text, Textarea } from 'libpersonal-ui'

import type { TemplateField } from './api'

const DATA_TYPES: Record<TemplateField['data_type'], string> = {
  date: 'Data',
  long_text: 'Texto longo',
  number: 'Número',
  text: 'Texto',
}

interface FieldEditorProps {
  error?: string
  field: TemplateField
  onToggleKind: (kind: TemplateField['kind']) => void
  onValueChange: (patch: Partial<TemplateField>) => void
}

/** Edição de um campo: alterna fixo/variável e mostra o valor (fixo) ou a instrução para a IA (variável). */
export function FieldEditor({ error, field, onToggleKind, onValueChange }: FieldEditorProps) {
  const variable = field.kind === 'variable'

  return (
    <Card>
      <CardBody>
        <Stack gap={2}>
          <Text>
            <strong>{field.label}</strong> · {DATA_TYPES[field.data_type]}
          </Text>
          <Switch
            checked={variable}
            label={`Variável: ${field.label}`}
            onChange={(event) => onToggleKind(event.target.checked ? 'variable' : 'fixed')}
          />
          {variable ? (
            <Field error={error} label={`Instrução para a IA: ${field.label}`}>
              <Textarea
                onChange={(event) => onValueChange({ instruction: event.target.value })}
                value={field.instruction ?? ''}
              />
            </Field>
          ) : (
            <Field error={error} label={`Valor: ${field.label}`}>
              <Input autoComplete="off" onChange={(event) => onValueChange({ value: event.target.value })} value={field.value ?? ''} />
            </Field>
          )}
        </Stack>
      </CardBody>
    </Card>
  )
}

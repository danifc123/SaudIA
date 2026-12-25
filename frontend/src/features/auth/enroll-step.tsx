import { Alert, Button, CodeInput, Field, Form, FormActions, QrCode, Stack, Text } from 'libpersonal-ui'
import { useState } from 'react'
import type { FormEvent } from 'react'

import type { Enrollment } from './api'
import { CODE_LENGTH } from './constants'

interface EnrollStepProps {
  enrollment: Enrollment
  error: string | null
  onSubmit: (code: string) => void
  pending: boolean
}


/** Cadastro do 2FA: QR code (e o segredo em texto como alternativa) e confirmação com o código do aplicativo. */
export function EnrollStep({ enrollment, error, onSubmit, pending }: EnrollStepProps) {
  const [code, setCode] = useState('')

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (code.length === CODE_LENGTH) onSubmit(code)
  }

  return (
    <Form onSubmit={handleSubmit}>
      <Text>Leia o QR Code com um aplicativo autenticador e informe o código de 6 dígitos que ele mostrar.</Text>
      <Stack gap={2}>
        <QrCode label="QR Code para cadastrar o aplicativo autenticador" value={enrollment.otpauthUri} />
        <Text variant="small">
          Sem câmera? Digite esta chave no aplicativo: <code>{enrollment.secret}</code>
        </Text>
      </Stack>
      {error && <Alert tone="danger">{error}</Alert>}
      <Field label="Código do aplicativo" required>
        <CodeInput length={CODE_LENGTH} onChange={setCode} value={code} />
      </Field>
      <FormActions>
        <Button block disabled={pending} loading={pending} type="submit">
          Confirmar
        </Button>
      </FormActions>
    </Form>
  )
}

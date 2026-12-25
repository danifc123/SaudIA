import { Alert, Button, CodeInput, Field, Form, FormActions, Input } from 'libpersonal-ui'
import { useState } from 'react'
import type { FormEvent } from 'react'

import { CODE_LENGTH } from './constants'

interface VerifyStepProps {
  error: string | null
  onRestart: () => void
  onSubmit: (code: string) => void
  pending: boolean
}


/** Verificação do 2FA no login: código do aplicativo, com a alternativa de um código de recuperação. */
export function VerifyStep({ error, onRestart, onSubmit, pending }: VerifyStepProps) {
  const [code, setCode] = useState('')
  const [useRecovery, setUseRecovery] = useState(false)

  function toggleMode() {
    setCode('')
    setUseRecovery((current) => !current)
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const ready = useRecovery ? code.trim().length > 0 : code.length === CODE_LENGTH
    if (ready) onSubmit(code.trim())
  }

  return (
    <Form onSubmit={handleSubmit}>
      {error && <Alert tone="danger">{error}</Alert>}
      {useRecovery ? (
        <Field label="Código de recuperação" required>
          <Input autoComplete="off" onChange={(e) => setCode(e.target.value)} spellCheck={false} value={code} />
        </Field>
      ) : (
        <Field label="Código do aplicativo" required>
          <CodeInput length={CODE_LENGTH} onChange={setCode} value={code} />
        </Field>
      )}
      <FormActions>
        <Button block disabled={pending} loading={pending} type="submit">
          Verificar
        </Button>
      </FormActions>
      <Button onClick={toggleMode} variant="ghost">
        {useRecovery ? 'Usar o código do aplicativo' : 'Usar um código de recuperação'}
      </Button>
      <Button onClick={onRestart} variant="ghost">
        Voltar ao login
      </Button>
    </Form>
  )
}

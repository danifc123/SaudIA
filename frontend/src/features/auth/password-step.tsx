import { Alert, Button, Field, Form, FormActions, Input } from 'libpersonal-ui'
import { useState } from 'react'
import type { FormEvent } from 'react'

interface PasswordStepProps {
  error: string | null
  onSubmit: (newPassword: string) => void
  pending: boolean
}

const MISMATCH_MESSAGE = 'As senhas não conferem.'

/** Troca obrigatória da senha provisória, com confirmação. O motivo de uma senha fraca vem do backend. */
export function PasswordStep({ error, onSubmit, pending }: PasswordStepProps) {
  const [password, setPassword] = useState('')
  const [confirmation, setConfirmation] = useState('')
  const [mismatch, setMismatch] = useState(false)

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (!password) return
    if (password !== confirmation) {
      setMismatch(true)
      return
    }
    setMismatch(false)
    onSubmit(password)
  }

  return (
    <Form onSubmit={handleSubmit}>
      {error && <Alert tone="danger">{error}</Alert>}
      <Field label="Nova senha" required>
        <Input autoComplete="new-password" onChange={(e) => setPassword(e.target.value)} type="password" value={password} />
      </Field>
      <Field error={mismatch ? MISMATCH_MESSAGE : undefined} label="Confirmar nova senha" required>
        <Input
          autoComplete="new-password"
          onChange={(e) => setConfirmation(e.target.value)}
          type="password"
          value={confirmation}
        />
      </Field>
      <FormActions>
        <Button block disabled={pending} loading={pending} type="submit">
          Salvar nova senha
        </Button>
      </FormActions>
    </Form>
  )
}

import { Alert, Button, Field, Form, FormActions, Input } from 'libpersonal-ui'
import { useState } from 'react'
import type { FormEvent } from 'react'

interface CredentialsStepProps {
  error: string | null
  onSubmit: (email: string, password: string) => void
  pending: boolean
}

/** Primeira etapa: e-mail e senha. Qualquer erro vem como mensagem genérica, sem apontar o campo. */
export function CredentialsStep({ error, onSubmit, pending }: CredentialsStepProps) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (!email.trim() || !password) return
    onSubmit(email.trim(), password)
  }

  return (
    <Form onSubmit={handleSubmit}>
      {error && <Alert tone="danger">{error}</Alert>}
      <Field label="E-mail" required>
        <Input autoComplete="username" name="email" onChange={(e) => setEmail(e.target.value)} type="email" value={email} />
      </Field>
      <Field label="Senha" required>
        <Input
          autoComplete="current-password"
          name="password"
          onChange={(e) => setPassword(e.target.value)}
          type="password"
          value={password}
        />
      </Field>
      <FormActions>
        <Button block disabled={pending} loading={pending} type="submit">
          Entrar
        </Button>
      </FormActions>
    </Form>
  )
}

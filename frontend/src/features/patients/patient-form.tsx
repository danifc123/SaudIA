import { Alert, Button, Field, Form, FormActions, Input } from 'libpersonal-ui'
import { useState } from 'react'
import type { FormEvent } from 'react'

import type { PatientInput } from './api'

const NAME_MAX = 200
const IDENTIFICATION_MAX = 20

export interface PatientFormValues {
  birthDate: string
  identificationNumber: string
  name: string
}

interface PatientFormProps {
  /** Erro do servidor já traduzido (409, 422 ou genérico); os dados digitados permanecem. */
  error: string | null
  initialValues?: PatientFormValues
  onCancel: () => void
  onSubmit: (input: PatientInput) => void
  pending: boolean
}

const EMPTY: PatientFormValues = { birthDate: '', identificationNumber: '', name: '' }

/** Data de hoje (fuso local) como AAAA-MM-DD, para comparar com o valor do campo de data. */
function todayIso(): string {
  const now = new Date()
  const month = String(now.getMonth() + 1).padStart(2, '0')
  const day = String(now.getDate()).padStart(2, '0')
  return `${now.getFullYear()}-${month}-${day}`
}

/** Formulário de paciente (cadastro e edição): valida nome e data antes de enviar e devolve nulos para campos vazios. */
export function PatientForm({ error, initialValues = EMPTY, onCancel, onSubmit, pending }: PatientFormProps) {
  const [values, setValues] = useState(initialValues)
  const [nameError, setNameError] = useState<string | null>(null)
  const [dateError, setDateError] = useState<string | null>(null)

  /** Atualiza um campo do formulário; não devolve nada. */
  function change(field: keyof PatientFormValues, value: string) {
    setValues((current) => ({ ...current, [field]: value }))
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const name = values.name.trim()
    const invalidName = name ? null : 'Informe o nome do paciente.'
    const invalidDate = values.birthDate > todayIso() ? 'A data de nascimento não pode ser futura.' : null
    setNameError(invalidName)
    setDateError(invalidDate)
    if (invalidName || invalidDate) return

    onSubmit({
      birth_date: values.birthDate || null,
      identification_number: values.identificationNumber.trim() || null,
      name,
    })
  }

  return (
    <Form onSubmit={handleSubmit}>
      {error && <Alert tone="danger">{error}</Alert>}
      <Field error={nameError} label="Nome" required>
        <Input
          autoComplete="off"
          maxLength={NAME_MAX}
          name="name"
          onChange={(e) => change('name', e.target.value)}
          value={values.name}
        />
      </Field>
      <Field hint="Opcional. Use para diferenciar pacientes com o mesmo nome." label="Número de identificação">
        <Input
          autoComplete="off"
          maxLength={IDENTIFICATION_MAX}
          name="identificationNumber"
          onChange={(e) => change('identificationNumber', e.target.value)}
          value={values.identificationNumber}
        />
      </Field>
      <Field error={dateError} label="Data de nascimento">
        <Input
          autoComplete="off"
          max={todayIso()}
          name="birthDate"
          onChange={(e) => change('birthDate', e.target.value)}
          type="date"
          value={values.birthDate}
        />
      </Field>
      <FormActions>
        <Button onClick={onCancel} variant="ghost">
          Cancelar
        </Button>
        <Button disabled={pending} loading={pending} type="submit">
          Salvar
        </Button>
      </FormActions>
    </Form>
  )
}

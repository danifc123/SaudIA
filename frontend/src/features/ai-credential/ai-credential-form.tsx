import { Alert, Button, Field, Form, FormActions, Input, Select } from 'libpersonal-ui'
import { useState } from 'react'
import type { FormEvent } from 'react'

import type { AiCredentialInput } from './api'

const PROVIDERS = [
  { label: 'Anthropic (Claude)', value: 'anthropic' },
  { label: 'Google (Gemini)', value: 'gemini' },
  { label: 'OpenAI', value: 'openai' },
  { label: 'Compatível com OpenAI', value: 'openai_compatible' },
]

export interface AiCredentialFormValues {
  baseUrl: string
  model: string
  provider: string
}

interface AiCredentialFormProps {
  /** Erro do servidor já traduzido; os dados digitados permanecem. */
  error: string | null
  initialValues?: AiCredentialFormValues
  /** Devolve true quando o servidor aceitou; só então a chave é esvaziada. */
  onSubmit: (input: AiCredentialInput) => Promise<boolean>
  pending: boolean
}

const EMPTY: AiCredentialFormValues = { baseUrl: '', model: '', provider: PROVIDERS[0].value }

/**
 * Formulário da credencial. A chave vive só no estado do formulário até o envio e é esvaziada
 * depois de salvar com sucesso; nunca é preenchida de volta pela tela.
 */
export function AiCredentialForm({ error, initialValues = EMPTY, onSubmit, pending }: AiCredentialFormProps) {
  const [values, setValues] = useState(initialValues)
  const [apiKey, setApiKey] = useState('')
  const [modelError, setModelError] = useState<string | null>(null)
  const [keyError, setKeyError] = useState<string | null>(null)

  /** Atualiza um campo de texto do formulário; não devolve nada. */
  function change(field: keyof AiCredentialFormValues, value: string) {
    setValues((current) => ({ ...current, [field]: value }))
  }

  /** Valida e envia; esvazia a chave só depois de salvar. */
  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const model = values.model.trim()
    const invalidModel = model ? null : 'Informe o modelo.'
    const invalidKey = apiKey.trim() ? null : 'Informe a chave de API.'
    setModelError(invalidModel)
    setKeyError(invalidKey)
    if (invalidModel || invalidKey) return

    const saved = await onSubmit({
      api_key: apiKey.trim(),
      base_url: values.baseUrl.trim() || null,
      model,
      provider: values.provider,
    })
    if (saved) setApiKey('')
  }

  return (
    <Form onSubmit={(event) => void handleSubmit(event)}>
      {error && <Alert tone="danger">{error}</Alert>}
      <Field label="Provedor" required>
        <Select name="provider" onChange={(e) => change('provider', e.target.value)} value={values.provider}>
          {PROVIDERS.map((provider) => (
            <option key={provider.value} value={provider.value}>
              {provider.label}
            </option>
          ))}
        </Select>
      </Field>
      <Field error={modelError} label="Modelo" required>
        <Input autoComplete="off" name="model" onChange={(e) => change('model', e.target.value)} value={values.model} />
      </Field>
      <Field error={keyError} hint="A chave é guardada criptografada e nunca é exibida de volta." label="Chave de API" required>
        <Input
          autoComplete="off"
          name="apiKey"
          onChange={(e) => setApiKey(e.target.value)}
          type="password"
          value={apiKey}
        />
      </Field>
      <Field hint="Só para provedores compatíveis com OpenAI hospedados por você." label="Endereço base (opcional)">
        <Input
          autoComplete="off"
          name="baseUrl"
          onChange={(e) => change('baseUrl', e.target.value)}
          value={values.baseUrl}
        />
      </Field>
      <FormActions>
        <Button disabled={pending} loading={pending} type="submit">
          Salvar
        </Button>
      </FormActions>
    </Form>
  )
}

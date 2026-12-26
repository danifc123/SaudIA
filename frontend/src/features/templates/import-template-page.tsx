import { Alert, Button, Checkbox, Container, Field, FileInput, Form, FormActions, Input, PageHeader, Stack, useToast } from 'libpersonal-ui'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { useNavigate } from 'react-router'

import { describeImportError, type ImportFailure } from './import-error'
import { useImportTemplate } from './use-templates'

const NAME_MAX = 120
const MAX_PDF_BYTES = 10 * 1024 * 1024

/** Valida o arquivo no navegador (só conveniência: o servidor confere o conteúdo de verdade). */
function validateFile(file: File | null): string | null {
  if (!file) return 'Escolha o PDF do modelo.'
  const isPdf = file.type === 'application/pdf' || file.name.toLowerCase().endsWith('.pdf')
  if (!isPdf) return 'O arquivo precisa ser um PDF.'
  if (file.size > MAX_PDF_BYTES) return 'O PDF não pode passar de 10 MB.'
  return null
}

/** Importação do PDF do modelo: nome, arquivo e a declaração de que não há dado de paciente. */
export function ImportTemplatePage() {
  const navigate = useNavigate()
  const { toast } = useToast()
  const importation = useImportTemplate()
  const [name, setName] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const [declared, setDeclared] = useState(false)
  const [nameError, setNameError] = useState<string | null>(null)
  const [fileError, setFileError] = useState<string | null>(null)
  const [declarationError, setDeclarationError] = useState<string | null>(null)
  const [failure, setFailure] = useState<ImportFailure | null>(null)

  /** Valida nome, PDF e declaração; envia a importação e abre a tela de acompanhamento. */
  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    const trimmed = name.trim()
    const invalidName = trimmed ? null : 'Informe o nome do modelo.'
    const invalidFile = validateFile(file)
    const invalidDeclaration = declared ? null : 'Marque a declaração para continuar.'
    setNameError(invalidName)
    setFileError(invalidFile)
    setDeclarationError(invalidDeclaration)
    setFailure(null)
    if (invalidName || invalidFile || invalidDeclaration || !file) return

    try {
      const accepted = await importation.mutateAsync({ declaration: declared, file, name: trimmed })
      toast({ title: 'Importação iniciada', tone: 'success' })
      void navigate(`/modelos/${accepted.template_id}`)
    } catch (error) {
      setFailure(describeImportError(error))
    }
  }

  return (
    <Container>
      <Stack gap={4}>
        <PageHeader
          description="Envie o PDF do seu modelo de laudo. A IA monta o modelo para você revisar."
          title="Importar modelo"
        />
        <Form onSubmit={(event) => void handleSubmit(event)}>
          {failure?.kind === 'message' && <Alert tone="danger">{failure.message}</Alert>}
          {failure?.kind === 'credential' && (
            <Alert tone="warning">
              <Stack gap={2}>
                <span>Cadastre a credencial de IA antes de importar um modelo.</span>
                <Button onClick={() => void navigate('/configuracoes/ia')} variant="outline">
                  Cadastrar credencial de IA
                </Button>
              </Stack>
            </Alert>
          )}
          <Field error={nameError} label="Nome do modelo" required>
            <Input autoComplete="off" maxLength={NAME_MAX} name="name" onChange={(e) => setName(e.target.value)} value={name} />
          </Field>
          <Field
            error={fileError}
            hint="PDF de até 10 MB e 10 páginas, sem dado de paciente."
            label="Arquivo PDF"
            required
          >
            <FileInput
              accept="application/pdf,.pdf"
              file={file}
              onChange={(chosen) => {
                setFile(chosen)
                setFileError(chosen ? validateFile(chosen) : null)
              }}
            />
          </Field>
          <Stack gap={1}>
            <Checkbox
              checked={declared}
              label="Declaro que o PDF não contém dado de paciente."
              onChange={(e) => setDeclared(e.target.checked)}
            />
            {declarationError && <Alert tone="danger">{declarationError}</Alert>}
          </Stack>
          <FormActions>
            <Button onClick={() => void navigate('/modelos')} type="button" variant="ghost">
              Cancelar
            </Button>
            <Button disabled={importation.isPending} loading={importation.isPending} type="submit">
              Importar
            </Button>
          </FormActions>
        </Form>
      </Stack>
    </Container>
  )
}

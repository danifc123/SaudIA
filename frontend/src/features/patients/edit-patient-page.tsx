import { Alert, Button, Container, PageHeader, Row, Skeleton, Stack, useToast } from 'libpersonal-ui'
import { useState } from 'react'
import { useNavigate, useParams } from 'react-router'

import { ApiError } from '../../shared/api/api-error'
import type { Patient, PatientInput } from './api'
import { DeletePatientDialog } from './delete-patient-dialog'
import { PatientForm } from './patient-form'
import { describeSaveError } from './save-error'
import { usePatientActions } from './use-patient-actions'
import { usePatient, useUpdatePatient } from './use-patients'

/** Edição de paciente. 404 (inexistente ou de outro profissional) vira "não encontrado", sem distinção. */
export function EditPatientPage() {
  const { id = '' } = useParams()
  const navigate = useNavigate()
  const patient = usePatient(id)
  const backToList = () => void navigate('/pacientes')

  if (patient.isPending) {
    return (
      <Container>
        <div aria-label="Carregando paciente" role="status">
          <Skeleton height="12rem" />
        </div>
      </Container>
    )
  }

  if (patient.error instanceof ApiError && patient.error.status === 404) {
    return (
      <Container>
        <Stack gap={3}>
          <Alert tone="warning">Paciente não encontrado.</Alert>
          <Button onClick={backToList} variant="outline">
            Voltar à lista
          </Button>
        </Stack>
      </Container>
    )
  }

  if (patient.isError) {
    return (
      <Container>
        <Stack gap={3}>
          <Alert tone="danger">Não foi possível carregar o paciente.</Alert>
          <Button onClick={() => void patient.refetch()} variant="outline">
            Tentar de novo
          </Button>
        </Stack>
      </Container>
    )
  }

  return <EditPatientForm onBack={backToList} patient={patient.data} />
}

interface EditPatientFormProps {
  onBack: () => void
  patient: Patient
}

function EditPatientForm({ onBack, patient }: EditPatientFormProps) {
  const { toast } = useToast()
  const update = useUpdatePatient()
  const actions = usePatientActions()
  const [error, setError] = useState<string | null>(null)
  const [confirmingDelete, setConfirmingDelete] = useState(false)
  const archived = patient.archived_at !== null

  async function handleArchiveToggle() {
    const done = archived ? await actions.unarchive(patient.id) : await actions.archive(patient.id)
    if (done) onBack()
  }

  async function handleDelete() {
    const done = await actions.remove(patient.id)
    setConfirmingDelete(false)
    if (done) onBack()
  }

  async function handleSubmit(input: PatientInput) {
    setError(null)
    try {
      await update.mutateAsync({ changes: input, id: patient.id })
    } catch (failure) {
      setError(describeSaveError(failure))
      return
    }
    toast({ title: 'Paciente atualizado', tone: 'success' })
    onBack()
  }

  return (
    <Container>
      <Stack gap={4}>
        <PageHeader
          actions={
            <Row gap={2}>
              <Button disabled={actions.isBusy} onClick={() => void handleArchiveToggle()} variant="outline">
                {archived ? 'Desarquivar paciente' : 'Arquivar paciente'}
              </Button>
              {archived && (
                <Button disabled={actions.isBusy} onClick={() => setConfirmingDelete(true)} variant="danger">
                  Excluir paciente
                </Button>
              )}
            </Row>
          }
          title="Editar paciente"
        />
        <PatientForm
          error={error}
          initialValues={{
            birthDate: patient.birth_date ?? '',
            identificationNumber: patient.identification_number ?? '',
            name: patient.name,
          }}
          onCancel={onBack}
          onSubmit={(input) => void handleSubmit(input)}
          pending={update.isPending}
        />
      </Stack>
      <DeletePatientDialog
        onCancel={() => setConfirmingDelete(false)}
        onConfirm={() => void handleDelete()}
        patient={confirmingDelete ? patient : null}
        pending={actions.isBusy}
      />
    </Container>
  )
}

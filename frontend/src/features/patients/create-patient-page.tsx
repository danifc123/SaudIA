import { Container, PageHeader, Stack, useToast } from 'libpersonal-ui'
import { useState } from 'react'
import { useNavigate } from 'react-router'

import type { PatientInput } from './api'
import { PatientForm } from './patient-form'
import { describeSaveError } from './save-error'
import { useCreatePatient } from './use-patients'

/** Cadastro de paciente. O aviso de sucesso não cita o nome. */
export function CreatePatientPage() {
  const navigate = useNavigate()
  const { toast } = useToast()
  const create = useCreatePatient()
  const [error, setError] = useState<string | null>(null)

  async function handleSubmit(input: PatientInput) {
    setError(null)
    try {
      await create.mutateAsync(input)
    } catch (failure) {
      setError(describeSaveError(failure))
      return
    }
    toast({ title: 'Paciente cadastrado', tone: 'success' })
    void navigate('/pacientes')
  }

  return (
    <Container>
      <Stack gap={4}>
        <PageHeader title="Novo paciente" />
        <PatientForm
          error={error}
          onCancel={() => void navigate('/pacientes')}
          onSubmit={(input) => void handleSubmit(input)}
          pending={create.isPending}
        />
      </Stack>
    </Container>
  )
}

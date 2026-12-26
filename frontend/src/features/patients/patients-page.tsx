import {
  Alert,
  Badge,
  Button,
  Container,
  EmptyState,
  Field,
  Input,
  PageHeader,
  Pagination,
  Row,
  Segmented,
  Skeleton,
  Stack,
  Table,
  Td,
  Th,
} from 'libpersonal-ui'
import { useState } from 'react'
import { useNavigate } from 'react-router'

import { useDebouncedValue } from '../../shared/hooks/use-debounced-value'
import type { Patient } from './api'
import { DeletePatientDialog } from './delete-patient-dialog'
import { formatBirthDate } from './format'
import { usePatientActions } from './use-patient-actions'
import { usePatientList, type PatientView } from './use-patients'

const SEARCH_DELAY_MS = 300
const VIEW_OPTIONS = [
  { label: 'Ativos', value: 'active' },
  { label: 'Arquivados', value: 'archived' },
]

/** Lista de pacientes do profissional: busca por nome, ativos/arquivados e paginação. */
export function PatientsPage() {
  const navigate = useNavigate()
  const [search, setSearch] = useState('')
  const [view, setView] = useState<PatientView>('active')
  const [page, setPage] = useState(1)
  const query = useDebouncedValue(search.trim(), SEARCH_DELAY_MS)
  const list = usePatientList({ page, query, view })
  const actions = usePatientActions()
  const [toDelete, setToDelete] = useState<Patient | null>(null)

  /** Exclui o paciente escolhido no diálogo e fecha o diálogo, com sucesso ou não. */
  async function confirmDelete() {
    if (!toDelete) return
    await actions.remove(toDelete.id)
    setToDelete(null)
  }

  // O texto buscado só vale depois do atraso; sempre que algo que filtra muda, volta à primeira página.
  function handleSearchChange(value: string) {
    setSearch(value)
    setPage(1)
  }

  function handleViewChange(value: string) {
    setView(value === 'archived' ? 'archived' : 'active')
    setPage(1)
  }

  return (
    <Container>
      <Stack gap={4}>
        <PageHeader
          actions={<Button onClick={() => void navigate('/pacientes/novo')}>Novo paciente</Button>}
          title="Pacientes"
        />
        <Stack gap={3}>
          <Segmented label="Situação" onChange={handleViewChange} options={VIEW_OPTIONS} value={view} />
          <Field label="Buscar por nome">
            <Input autoComplete="off" onChange={(e) => handleSearchChange(e.target.value)} type="search" value={search} />
          </Field>
        </Stack>
        <PatientsContent
          busy={actions.isBusy}
          list={list}
          onArchive={(patient) => void actions.archive(patient.id)}
          onCreate={() => void navigate('/pacientes/novo')}
          onDelete={setToDelete}
          onEdit={(patient) => void navigate(`/pacientes/${patient.id}`)}
          onUnarchive={(patient) => void actions.unarchive(patient.id)}
          searching={query !== ''}
        />
        {list.isSuccess && (list.hasNext || page > 1) && (
          <Pagination
            disabled={list.isPlaceholderData}
            hasNext={list.hasNext}
            label="Paginação de pacientes"
            onPageChange={setPage}
            page={page}
          />
        )}
      </Stack>
      <DeletePatientDialog
        onCancel={() => setToDelete(null)}
        onConfirm={() => void confirmDelete()}
        patient={toDelete}
        pending={actions.isBusy}
      />
    </Container>
  )
}

interface PatientsContentProps {
  busy: boolean
  list: ReturnType<typeof usePatientList>
  onArchive: (patient: Patient) => void
  onCreate: () => void
  onDelete: (patient: Patient) => void
  onEdit: (patient: Patient) => void
  onUnarchive: (patient: Patient) => void
  searching: boolean
}

/** Corpo da lista conforme o estado: carregando, erro, vazio ou tabela. */
function PatientsContent({ busy, list, onArchive, onCreate, onDelete, onEdit, onUnarchive, searching }: PatientsContentProps) {
  if (list.isPending) {
    return (
      <div aria-label="Carregando pacientes" role="status">
        <Stack gap={2}>
          <Skeleton height="2rem" />
          <Skeleton height="2rem" />
          <Skeleton height="2rem" />
        </Stack>
      </div>
    )
  }

  if (list.isError) {
    return (
      <Alert tone="danger">
        <Stack gap={2}>
          <span>Não foi possível carregar os pacientes.</span>
          <Button onClick={() => void list.refetch()} variant="outline">
            Tentar de novo
          </Button>
        </Stack>
      </Alert>
    )
  }

  if (list.patients.length === 0) {
    return searching ? (
      <EmptyState title="Nenhum paciente encontrado." />
    ) : (
      <EmptyState
        action={<Button onClick={onCreate}>Cadastrar primeiro paciente</Button>}
        description="Os pacientes que você cadastrar aparecem aqui."
        title="Nenhum paciente por aqui ainda."
      />
    )
  }

  return (
    <Table caption="Pacientes">
      <thead>
        <tr>
          <Th>Nome</Th>
          <Th>Número de identificação</Th>
          <Th>Nascimento</Th>
          <Th>Situação</Th>
          <Th>Ações</Th>
        </tr>
      </thead>
      <tbody>
        {list.patients.map((patient) => (
          <tr key={patient.id}>
            <Td>{patient.name}</Td>
            <Td>{patient.identification_number ?? '—'}</Td>
            <Td>{formatBirthDate(patient.birth_date)}</Td>
            <Td>
              <Badge tone={patient.archived_at ? 'neutral' : 'success'}>{patient.archived_at ? 'Arquivado' : 'Ativo'}</Badge>
            </Td>
            <Td>
              <Row gap={2}>
                <Button aria-label={`Editar ${patient.name}`} disabled={busy} onClick={() => onEdit(patient)} size="sm" variant="ghost">
                  Editar
                </Button>
                {patient.archived_at ? (
                  <>
                    <Button aria-label={`Desarquivar ${patient.name}`} disabled={busy} onClick={() => onUnarchive(patient)} size="sm" variant="outline">
                      Desarquivar
                    </Button>
                    <Button aria-label={`Excluir ${patient.name}`} disabled={busy} onClick={() => onDelete(patient)} size="sm" variant="danger">
                      Excluir
                    </Button>
                  </>
                ) : (
                  <Button aria-label={`Arquivar ${patient.name}`} disabled={busy} onClick={() => onArchive(patient)} size="sm" variant="outline">
                    Arquivar
                  </Button>
                )}
              </Row>
            </Td>
          </tr>
        ))}
      </tbody>
    </Table>
  )
}

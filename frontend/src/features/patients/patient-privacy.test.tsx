import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { clearSession } from '../../shared/session/session-store'
import { jsonResponse } from '../../test/http'
import { makePatient, renderRoutes, stubApi } from '../../test/patients'
import { CreatePatientPage } from './create-patient-page'
import { EditPatientPage } from './edit-patient-page'
import { PatientsPage } from './patients-page'

const NOME = 'Paciente Fictício 1'
const routes = [
  { path: '/pacientes', element: <PatientsPage /> },
  { path: '/pacientes/novo', element: <CreatePatientPage /> },
  { path: '/pacientes/:id', element: <EditPatientPage /> },
]

let consoleSpies: Array<ReturnType<typeof vi.spyOn>>

beforeEach(() => {
  consoleSpies = (['log', 'info', 'warn', 'error', 'debug'] as const).map((method) =>
    vi.spyOn(console, method).mockImplementation(() => undefined),
  )
})

afterEach(() => {
  consoleSpies.forEach((spy) => spy.mockRestore())
  clearSession()
  vi.unstubAllGlobals()
})

describe('Privacidade das telas de pacientes', () => {
  it('deveria_nao_gravar_dado_de_paciente_no_console_nem_no_armazenamento_nem_no_titulo_nem_na_url', async () => {
    // Arrange
    const tituloAntes = document.title
    let archivado = false
    stubApi((_url, init) => {
      if (init.method === 'DELETE') return new Response(null, { status: 204 })
      const paciente = makePatient(1, {
        archived_at: archivado ? '2026-01-01T00:00:00Z' : null,
        birth_date: '2015-03-09',
        identification_number: '0123',
      })
      if (init.method === 'POST') {
        archivado = true
        return jsonResponse(200, paciente)
      }
      return jsonResponse(200, [paciente])
    })
    const { router } = renderRoutes(routes, '/pacientes')
    await screen.findByText(NOME)

    // Act
    fireEvent.change(screen.getByLabelText('Buscar por nome'), { target: { value: 'fictício' } })
    await waitFor(() => expect(screen.getByText(NOME)).toBeInTheDocument())
    fireEvent.click(screen.getByRole('button', { name: `Arquivar ${NOME}` }))
    await screen.findByText('Paciente arquivado')
    fireEvent.click(screen.getByRole('button', { name: 'Arquivados' }))
    fireEvent.click(await screen.findByRole('button', { name: `Excluir ${NOME}` }))
    fireEvent.click(within(await screen.findByRole('dialog')).getByRole('button', { name: 'Excluir' }))
    await screen.findByText('Paciente excluído')

    // Assert
    consoleSpies.forEach((spy) => expect(spy).not.toHaveBeenCalled())
    expect(localStorage.length).toBe(0)
    expect(sessionStorage.length).toBe(0)
    expect(document.title).toBe(tituloAntes)
    expect(router.state.location.pathname + router.state.location.search).toBe('/pacientes')
  })

  it('deveria_usar_so_o_identificador_tecnico_na_url_da_edicao', async () => {
    // Arrange
    stubApi(() => jsonResponse(200, [makePatient(1)]))
    const { router } = renderRoutes(routes, '/pacientes')
    const botao = await screen.findByRole('button', { name: `Editar ${NOME}` })

    // Act
    fireEvent.click(botao)

    // Assert
    await screen.findByRole('heading', { name: 'Editar paciente' })
    expect(router.state.location.pathname).toBe('/pacientes/id-1')
    expect(router.state.location.pathname).not.toContain('Fict')
  })
})

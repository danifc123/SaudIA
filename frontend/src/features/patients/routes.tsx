import type { RouteObject } from 'react-router'

import { CreatePatientPage } from './create-patient-page'
import { EditPatientPage } from './edit-patient-page'
import { PatientsPage } from './patients-page'

/** Rotas de pacientes (só do profissional). O roteador da aplicação as agrega sob a guarda de papel. */
export const patientRoutes: RouteObject[] = [
  { path: '/pacientes', element: <PatientsPage /> },
  { path: '/pacientes/novo', element: <CreatePatientPage /> },
  { path: '/pacientes/:id', element: <EditPatientPage /> },
]

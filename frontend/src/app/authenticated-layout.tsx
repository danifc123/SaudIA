import { AppShell, Button, Sidebar, Text, Topbar } from 'libpersonal-ui'
import { Outlet, useNavigate } from 'react-router'

import { logout } from '../features/auth/api'

/** Casca da área autenticada: menu lateral (vazio por ora), barra superior com saudação neutra e "Sair". */
export function AuthenticatedLayout() {
  const navigate = useNavigate()

  async function handleLogout() {
    const done = logout()
    void navigate('/entrar', { replace: true })
    await done
  }

  return (
    <AppShell
      sidebar={<Sidebar brand="SaudIA" groups={[]} label="Menu principal" toggleable={false} />}
      storageKey={null}
      topbar={
        <Topbar
          actions={
            <Button onClick={handleLogout} variant="ghost">
              Sair
            </Button>
          }
        >
          <Text>Bem-vindo ao SaudIA</Text>
        </Topbar>
      }
    >
      <Outlet />
    </AppShell>
  )
}

import { AppShell, Button, Sidebar, Text, Topbar } from 'libpersonal-ui'
import { Outlet, useLocation, useNavigate } from 'react-router'

import { logout } from '../features/auth/api'
import { useRole } from '../shared/session/use-session'
import { itemsForRole } from './navigation'

/** Casca da área autenticada: menu lateral conforme o papel, barra superior com saudação neutra e "Sair". */
export function AuthenticatedLayout() {
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const role = useRole()
  const groups = [
    {
      id: 'main',
      items: itemsForRole(role).map((item) => ({
        current: pathname === item.path || pathname.startsWith(`${item.path}/`),
        href: item.path,
        id: item.id,
        label: item.label,
        onClick: (event: { preventDefault: () => void }) => {
          event.preventDefault()
          void navigate(item.path)
        },
      })),
    },
  ]

  async function handleLogout() {
    const done = logout()
    void navigate('/entrar', { replace: true })
    await done
  }

  return (
    <AppShell
      sidebar={<Sidebar brand="SaudIA" groups={groups} label="Menu principal" toggleable={false} />}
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

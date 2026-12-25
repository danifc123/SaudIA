import type { ReactNode } from 'react'
import { ThemeProvider, ToastProvider } from 'libpersonal-ui'

interface AppProvidersProps {
  children: ReactNode
}

/** Tema (marca "clinica") e avisos da libPersonal para toda a aplicação. */
export function AppProviders({ children }: AppProvidersProps) {
  return (
    <ThemeProvider brand="clinica">
      <ToastProvider>{children}</ToastProvider>
    </ThemeProvider>
  )
}

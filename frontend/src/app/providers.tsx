import { QueryClientProvider, type QueryClient } from '@tanstack/react-query'
import { ThemeProvider, ToastProvider } from 'libpersonal-ui'
import { useEffect, useState, type ReactNode } from 'react'

import { bindCacheToSession, createQueryClient } from '../shared/query/query-client'

interface AppProvidersProps {
  children: ReactNode
  /** Cache de dados do servidor; por padrão cria um próprio (útil para injetar nos testes). */
  queryClient?: QueryClient
}

/** Tema (marca "clinica"), avisos da libPersonal e cache de dados, esvaziado quando a sessão termina. */
export function AppProviders({ children, queryClient }: AppProvidersProps) {
  const [client] = useState(() => queryClient ?? createQueryClient())

  useEffect(() => bindCacheToSession(client), [client])

  return (
    <QueryClientProvider client={client}>
      <ThemeProvider brand="clinica">
        <ToastProvider>{children}</ToastProvider>
      </ThemeProvider>
    </QueryClientProvider>
  )
}

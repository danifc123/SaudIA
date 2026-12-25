/** Papéis do sistema, iguais aos do backend (claim `role` do JWT). */
export type Role = 'admin' | 'profissional'

const ROLES: readonly Role[] = ['admin', 'profissional']

interface Session {
  role: Role
  token: string
}

type Listener = () => void

// O access token vive só nesta variável de módulo: nunca vai a localStorage, sessionStorage ou URL.
let session: Session | null = null
// Cresce a cada encerramento de sessão: permite descartar respostas de uma sessão que já acabou.
let generation = 0
const listeners = new Set<Listener>()

/** Lê o papel no payload do JWT (só para exibir; a assinatura é validada pelo backend). Devolve null se inválido. */
function readRole(token: string): Role | null {
  const parts = token.split('.')
  const payload = parts[1]
  if (parts.length !== 3 || !payload) return null
  try {
    const base64 = payload.replace(/-/g, '+').replace(/_/g, '/')
    const claims: unknown = JSON.parse(atob(base64))
    const role = (claims as { role?: unknown } | null)?.role
    return ROLES.find((known) => known === role) ?? null
  } catch {
    return null
  }
}

function notify() {
  listeners.forEach((listener) => listener())
}

/** Guarda o access token em memória. Token malformado equivale a sem sessão. */
export function setAccessToken(token: string): void {
  const role = readRole(token)
  session = role ? { role, token } : null
  notify()
}

/** Descarta a sessão da memória. */
export function clearSession(): void {
  session = null
  generation += 1
  notify()
}

/** Contador de encerramentos de sessão; mudou entre dois instantes = a sessão foi encerrada no intervalo. */
export function getSessionGeneration(): number {
  return generation
}

/** Devolve o access token atual ou null. */
export function getAccessToken(): string | null {
  return session?.token ?? null
}

/** Devolve o papel do usuário logado ou null. */
export function getRole(): Role | null {
  return session?.role ?? null
}

/** Registra um ouvinte de mudanças; devolve a função que o remove. */
export function subscribe(listener: Listener): () => void {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}

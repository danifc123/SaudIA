import { Card, CardBody, Container, Heading } from 'libpersonal-ui'
import { useEffect, useRef } from 'react'
import { useLocation, useNavigate } from 'react-router'

import { CredentialsStep } from './credentials-step'
import { EnrollStep } from './enroll-step'
import { PasswordStep } from './password-step'
import { RecoveryCodesPanel } from './recovery-codes-panel'
import { useLoginFlow } from './use-login-flow'
import { VerifyStep } from './verify-step'

const TITLES = {
  credentials: 'Entrar',
  enroll: 'Configurar verificação em duas etapas',
  password: 'Defina uma nova senha',
  recovery: 'Guarde seus códigos de recuperação',
  verify: 'Verificação em duas etapas',
} as const

// Caminho interno: começa com "/" e não com "//" nem "/\\" (que o navegador trata como outro host).
const INTERNAL_PATH = /^\/(?![/\\])/

/** Rota de origem guardada pelo guard (ou o início) para onde o usuário volta depois de entrar. */
function useDestination(): string {
  const from = (useLocation().state as { from?: unknown } | null)?.from
  return typeof from === 'string' && INTERNAL_PATH.test(from) ? from : '/'
}

/** Tela de acesso: conduz as etapas do login (senha, troca de senha, 2FA) e leva o usuário à área pedida. */
export function LoginPage() {
  const flow = useLoginFlow()
  const navigate = useNavigate()
  const destination = useDestination()
  const card = useRef<HTMLDivElement>(null)
  const firstRender = useRef(true)

  useEffect(() => {
    if (flow.state.step === 'done') void navigate(destination, { replace: true })
  }, [destination, flow.state.step, navigate])

  // A cada troca de etapa o foco vai ao título, para o leitor de tela anunciar onde o usuário está.
  useEffect(() => {
    if (firstRender.current) {
      firstRender.current = false
      return
    }
    card.current?.querySelector('h1')?.focus()
  }, [flow.state.step])

  if (flow.state.step === 'done') return null

  return (
    <Container>
      <Card>
        <CardBody>
          <div ref={card}>
            <Heading level={1} tabIndex={-1}>
              {TITLES[flow.state.step]}
            </Heading>
            {flow.state.step === 'credentials' && (
              <CredentialsStep error={flow.error} onSubmit={flow.submitCredentials} pending={flow.pending} />
            )}
            {flow.state.step === 'password' && (
              <PasswordStep error={flow.error} onSubmit={flow.submitPassword} pending={flow.pending} />
            )}
            {flow.state.step === 'enroll' && (
              <EnrollStep
                enrollment={flow.state.enrollment}
                error={flow.error}
                onSubmit={flow.submitEnrollmentCode}
                pending={flow.pending}
              />
            )}
            {flow.state.step === 'recovery' && (
              <RecoveryCodesPanel codes={flow.state.recoveryCodes} onContinue={flow.finishRecovery} />
            )}
            {flow.state.step === 'verify' && (
              <VerifyStep
                error={flow.error}
                onRestart={flow.restart}
                onSubmit={flow.submitVerification}
                pending={flow.pending}
              />
            )}
          </div>
        </CardBody>
      </Card>
    </Container>
  )
}

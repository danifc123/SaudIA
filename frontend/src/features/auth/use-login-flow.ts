import { useCallback, useRef, useState } from 'react'

import { ApiError } from '../../shared/api/api-error'
import { setAccessToken } from '../../shared/session/session-store'
import { changeRequiredPassword, confirmEnrollment, login, startEnrollment, verifyLogin } from './api'
import type { Challenge, Enrollment } from './api'

const GENERIC_MESSAGE = 'Não foi possível concluir a operação. Tente de novo.'
const INVALID_CODE = 'Código inválido'
const INVALID_CREDENTIALS = 'Credenciais inválidas'
const LOCKED_MESSAGE = 'Acesso bloqueado por um tempo após muitas tentativas. Tente novamente mais tarde.'
const NETWORK_MESSAGE = 'Não foi possível conectar. Verifique sua conexão e tente de novo.'
export const RESTART_MESSAGE = 'Seu acesso expirou. Entre novamente para continuar.'

/** Etapas do login. O token temporário e os dados do 2FA vivem só aqui, em memória, e saem com a etapa. */
export type FlowState =
  | { step: 'credentials' }
  | { step: 'done' }
  | { step: 'enroll'; challengeToken: string; enrollment: Enrollment }
  | { step: 'password'; challengeToken: string }
  | { step: 'recovery'; recoveryCodes: string[] }
  | { step: 'verify'; challengeToken: string }

const CREDENTIALS: FlowState = { step: 'credentials' }

/** Mensagem para uma falha sem tratamento próprio na etapa. */
function fallbackMessage(failure: unknown): string {
  if (failure instanceof ApiError) return failure.status === 429 ? LOCKED_MESSAGE : failure.detail
  return failure instanceof TypeError ? NETWORK_MESSAGE : GENERIC_MESSAGE
}

/** 401 numa etapa de código: o backend não distingue código errado de token expirado. */
function rejectCode(failure: unknown): string {
  return failure instanceof ApiError && failure.status === 401 ? INVALID_CODE : fallbackMessage(failure)
}

/** Máquina de estados do login: leva cada status do backend à etapa certa e descarta segredos ao sair delas. */
export function useLoginFlow() {
  const [state, setState] = useState<FlowState>(CREDENTIALS)
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)
  // Identifica a tentativa em andamento; "voltar ao login" a invalida e a resposta atrasada é descartada.
  const attempt = useRef(0)

  const restart = useCallback(() => {
    attempt.current += 1
    setState(CREDENTIALS)
    setError(null)
    setPending(false)
  }, [])

  /** Executa uma ação da etapa. A ação só aplica o resultado se `isCurrent()` ainda for verdadeiro depois do await. */
  const run = useCallback(
    async (action: (isCurrent: () => boolean) => Promise<void>, onFailure: (failure: unknown) => string) => {
      attempt.current += 1
      const id = attempt.current
      const isCurrent = () => attempt.current === id
      setPending(true)
      setError(null)
      try {
        await action(isCurrent)
      } catch (failure) {
        if (isCurrent()) setError(onFailure(failure))
      } finally {
        if (isCurrent()) setPending(false)
      }
    },
    [],
  )

  const advance = useCallback(async ({ challengeToken, status }: Challenge, isCurrent: () => boolean) => {
    if (status === 'password_change_required') {
      setState({ step: 'password', challengeToken })
    } else if (status === 'mfa_required') {
      setState({ step: 'verify', challengeToken })
    } else {
      const enrollment = await startEnrollment(challengeToken)
      if (isCurrent()) setState({ step: 'enroll', challengeToken, enrollment })
    }
  }, [])

  /** 401 numa etapa sem código: o token temporário expirou ou é inválido, então volta ao login. */
  const restartOnExpiry = useCallback((failure: unknown) => {
    if (failure instanceof ApiError && failure.status === 401) {
      setState(CREDENTIALS)
      return RESTART_MESSAGE
    }
    return fallbackMessage(failure)
  }, [])

  const submitCredentials = useCallback(
    (email: string, password: string) =>
      run(
        async (isCurrent) => {
          const challenge = await login(email, password)
          if (isCurrent()) await advance(challenge, isCurrent)
        },
        (failure) =>
          failure instanceof ApiError && failure.status === 401 ? INVALID_CREDENTIALS : fallbackMessage(failure),
      ),
    [advance, run],
  )

  const submitPassword = useCallback(
    (newPassword: string) => {
      if (state.step !== 'password') return Promise.resolve()
      const { challengeToken } = state
      return run(async (isCurrent) => {
        const challenge = await changeRequiredPassword(challengeToken, newPassword)
        if (isCurrent()) await advance(challenge, isCurrent)
      }, restartOnExpiry)
    },
    [advance, restartOnExpiry, run, state],
  )

  const submitEnrollmentCode = useCallback(
    (code: string) => {
      if (state.step !== 'enroll') return Promise.resolve()
      const { challengeToken } = state
      return run(async (isCurrent) => {
        const { accessToken, recoveryCodes } = await confirmEnrollment(challengeToken, code)
        if (!isCurrent()) return
        setAccessToken(accessToken)
        setState({ step: 'recovery', recoveryCodes })
      }, rejectCode)
    },
    [run, state],
  )

  const submitVerification = useCallback(
    (code: string) => {
      if (state.step !== 'verify') return Promise.resolve()
      const { challengeToken } = state
      return run(async (isCurrent) => {
        const accessToken = await verifyLogin(challengeToken, code)
        if (!isCurrent()) return
        setAccessToken(accessToken)
        setState({ step: 'done' })
      }, rejectCode)
    },
    [run, state],
  )

  /** O usuário confirmou que guardou os códigos: eles saem do estado e o fluxo termina. */
  const finishRecovery = useCallback(() => setState({ step: 'done' }), [])

  return {
    error,
    finishRecovery,
    pending,
    restart,
    state,
    submitCredentials,
    submitEnrollmentCode,
    submitPassword,
    submitVerification,
  }
}

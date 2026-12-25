import { request } from '../../shared/api/client'
import { clearSession } from '../../shared/session/session-store'

/** Etapa pendente após a senha, como o backend informa. */
export type LoginStatus = 'mfa_enrollment_required' | 'mfa_required' | 'password_change_required'

export interface Challenge {
  challengeToken: string
  status: LoginStatus
}

export interface Enrollment {
  otpauthUri: string
  secret: string
}

export interface EnrollmentConfirmed {
  accessToken: string
  recoveryCodes: string[]
}

interface ChallengeBody {
  challenge_token: string
  status: LoginStatus
}

interface SessionBody {
  access_token: string
}

function toChallenge(body: ChallengeBody): Challenge {
  return { challengeToken: body.challenge_token, status: body.status }
}

/** Valida e-mail e senha; devolve a próxima etapa e o token temporário. */
export async function login(email: string, password: string): Promise<Challenge> {
  return toChallenge(await request<ChallengeBody>('POST', '/auth/login', { body: { email, password } }))
}

/** Troca a senha provisória; devolve a etapa seguinte. */
export async function changeRequiredPassword(challengeToken: string, newPassword: string): Promise<Challenge> {
  const body = { challenge_token: challengeToken, new_password: newPassword }
  return toChallenge(await request<ChallengeBody>('POST', '/auth/password/change-required', { body }))
}

/** Inicia o cadastro do 2FA; devolve o segredo e a URI do QR code. */
export async function startEnrollment(challengeToken: string): Promise<Enrollment> {
  const body = await request<{ otpauth_uri: string; secret: string }>('POST', '/auth/2fa/enroll', {
    body: { challenge_token: challengeToken },
  })
  return { otpauthUri: body.otpauth_uri, secret: body.secret }
}

/** Confirma o 2FA com o código do aplicativo; devolve o access token e os códigos de recuperação (exibidos uma vez). */
export async function confirmEnrollment(challengeToken: string, code: string): Promise<EnrollmentConfirmed> {
  const body = await request<SessionBody & { recovery_codes: string[] }>('POST', '/auth/2fa/confirm', {
    body: { challenge_token: challengeToken, code },
  })
  return { accessToken: body.access_token, recoveryCodes: body.recovery_codes }
}

/** Conclui o login com código do aplicativo ou de recuperação; devolve o access token (quem chama abre a sessão). */
export async function verifyLogin(challengeToken: string, code: string): Promise<string> {
  const body = await request<SessionBody>('POST', '/auth/login/2fa', { body: { challenge_token: challengeToken, code } })
  return body.access_token
}

/** Encerra a sessão no backend; a sessão local é descartada mesmo se a chamada falhar. */
export async function logout(): Promise<void> {
  try {
    await request('POST', '/auth/logout')
  } catch {
    // Sem rede ou erro do backend: o descarte local abaixo é o que importa para o usuário.
  } finally {
    clearSession()
  }
}

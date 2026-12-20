import { SERVICE_APIS } from '../../lib/apiConfig'

export interface AuthenticatedUser {
  id: string
  full_name: string
  email: string
  is_email_verified: boolean
  account_status: string
  created_at: string
}

export interface LoginData {
  access_token: string
  token_type: string
  user: AuthenticatedUser
}

export class AuthApiError extends Error {
  readonly status: number
  readonly code?: string

  constructor(message: string, status: number, code?: string) {
    super(message)
    this.name = 'AuthApiError'
    this.status = status
    this.code = code
  }
}

let accessToken: string | null = null
let refreshInFlight: Promise<LoginData> | null = null

type ErrorResponse = {
  detail?: { code?: string; message?: string } | string
  message?: string
}

function errorFromPayload(payload: ErrorResponse | null, status: number): AuthApiError {
  const detail = payload?.detail
  const message = typeof detail === 'object' ? detail.message : typeof detail === 'string' ? detail : payload?.message
  const code = typeof detail === 'object' ? detail.code : undefined
  return new AuthApiError(message || 'Something went wrong. Please try again.', status, code)
}

async function request<T>(path: string, body: Record<string, string> = {}): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${SERVICE_APIS.identityApi.baseUrl}/api/v1/auth${path}`, {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(body),
    })
  } catch {
    throw new AuthApiError('We could not reach the service. Please try again shortly.', 0)
  }

  const payload = (await response.json().catch(() => null)) as T | ErrorResponse | null
  if (!response.ok) throw errorFromPayload(payload as ErrorResponse | null, response.status)
  if (payload === null) throw new AuthApiError('The service returned an invalid response.', 502)
  return payload as T
}

export async function login(email: string, password: string): Promise<LoginData> {
  const result = await request<LoginData>('/login', { email, password })
  accessToken = result.access_token
  return result
}

export async function register(fullName: string, email: string, password: string, confirmPassword: string) {
  const user = await request<AuthenticatedUser>('/register', {
    full_name: fullName,
    email,
    password,
    confirm_password: confirmPassword,
  })
  return {
    user,
    message: 'Your account was created. Check your inbox to verify your email address.',
  }
}

export function resendVerification(email: string) {
  return request<{ message: string }>('/resend-verification', { email })
}

export function verifyEmail(token: string) {
  return request<{ message: string }>('/verify-email', { token })
}

function csrfToken(): string | null {
  const prefix = 'corterie_csrf='
  const cookie = document.cookie.split('; ').find((value) => value.startsWith(prefix))
  return cookie ? decodeURIComponent(cookie.slice(prefix.length)) : null
}

export function refreshSession(): Promise<LoginData> {
  if (refreshInFlight) return refreshInFlight

  const request = (async () => {
    const csrf = csrfToken()
    if (!csrf) throw new AuthApiError('Your session has expired. Please sign in again.', 401)

    let response: Response
    try {
      response = await fetch(`${SERVICE_APIS.identityApi.baseUrl}/api/v1/auth/refresh`, {
        method: 'POST',
        credentials: 'include',
        headers: { Accept: 'application/json', 'X-CSRF-Token': csrf },
      })
    } catch {
      throw new AuthApiError('We could not reach the service. Please try again shortly.', 0)
    }

    const payload = (await response.json().catch(() => null)) as LoginData | ErrorResponse | null
    if (!response.ok || !payload || !('access_token' in payload)) {
      throw errorFromPayload(payload as ErrorResponse | null, response.status)
    }
    accessToken = payload.access_token
    return payload
  })()

  refreshInFlight = request
  void request.then(
    () => { if (refreshInFlight === request) refreshInFlight = null },
    () => { if (refreshInFlight === request) refreshInFlight = null },
  )
  return request
}

export function getAccessToken(): string | null {
  return accessToken
}

export async function logout(): Promise<void> {
  const csrf = csrfToken()
  try {
    await fetch(`${SERVICE_APIS.identityApi.baseUrl}/api/v1/auth/logout`, {
      method: 'POST',
      credentials: 'include',
      headers: { Accept: 'application/json', ...(csrf ? { 'X-CSRF-Token': csrf } : {}) },
    })
  } finally {
    accessToken = null
    refreshInFlight = null
  }
}

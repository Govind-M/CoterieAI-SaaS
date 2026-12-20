import { getAccessToken, refreshSession } from '../auth/authApi'
import { SERVICE_APIS } from '../../lib/apiConfig'

export type InvitationRole = 'ADMIN' | 'MANAGER'
export type InvitationStatus = 'PENDING' | 'ACCEPTED' | 'DECLINED' | 'EXPIRED' | 'REVOKED'
export type PermissionLevel = 'NO_ACCESS' | 'VIEW' | 'MANAGE'

export type Invitation = {
  id: string
  wedding_id: string
  email: string
  intended_role: InvitationRole
  status: InvitationStatus
  expires_at: string
  accepted_at: string | null
  created_at: string
}

export type PendingInvitation = Invitation & {
  wedding: {
    title: string
    bride_name: string
    groom_name: string
    wedding_date: string | null
    location: string | null
  }
}

export type InvitationDecision = {
  invitation_id: string
  wedding_id: string
  status: InvitationStatus
  membership_id: string | null
}

export type WeddingMember = {
  id: string
  wedding_id: string
  user_id: string
  role: InvitationRole
  is_active: boolean
  joined_at: string
}

export type MemberPermissions = {
  membership_id: string
  role: InvitationRole
  stored_permissions: Record<string, PermissionLevel>
  effective_permissions: Record<string, PermissionLevel>
}

export type Pagination = {
  page: number
  limit: number
  total_items: number
  total_pages: number
}

export class InvitationApiError extends Error {
  readonly status: number
  readonly code?: string

  constructor(message: string, status: number, code?: string) {
    super(message)
    this.name = 'InvitationApiError'
    this.status = status
    this.code = code
  }
}

type ApiFailure = {
  detail?: { code?: string; message?: string } | string
  error?: { code?: string; message?: string }
  message?: string
}

type ApiEnvelope<T> = {
  success: boolean
  data: T
  message: string
  meta?: Pagination
}

function errorFromPayload(payload: ApiFailure | null, status: number) {
  const detail = payload?.detail
  const error = payload?.error
  const message = typeof detail === 'object' ? detail.message : typeof detail === 'string' ? detail : error?.message || payload?.message
  const code = typeof detail === 'object' ? detail.code : error?.code
  return new InvitationApiError(message || 'We could not complete this invitation request.', status, code)
}

async function currentAccessToken() {
  const token = getAccessToken()
  if (token) return token
  return (await refreshSession()).access_token
}

async function sendRequest(path: string, method: string, body: object | undefined, idempotencyKey: string | undefined, token: string): Promise<Response> {
  try {
    return await fetch(`${SERVICE_APIS.weddingApi.baseUrl}${path}`, {
      method,
      credentials: 'omit',
      redirect: 'error',
      cache: 'no-store',
      headers: {
        Authorization: `Bearer ${token}`,
        Accept: 'application/json',
        ...(body ? { 'Content-Type': 'application/json' } : {}),
        ...(idempotencyKey ? { 'Idempotency-Key': idempotencyKey } : {}),
      },
      ...(body ? { body: JSON.stringify(body) } : {}),
    })
  } catch {
    throw new InvitationApiError('We could not reach your wedding workspace. Please try again.', 0)
  }
}

async function request<T>(path: string, method = 'GET', body?: object, idempotencyKey?: string): Promise<{ data: T; meta?: Pagination }> {
  let token: string
  try {
    token = await currentAccessToken()
  } catch {
    throw new InvitationApiError('Your session has expired. Please sign in again.', 401)
  }

  let response = await sendRequest(path, method, body, idempotencyKey, token)

  // The access token may have expired while this page was open. Refresh once
  // using the HttpOnly refresh cookie, then replay the identical request.
  if (response.status === 401) {
    try {
      token = (await refreshSession()).access_token
      response = await sendRequest(path, method, body, idempotencyKey, token)
    } catch {
      throw new InvitationApiError('Your session has expired. Please sign in again.', 401)
    }
  }

  const payload = await response.json().catch(() => null) as ApiEnvelope<T> | ApiFailure | null
  if (!response.ok || !payload || !('success' in payload) || !payload.success || !('data' in payload)) {
    throw errorFromPayload(payload as ApiFailure | null, response.status)
  }

  return { data: payload.data, meta: payload.meta }
}

export const invitationApi = {
  listInvitations: (weddingId: string) => request<Invitation[]>(`/api/v1/weddings/${weddingId}/invitations?page=1&limit=100`),
  createInvitation: (weddingId: string, email: string, intendedRole: InvitationRole, idempotencyKey: string) => request<Invitation>(`/api/v1/weddings/${weddingId}/invitations`, 'POST', { email, intended_role: intendedRole }, idempotencyKey),
  resendInvitation: (weddingId: string, invitationId: string, idempotencyKey: string) => request<Invitation>(`/api/v1/weddings/${weddingId}/invitations/${invitationId}/resend`, 'POST', undefined, idempotencyKey),
  revokeInvitation: (weddingId: string, invitationId: string) => request<Invitation>(`/api/v1/weddings/${weddingId}/invitations/${invitationId}`, 'DELETE'),
  acceptInvitation: (token: string) => request<InvitationDecision>(`/api/v1/organiser-invitations/${encodeURIComponent(token)}/accept`, 'POST'),
  declineInvitation: (token: string) => request<InvitationDecision>(`/api/v1/organiser-invitations/${encodeURIComponent(token)}/decline`, 'POST'),
  myPendingInvitations: () => request<PendingInvitation[]>('/api/v1/me/organiser-invitations'),
  acceptMyInvitation: (invitationId: string) => request<InvitationDecision>(`/api/v1/me/organiser-invitations/${invitationId}/accept`, 'POST'),
  declineMyInvitation: (invitationId: string) => request<InvitationDecision>(`/api/v1/me/organiser-invitations/${invitationId}/decline`, 'POST'),
  listMembers: (weddingId: string) => request<WeddingMember[]>(`/api/v1/weddings/${weddingId}/members?page=1&limit=100`),
  changeMemberRole: (weddingId: string, membershipId: string, role: InvitationRole) => request<WeddingMember>(`/api/v1/weddings/${weddingId}/members/${membershipId}`, 'PATCH', { role }),
  removeMember: (weddingId: string, membershipId: string) => request<WeddingMember>(`/api/v1/weddings/${weddingId}/members/${membershipId}`, 'DELETE'),
  memberPermissions: (weddingId: string, membershipId: string) => request<MemberPermissions>(`/api/v1/weddings/${weddingId}/members/${membershipId}/permissions`),
  replaceMemberPermissions: (weddingId: string, membershipId: string, permissions: Record<string, PermissionLevel>) => request<MemberPermissions>(`/api/v1/weddings/${weddingId}/members/${membershipId}/permissions`, 'PUT', { permissions }),
}

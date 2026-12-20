import { SERVICE_APIS } from '../../lib/apiConfig'
import { getAccessToken } from '../auth/authApi'

export type RsvpStatus = 'PENDING' | 'ACCEPTED' | 'DECLINED'

export type GuestHousehold = {
  id: string
  wedding_id: string
  contact_name: string
  email: string | null
  phone_number: string | null
  permitted_attendees: number
  notes: string | null
  created_by_user_id: string
  created_at: string
  updated_at: string
  deleted_at: string | null
  invited_event_ids: string[]
  rsvp: { status: Exclude<RsvpStatus, 'PENDING'>; attendee_count: number; responded_at: string } | null
  invitation: {
    id: string
    status: 'ACTIVE' | 'EXPIRED'
    expires_at: string
    created_at: string
    notification_state: 'PENDING' | 'ENQUEUED' | null
    delivery_attempts: number
    last_delivery_error_code: string | null
  } | null
}

export type GuestInput = {
  contact_name: string
  email?: string | null
  phone_number?: string | null
  permitted_attendees: number
  notes?: string | null
  invited_event_ids: string[]
}

export type GuestListOptions = {
  page?: number
  limit?: number
  search?: string
  event_id?: string
  rsvp_status?: RsvpStatus
  sort_by?: 'contact_name' | 'created_at'
  sort_order?: 'asc' | 'desc'
}

type Envelope<T> = { success?: boolean; data?: T; message?: string; error?: { message?: string } }
type Pagination = { page: number; limit: number; total: number; total_pages: number }

export class GuestsApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(path: string, method = 'GET', body?: object, idempotencyKey?: string): Promise<T> {
  const token = getAccessToken()
  if (!token) throw new GuestsApiError(401, 'Your session has expired. Please sign in again.')

  let response: Response
  try {
    response = await fetch(`${SERVICE_APIS.guestApi.baseUrl}${path}`, {
      method,
      credentials: 'omit',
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
    throw new GuestsApiError(0, 'We could not reach the guest service. Please try again.')
  }

  const payload = await response.json().catch(() => null) as Envelope<T> | null
  if (!response.ok || !payload?.success || !('data' in payload)) {
    throw new GuestsApiError(response.status, payload?.error?.message || payload?.message || 'We could not complete your guest request.')
  }
  return payload.data as T
}

async function listRequest(path: string): Promise<{ data: GuestHousehold[]; meta: Pagination }> {
  const token = getAccessToken()
  if (!token) throw new GuestsApiError(401, 'Your session has expired. Please sign in again.')
  let response: Response
  try {
    response = await fetch(`${SERVICE_APIS.guestApi.baseUrl}${path}`, {
      credentials: 'omit', cache: 'no-store', headers: { Authorization: `Bearer ${token}`, Accept: 'application/json' },
    })
  } catch {
    throw new GuestsApiError(0, 'We could not reach the guest service. Please try again.')
  }
  const payload = await response.json().catch(() => null) as (Envelope<GuestHousehold[]> & { meta?: Pagination }) | null
  if (!response.ok || !payload?.success || !Array.isArray(payload.data) || !payload.meta) {
    throw new GuestsApiError(response.status, payload?.error?.message || payload?.message || 'We could not load guest households.')
  }
  return { data: payload.data, meta: payload.meta }
}

export const guestsApi = {
  list: (weddingId: string, options: GuestListOptions = {}) => {
    const query = new URLSearchParams({
      page: String(options.page || 1), limit: String(options.limit || 12),
      sort_by: options.sort_by || 'contact_name', sort_order: options.sort_order || 'asc',
    })
    if (options.search?.trim()) query.set('search', options.search.trim())
    if (options.event_id) query.set('event_id', options.event_id)
    if (options.rsvp_status) query.set('rsvp_status', options.rsvp_status)
    return listRequest(`/api/v1/weddings/${weddingId}/guests?${query}`)
  },
  create: (weddingId: string, data: GuestInput) => request<GuestHousehold>(`/api/v1/weddings/${weddingId}/guests`, 'POST', data),
  update: (weddingId: string, householdId: string, data: Partial<Omit<GuestInput, 'invited_event_ids'>>) => request<GuestHousehold>(`/api/v1/weddings/${weddingId}/guests/${householdId}`, 'PATCH', data),
  replaceEvents: (weddingId: string, householdId: string, invited_event_ids: string[]) => request<GuestHousehold>(`/api/v1/weddings/${weddingId}/guests/${householdId}/events`, 'PUT', { invited_event_ids }),
  remove: (weddingId: string, householdId: string) => request<{ id: string; deleted: boolean }>(`/api/v1/weddings/${weddingId}/guests/${householdId}`, 'DELETE'),
  createInvitation: (weddingId: string, householdId: string) => request<GuestInvitation>(`/api/v1/weddings/${weddingId}/guests/${householdId}/invitation`, 'POST', undefined, crypto.randomUUID()),
  resendInvitation: (weddingId: string, householdId: string) => request<GuestInvitation>(`/api/v1/weddings/${weddingId}/guests/${householdId}/invitation/resend`, 'POST', undefined, crypto.randomUUID()),
  revokeInvitation: (weddingId: string, householdId: string) => request<{ household_id: string; revoked: boolean }>(`/api/v1/weddings/${weddingId}/guests/${householdId}/invitation`, 'DELETE'),
}

export type GuestInvitation = {
  invitation_id: string
  wedding_id: string
  household_id: string
  contact_name: string
  recipient_email: string | null
  expires_at: string
  notification_state: 'PENDING' | 'ENQUEUED' | null
  invitation_url: string
}

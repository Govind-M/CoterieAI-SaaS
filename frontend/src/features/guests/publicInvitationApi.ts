import { SERVICE_APIS } from '../../lib/apiConfig'

export type PublicInvitation = {
  wedding: { bride_name: string; groom_name: string; title: string; welcome_message: string | null; timezone: string }
  household: { contact_name: string; permitted_attendees: number }
  events: Array<{ id: string; name: string; start_at: string | null; end_at: string | null; venue_name: string | null; formatted_address: string | null }>
  rsvp: { response_status: 'ACCEPTED' | 'DECLINED'; attendee_count: number; responded_at: string } | null
  expires_at: string
  rsvp_submissions_open: boolean
}

export type RsvpResult = { household_id: string; response_status: 'ACCEPTED' | 'DECLINED'; attendee_count: number; responded_at: string; notification_state: 'PENDING' | null }

type Envelope<T> = { success?: boolean; data?: T; message?: string; error?: { message?: string } }

export class PublicInvitationError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${SERVICE_APIS.guestApi.baseUrl}${path}`, {
      cache: 'no-store', credentials: 'omit', ...options,
      headers: { Accept: 'application/json', ...(options.headers || {}) },
    })
  } catch {
    throw new PublicInvitationError(0, 'We could not reach the invitation service. Please try again.')
  }
  const payload = await response.json().catch(() => null) as Envelope<T> | null
  if (!response.ok || !payload?.success || !('data' in payload)) {
    throw new PublicInvitationError(response.status, payload?.error?.message || payload?.message || 'We could not open this invitation.')
  }
  return payload.data as T
}

export const publicInvitationApi = {
  get: (token: string) => request<PublicInvitation>(`/api/v1/guest-invitations/${encodeURIComponent(token)}`),
  rsvp: (token: string, response_status: 'ACCEPTED' | 'DECLINED', attendee_count: number) => request<RsvpResult>(`/api/v1/guest-invitations/${encodeURIComponent(token)}/rsvp`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'Idempotency-Key': crypto.randomUUID() },
    body: JSON.stringify({ response_status, attendee_count }),
  }),
}

import { getAccessToken } from '../auth/authApi'
import { SERVICE_APIS } from '../../lib/apiConfig'

export type WeddingEvent = {
  id: string
  wedding_id: string
  name: string
  description: string | null
  start_at: string | null
  end_at: string | null
  venue_name: string | null
  formatted_address: string | null
  city: string | null
  state: string | null
  postal_code: string | null
  country_code: string | null
  latitude: number | null
  longitude: number | null
  google_place_id: string | null
  dress_code: string | null
  display_order: number
  created_by_user_id: string
  created_at: string
  updated_at: string
  deleted_at: string | null
}

export type EventCreateInput = {
  name: string
  description?: string | null
  start_at?: string | null
  end_at?: string | null
  venue_name?: string | null
  formatted_address?: string | null
  city?: string | null
  state?: string | null
  postal_code?: string | null
  country_code?: string | null
  dress_code?: string | null
  display_order?: number
}

export type EventUpdateInput = Partial<EventCreateInput>

export type EventListOptions = {
  page?: number
  limit?: number
  search?: string
  sort_by?: 'start_at' | 'name' | 'created_at'
  sort_order?: 'asc' | 'desc'
}

export type EventSchedule = {
  id: string
  wedding_id: string
  event_id: string
  title: string
  description: string | null
  start_at: string
  end_at: string | null
  display_order: number
  created_at: string
  updated_at: string
  deleted_at: string | null
}

export type ScheduleInput = {
  title: string
  description?: string | null
  start_at: string
  end_at?: string | null
  display_order?: number
}

type EventListResponse = {
  data: WeddingEvent[]
  meta: { page: number; limit: number; total_items: number; total_pages: number }
}

type ApiEnvelope<T> = { success?: boolean; data?: T; message?: string; error?: { message?: string } }

export class EventsApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(path: string, method = 'GET', body?: object, idempotencyKey?: string): Promise<T> {
  const token = getAccessToken()
  if (!token) throw new EventsApiError(401, 'Your session has expired. Please sign in again.')

  let response: Response
  try {
    response = await fetch(`${SERVICE_APIS.planningApi.baseUrl}${path}`, {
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
    throw new EventsApiError(0, 'We could not reach the planning service. Please try again.')
  }

  const payload = await response.json().catch(() => null) as ApiEnvelope<T> | null
  if (!response.ok || !payload?.success || !('data' in payload)) {
    throw new EventsApiError(response.status, payload?.error?.message || payload?.message || 'We could not complete your event request.')
  }
  return payload.data as T
}

async function requestList<T>(path: string): Promise<{ data: T[]; meta: EventListResponse['meta'] }> {
  const token = getAccessToken()
  if (!token) throw new EventsApiError(401, 'Your session has expired. Please sign in again.')

  let response: Response
  try {
    response = await fetch(`${SERVICE_APIS.planningApi.baseUrl}${path}`, {
      credentials: 'omit',
      cache: 'no-store',
      headers: {
        Authorization: `Bearer ${token}`,
        Accept: 'application/json',
      },
    })
  } catch {
    throw new EventsApiError(0, 'We could not reach the planning service. Please try again.')
  }

  const payload = await response.json().catch(() => null) as (ApiEnvelope<T[]> & { meta?: EventListResponse['meta'] }) | null
  if (!response.ok || !payload?.success || !Array.isArray(payload.data) || !payload.meta) {
    throw new EventsApiError(response.status, payload?.error?.message || payload?.message || 'We could not load your events.')
  }
  return { data: payload.data, meta: payload.meta }
}

export const eventsApi = {
  list: (weddingId: string, options: EventListOptions = {}) => {
    const query = new URLSearchParams({
      page: String(options.page || 1),
      limit: String(options.limit || 10),
      sort_by: options.sort_by || 'start_at',
      sort_order: options.sort_order || 'asc',
    })
    if (options.search?.trim()) query.set('search', options.search.trim())
    return requestList<WeddingEvent>(`/api/v1/weddings/${weddingId}/events?${query}`)
  },
  get: (weddingId: string, eventId: string) => request<WeddingEvent>(`/api/v1/weddings/${weddingId}/events/${eventId}`),
  create: (weddingId: string, data: EventCreateInput, idempotencyKey: string) =>
    request<WeddingEvent>(`/api/v1/weddings/${weddingId}/events`, 'POST', data, idempotencyKey),
  update: (weddingId: string, eventId: string, data: EventUpdateInput) =>
    request<WeddingEvent>(`/api/v1/weddings/${weddingId}/events/${eventId}`, 'PATCH', data),
  remove: (weddingId: string, eventId: string) =>
    request<{ id: string; deleted_at: string }>(`/api/v1/weddings/${weddingId}/events/${eventId}`, 'DELETE'),
  listSchedule: (weddingId: string, eventId: string) =>
    requestList<EventSchedule>(`/api/v1/weddings/${weddingId}/events/${eventId}/schedule?page=1&limit=100`),
  createSchedule: (weddingId: string, eventId: string, data: ScheduleInput, idempotencyKey: string) =>
    request<EventSchedule>(`/api/v1/weddings/${weddingId}/events/${eventId}/schedule`, 'POST', data, idempotencyKey),
  updateSchedule: (weddingId: string, eventId: string, scheduleId: string, data: Partial<ScheduleInput>) =>
    request<EventSchedule>(`/api/v1/weddings/${weddingId}/events/${eventId}/schedule/${scheduleId}`, 'PATCH', data),
  removeSchedule: (weddingId: string, eventId: string, scheduleId: string) =>
    request<{ id: string; deleted_at: string }>(`/api/v1/weddings/${weddingId}/events/${eventId}/schedule/${scheduleId}`, 'DELETE'),
  replaceSchedule: (weddingId: string, eventId: string, items: Array<ScheduleInput & { id: string }>) =>
    request<EventSchedule[]>(`/api/v1/weddings/${weddingId}/events/${eventId}/schedule`, 'PUT', { items }),
}

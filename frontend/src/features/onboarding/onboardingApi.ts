import { getAccessToken } from '../auth/authApi'
import { SERVICE_APIS } from '../../lib/apiConfig'

export type Workspace = { wedding_id: string; role: string; permissions: Record<string, string> }
export type WeddingDetails = {
  id: string
  slug: string
  bride_name: string
  groom_name: string
  date_status: DateStatus
  wedding_date: string | null
  approximate_start_date: string | null
  approximate_end_date: string | null
  primary_location: { name: string; address: string | null } | null
  welcome_message: string | null
  description: string | null
  cover_image_key: string | null
  status: string
}
export type WeddingSettings = {
  timezone: string
  currency_code: string
  date_format: string
  time_format: string
  rsvp_submissions_open: boolean
  default_language: string
  gallery_visibility: string
}
export type WeddingSettingsUpdateInput = Partial<WeddingSettings>
export type WeddingMember = {
  id: string
  wedding_id: string
  user_id: string
  role: 'ADMIN' | 'MANAGER'
  is_active: boolean
  joined_at: string
}
export type WeddingUpdateInput = Partial<Pick<WeddingCreateInput, 'bride_name' | 'groom_name' | 'primary_location' | 'welcome_message' | 'description'>>
export type SetupSession = { id: string; status: string; current_stage: string }
export type DateStatus = 'CONFIRMED' | 'APPROXIMATE' | 'UNDECIDED'
export type WeddingCreateInput = {
  bride_name: string
  groom_name: string
  date_status: DateStatus
  wedding_date: string | null
  approximate_start_date: string | null
  approximate_end_date: string | null
  primary_location: { name: string; address: string | null }
  welcome_message: string | null
  description: string | null
}
export type CreatedWorkspace = { wedding: { id: string }; membership: { id: string; role: string }; settings: Record<string, string | boolean> }

export class OnboardingApiError extends Error {
  readonly status: number
  constructor(status: number, message: string) { super(message); this.name = 'OnboardingApiError'; this.status = status }
}

async function request<T>(path: string, method = 'GET', body?: object, idempotencyKey?: string): Promise<T> {
  const token = getAccessToken()
  if (!token) throw new OnboardingApiError(401, 'Your session has expired. Please sign in again.')
  let response: Response
  try {
    response = await fetch(`${SERVICE_APIS.weddingApi.baseUrl}${path}`, {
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
  } catch { throw new OnboardingApiError(0, 'We could not reach your wedding workspace. Please try again.') }
  const payload = await response.json().catch(() => null) as { success?: boolean; data?: T; message?: string; error?: { message?: string } } | null
  if (!response.ok || !payload?.success || !('data' in payload)) throw new OnboardingApiError(response.status, payload?.error?.message || payload?.message || 'We could not complete your wedding workspace request.')
  return payload.data as T
}

export const onboardingApi = {
  currentWorkspace: () => request<Workspace | null>('/api/v1/me/wedding'),
  createWedding: (data: WeddingCreateInput, idempotencyKey: string) => request<CreatedWorkspace>('/api/v1/weddings', 'POST', data, idempotencyKey),
  startOrResumeAiSetup: () => request<SetupSession>('/api/v1/wedding-setup/sessions', 'POST'),
  weddingDetails: (weddingId: string) => request<WeddingDetails>(`/api/v1/weddings/${weddingId}`),
  updateWedding: (weddingId: string, data: WeddingUpdateInput) => request<WeddingDetails>(`/api/v1/weddings/${weddingId}`, 'PATCH', data),
  weddingSettings: (weddingId: string) => request<WeddingSettings>(`/api/v1/weddings/${weddingId}/settings`),
  updateWeddingSettings: (weddingId: string, data: WeddingSettingsUpdateInput) => request<WeddingSettings>(`/api/v1/weddings/${weddingId}/settings`, 'PATCH', data),
  members: (weddingId: string) => request<WeddingMember[]>(`/api/v1/weddings/${weddingId}/members`),
  taskAssignees: (weddingId: string) => request<WeddingMember[]>(`/api/v1/weddings/${weddingId}/task-assignees`),
}

import { getAccessToken } from '../auth/authApi'
import { SERVICE_APIS } from '../../lib/apiConfig'

export type TaskStatus = 'PENDING' | 'IN_PROGRESS' | 'COMPLETED'
export type TaskPriority = 'LOW' | 'MEDIUM' | 'HIGH'

export type WeddingTask = {
  id: string
  wedding_id: string
  event_id: string | null
  title: string
  description: string | null
  due_date: string | null
  priority: TaskPriority
  status: TaskStatus
  completed_at: string | null
  created_by_user_id: string
  created_at: string
  updated_at: string
  deleted_at: string | null
  event: { id: string; name: string; deleted: boolean } | null
  assignments: Array<{ user_id: string; assigned_by_user_id: string; assigned_at: string }>
}

export type TaskInput = {
  title: string
  description?: string | null
  event_id?: string | null
  due_date?: string | null
  priority?: TaskPriority
  status?: TaskStatus
  assigned_organiser_ids?: string[]
}

export type TaskListOptions = {
  page?: number
  limit?: number
  search?: string
  status?: TaskStatus
  priority?: TaskPriority
  event_id?: string
  assigned_to?: string
  sort_by?: 'due_date' | 'title' | 'created_at'
  sort_order?: 'asc' | 'desc'
}

export class TasksApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

type Envelope<T> = { success?: boolean; data?: T; message?: string; error?: { message?: string } }
type Pagination = { page: number; limit: number; total_items: number; total_pages: number }

async function request<T>(path: string, method = 'GET', body?: object, idempotencyKey?: string): Promise<T> {
  const token = getAccessToken()
  if (!token) throw new TasksApiError(401, 'Your session has expired. Please sign in again.')
  let response: Response
  try {
    response = await fetch(`${SERVICE_APIS.planningApi.baseUrl}${path}`, {
      method, credentials: 'omit', cache: 'no-store',
      headers: { Authorization: `Bearer ${token}`, Accept: 'application/json', ...(body ? { 'Content-Type': 'application/json' } : {}), ...(idempotencyKey ? { 'Idempotency-Key': idempotencyKey } : {}) },
      ...(body ? { body: JSON.stringify(body) } : {}),
    })
  } catch { throw new TasksApiError(0, 'We could not reach the planning service. Please try again.') }
  const payload = await response.json().catch(() => null) as Envelope<T> | null
  if (!response.ok || !payload?.success || !('data' in payload)) throw new TasksApiError(response.status, payload?.error?.message || payload?.message || 'We could not complete your task request.')
  return payload.data as T
}

async function listRequest(path: string): Promise<{ data: WeddingTask[]; meta: Pagination }> {
  const token = getAccessToken()
  if (!token) throw new TasksApiError(401, 'Your session has expired. Please sign in again.')
  let response: Response
  try { response = await fetch(`${SERVICE_APIS.planningApi.baseUrl}${path}`, { credentials: 'omit', cache: 'no-store', headers: { Authorization: `Bearer ${token}`, Accept: 'application/json' } }) }
  catch { throw new TasksApiError(0, 'We could not reach the planning service. Please try again.') }
  const payload = await response.json().catch(() => null) as (Envelope<WeddingTask[]> & { meta?: Pagination }) | null
  if (!response.ok || !payload?.success || !Array.isArray(payload.data) || !payload.meta) throw new TasksApiError(response.status, payload?.error?.message || payload?.message || 'We could not load tasks.')
  return { data: payload.data, meta: payload.meta }
}

export const tasksApi = {
  list: (weddingId: string, options: TaskListOptions = {}) => {
    const query = new URLSearchParams({ page: String(options.page || 1), limit: String(options.limit || 12), sort_by: options.sort_by || 'due_date', sort_order: options.sort_order || 'asc' })
    if (options.search?.trim()) query.set('search', options.search.trim())
    if (options.status) query.set('status', options.status)
    if (options.priority) query.set('priority', options.priority)
    if (options.event_id) query.set('event_id', options.event_id)
    if (options.assigned_to) query.set('assigned_to', options.assigned_to)
    return listRequest(`/api/v1/weddings/${weddingId}/tasks?${query}`)
  },
  get: (weddingId: string, taskId: string) => request<WeddingTask>(`/api/v1/weddings/${weddingId}/tasks/${taskId}`),
  create: (weddingId: string, data: TaskInput, key: string) => request<WeddingTask>(`/api/v1/weddings/${weddingId}/tasks`, 'POST', data, key),
  update: (weddingId: string, taskId: string, data: Partial<TaskInput>) => request<WeddingTask>(`/api/v1/weddings/${weddingId}/tasks/${taskId}`, 'PATCH', data),
  updateMyProgress: (weddingId: string, taskId: string, status: TaskStatus) => request<WeddingTask>(`/api/v1/weddings/${weddingId}/tasks/${taskId}/progress`, 'PATCH', { status }),
  remove: (weddingId: string, taskId: string) => request<{ id: string; deleted_at: string }>(`/api/v1/weddings/${weddingId}/tasks/${taskId}`, 'DELETE'),
  replaceAssignments: (weddingId: string, taskId: string, assigned_organiser_ids: string[]) => request<WeddingTask>(`/api/v1/weddings/${weddingId}/tasks/${taskId}/assignments`, 'PUT', { assigned_organiser_ids }),
}

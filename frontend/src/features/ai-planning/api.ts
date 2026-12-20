export type Conversation = { id: string; wedding_id: string; title: string; status: string; expires_at: string; constraints: string[] }
export type Action = { id: string; kind: string; payload: Record<string, unknown>; status: string; error_code: string | null; result: { resource_id: string } | null }
export type Turn = { id: string; request_key: string; sequence: number; user_text: string; status: string; error_code: string | null; output: { text: string; citations: { id: string; title: string }[] } | null; actions: Action[] }
export type History = { items: Turn[]; next_after: number; has_more: boolean }
export class ApiError extends Error {
  readonly status: number
  constructor(status: number) { super(status === 401 ? 'Please sign in again.' : status === 403 ? 'Your current permissions do not allow this conversation.' : status === 503 ? 'Copilot or a required service is unavailable. No success is assumed.' : status === 409 ? 'The operation is already running or needs review. Refresh its status before retrying.' : 'The request could not be completed safely.'); this.status = status }
}
export function safeBase(value: string) {
  const url = new URL(value)
  if ((url.protocol !== 'https:' && !(url.protocol === 'http:' && ['localhost', '127.0.0.1', '[::1]'].includes(url.hostname))) || url.username || url.password || url.search || url.hash || !['', '/'].includes(url.pathname)) throw new Error('Unsafe API configuration')
  return url.origin
}
export class SessionApi {
  private token = ''
  readonly identity: string
  readonly wedding: string
  private transport: typeof fetch
  constructor(identity: string, wedding: string, transport: typeof fetch = fetch) { this.identity = safeBase(identity); this.wedding = safeBase(wedding); this.transport = transport }
  async login(email: string, password: string) {
    const value = await this.auth('/login', { email, password }); this.token = value.access_token; return value.user
  }
  private async auth(path: string, body?: unknown, csrf?: string) {
    const response = await this.transport(this.identity + '/api/v1/auth' + path, { method: 'POST', credentials: 'include', redirect: 'error', cache: 'no-store', signal: AbortSignal.timeout(10000), headers: { 'Content-Type': 'application/json', ...(csrf ? { 'X-CSRF-Token': csrf } : {}) }, body: JSON.stringify(body ?? {}) })
    if (!response.ok) throw new ApiError(response.status)
    const envelope = await response.json().catch(() => { throw new ApiError(503) })
    if (envelope.success !== true || typeof envelope.data?.access_token !== 'string' || typeof envelope.data?.user?.id !== 'string') throw new ApiError(503)
    return envelope.data as { access_token: string; user: { id: string; organiser_name?: string } }
  }
  async restore(csrf: string) { const value = await this.auth('/refresh', undefined, csrf); this.token = value.access_token; return value.user }
  clear() { this.token = '' }
  async request<T>(path: string, method = 'GET', body?: unknown, key?: string): Promise<T> {
    if (!this.token) throw new ApiError(401)
    if (!path.startsWith('/api/v1/') || path.includes('..') || path.includes('://')) throw new Error('Unsupported browser destination')
    const response = await this.transport(this.wedding + path, { method, redirect: 'error', credentials: 'omit', cache: 'no-store', signal: AbortSignal.timeout(60000), headers: { Authorization: `Bearer ${this.token}`, 'Content-Type': 'application/json', ...(key ? { 'Idempotency-Key': key } : {}) }, body: body === undefined ? undefined : JSON.stringify(body) })
    if (!response.ok) throw new ApiError(response.status)
    const value = await response.json().catch(() => { throw new ApiError(503) })
    if (value.success !== true || !('data' in value)) throw new ApiError(503)
    return value.data as T
  }
}
export function conversationPath(wedding: string) { return `/api/v1/weddings/${encodeURIComponent(wedding)}/copilot/conversations` }
export function upsertTurn(items: Turn[], next: Turn) { return [...items.filter(v => v.id !== next.id), next].sort((a, b) => a.sequence - b.sequence) }

import { useEffect, useRef, useState } from 'react'
import type { Action, Conversation, History, SessionApi, Turn } from './api'
import { conversationPath, upsertTurn } from './api'
import './copilot.css'

const starters = ['What should we prioritise this week?', 'What tasks are still pending?', 'Help me plan our wedding ceremonies.']
export function ActionCard({ action, busy, onDecision }: { action: Action; busy: boolean; onDecision: (id: string, decision: 'APPROVE' | 'REJECT') => void }) {
  const pending = ['PENDING', 'APPROVED'].includes(action.status)
  const update = action.payload.operation === 'UPDATE'
  const current = (action.payload.current ?? {}) as Record<string, unknown>
  const changes = (action.payload.changes ?? {}) as Record<string, unknown>
  const display = (value: unknown) => value === null || value === undefined ? 'Not set' : String(value)
  return <section className="cp-action" aria-label="Action proposal">
    <small>Optional suggestion · requires your approval</small>
    <h4>{update ? 'Update' : 'Create'} {action.kind === 'tasks' ? 'task' : 'event'}</h4>
    {update ? <><p>{display(current.title ?? current.name)}</p><table className="cp-diff"><caption>Review current and proposed values</caption><thead><tr><th scope="col">Field</th><th scope="col">Current</th><th scope="col">Proposed</th></tr></thead><tbody>{Object.entries(changes).map(([key, value]) => <tr key={key}><th scope="row">{key.replaceAll('_', ' ')}</th><td>{display(current[key])}</td><td>{value === null ? 'Clear value' : display(value)}</td></tr>)}</tbody></table><p><small>Planning rechecks this saved version atomically when you approve. Newer changes will not be overwritten.</small></p></> : <dl>{Object.entries(action.payload).filter(([, v]) => v !== null).map(([key, value]) => <div key={key}><dt>{key.replaceAll('_', ' ')}</dt><dd>{String(value)}</dd></div>)}</dl>}
    <p role="status">{action.status.replaceAll('_', ' ')}</p>
    {action.error_code === 'STALE_TARGET' && <p role="alert">This target changed after the proposal was prepared. Nothing was overwritten. Ask Copilot to read the latest record and prepare a new proposal.</p>}
    {pending && <div className="cp-controls"><button disabled={busy} onClick={() => onDecision(action.id, 'APPROVE')}>{action.status === 'APPROVED' ? 'Continue approved action' : update ? 'Approve update' : 'Approve & create'}</button><button className="cp-secondary" disabled={busy} onClick={() => onDecision(action.id, 'REJECT')}>Reject</button></div>}
    {['FAILED_RETRYABLE', 'IN_PROGRESS'].includes(action.status) && <button disabled={busy} onClick={() => onDecision(action.id, 'APPROVE')}>Check / recover same action</button>}
    {action.result && <p>Saved by Planning Service.</p>}
    {action.error_code && action.error_code !== 'STALE_TARGET' && <p>Progress is preserved. Nothing is assumed successful.</p>}
  </section>
}

export function Copilot({ api, wedding, onClose }: { api: SessionApi; wedding: string; onClose: () => void }) {
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [current, setCurrent] = useState<Conversation | null>(null)
  const [turns, setTurns] = useState<Turn[]>([])
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [hasMore, setHasMore] = useState(false)
  const pending = useRef<{ key: string; text: string } | null>(null)
  const epoch = useRef(0)
  const end = useRef<HTMLDivElement>(null)
  const composer = useRef<HTMLTextAreaElement>(null)
  const base = conversationPath(wedding)
  useEffect(() => { const id = ++epoch.current; api.request<Conversation[]>(base).then(v => { if (id === epoch.current) setConversations(v) }).catch(e => { if (id === epoch.current) setError(e.message) }); composer.current?.focus(); return () => { epoch.current++ } }, [api, base])
  useEffect(() => { end.current?.scrollIntoView?.({ behavior: 'smooth' }) }, [turns, busy])
  async function run(work: () => Promise<void>) { if (busy) return; setBusy(true); setError(''); try { await work() } catch (e) { setError(e instanceof Error ? e.message : 'Service unavailable.') } finally { setBusy(false) } }
  async function open(value: Conversation) {
    const id = ++epoch.current; setCurrent(value); setTurns([]); setText(''); pending.current = null
    const history = await api.request<History>(`${base}/${value.id}/messages`)
    if (id === epoch.current) { setTurns(history.items); setHasMore(history.has_more); const unfinished = history.items.find(v => ['RUNNING', 'FAILED_RETRYABLE'].includes(v.status)); if (unfinished) pending.current = { key: unfinished.request_key, text: unfinished.user_text } }
  }
  async function create() { const value = await api.request<Conversation>(base, 'POST', { title: 'Wedding planning' }); setConversations(v => [value, ...v]); await open(value) }
  async function send(retry = false) {
    if (!current || current.status !== 'ACTIVE') return
    const request = retry && pending.current ? pending.current : { key: crypto.randomUUID(), text: text.trim() }
    if (!request.text) return
    pending.current = request; const cid = current.id; const id = epoch.current
    const value = await api.request<Turn>(`${base}/${cid}/messages`, 'POST', { text: request.text }, request.key)
    if (id !== epoch.current) return
    setTurns(v => upsertTurn(v, value)); setText('')
    if (value.status === 'COMPLETED' || value.status === 'FAILED_TERMINAL') pending.current = null
  }
  async function refresh(tid: string) { if (!current) return; const value = await api.request<Turn>(`${base}/${current.id}/messages/${tid}`); setTurns(v => upsertTurn(v, value)); if (['RUNNING', 'FAILED_RETRYABLE'].includes(value.status)) pending.current = { key: value.request_key, text: value.user_text } }
  async function decision(aid: string, value: 'APPROVE' | 'REJECT') {
    if (!current) return
    const action = await api.request<Action>(`${base}/${current.id}/actions/${aid}/decision`, 'POST', { decision: value })
    setTurns(v => v.map(turn => ({ ...turn, actions: turn.actions.map(a => a.id === action.id ? action : a) })))
  }
  return <aside className="cp-shell" role="dialog" aria-modal="false" aria-label="Wedding planning Copilot" onKeyDown={event => { if (event.key === 'Escape') onClose() }}>
    <header className="cp-header"><div><span className="cp-kicker">YOUR PLANNING COMPANION</span><h2>Wedding Copilot</h2><p>Private to you · AI suggestions, your decisions</p></div><button className="cp-secondary" onClick={onClose} aria-label="Close Copilot">Close</button></header>
    <div className="cp-toolbar"><select aria-label="Conversation" value={current?.id ?? ''} disabled={busy} onChange={event => { const value = conversations.find(v => v.id === event.target.value); if (value) void run(() => open(value)) }}><option value="" disabled>Choose a conversation</option>{conversations.map(v => <option key={v.id} value={v.id}>{v.title}{v.status === 'ARCHIVED' ? ' (archived)' : ''}</option>)}</select><button disabled={busy} onClick={() => void run(create)}>New chat</button></div>
    {current && <div className="cp-meta"><span>History retained until {new Date(current.expires_at).toLocaleDateString()}</span><button className="cp-secondary" disabled={busy} onClick={() => void run(async () => { const title = window.prompt('Conversation title', current.title); if (!title?.trim()) return; const v = await api.request<Conversation>(`${base}/${current.id}`, 'PATCH', { title }); setCurrent(v); setConversations(items => items.map(c => c.id === v.id ? v : c)) })}>Rename</button><button className="cp-secondary" disabled={busy || current.status === 'ARCHIVED'} onClick={() => void run(async () => { const v = await api.request<Conversation>(`${base}/${current.id}`, 'PATCH', { status: 'ARCHIVED' }); setCurrent(v); setConversations(items => items.map(c => c.id === v.id ? v : c)) })}>Archive</button></div>}
    {current && <details className="cp-meta"><summary>Pinned planning constraints ({current.constraints?.length ?? 0})</summary><p>These stay in context even when older messages are omitted. They never change permissions.</p><ul>{current.constraints?.map((value, index) => <li key={index}>{value}</li>)}</ul><button disabled={busy} className="cp-secondary" onClick={() => void run(async () => { const input = window.prompt('Up to 10 constraints, one per line (500 characters each).', current.constraints?.join('\n') ?? ''); if (input === null) return; const constraints = input.split('\n').map(v => v.trim()).filter(Boolean); const value = await api.request<Conversation>(`${base}/${current.id}`, 'PATCH', { constraints }); setCurrent(value); setConversations(items => items.map(c => c.id === value.id ? value : c)) })}>Edit pinned constraints</button></details>}
    <div className="cp-messages" aria-live="polite" aria-busy={busy}>
      {!turns.length && <div className="cp-welcome"><span aria-hidden="true">✧</span><h3>A little clarity for your next step.</h3><p>Ask about traditions, review your plans, or prepare a task. Nothing changes without your approval.</p>{starters.map(prompt => <button className="cp-starter" key={prompt} onClick={() => { setText(prompt); composer.current?.focus() }}>{prompt}</button>)}{!current && <p>Create or select a conversation to begin.</p>}</div>}
      {turns.map(turn => <article key={turn.id}><div className="cp-bubble cp-user"><small>You</small><p>{turn.user_text}</p></div>{turn.output && <div className="cp-bubble cp-assistant"><small>Copilot · AI-generated</small><p>{turn.output.text}</p>{turn.output.citations?.length > 0 && <details><summary>Knowledge sources</summary>{turn.output.citations.map(source => <p key={source.id}>{source.title}</p>)}</details>}<small>Uses a bounded conversation window. Confirm important constraints when revisiting an older decision.</small></div>}{turn.actions.map(action => <ActionCard key={action.id} action={action} busy={busy} onDecision={(aid, value) => void run(() => decision(aid, value))} />)}{turn.status !== 'COMPLETED' && <div className="cp-state"><p>{turn.status.replaceAll('_', ' ')} — no response is assumed complete.</p><button disabled={busy} onClick={() => void run(() => refresh(turn.id))}>Refresh status</button>{turn.status !== 'FAILED_TERMINAL' && <button disabled={busy} onClick={() => void run(() => { pending.current = { key: turn.request_key, text: turn.user_text }; return send(true) })}>Recover same message</button>}</div>}</article>)}
      {hasMore && current && <button disabled={busy} onClick={() => void run(async () => { const h = await api.request<History>(`${base}/${current.id}/messages?after=${turns.at(-1)?.sequence ?? 0}`); setTurns(v => h.items.reduce(upsertTurn, v)); setHasMore(h.has_more) })}>Load more messages</button>}
      {busy && <p role="status" className="cp-working">Working carefully with your plans…</p>}<div ref={end} />
    </div>
    {error && <div role="alert" className="cp-error"><p>{error}</p>{pending.current && <button disabled={busy} onClick={() => void run(() => send(true))}>Retry original request</button>}</div>}
    <form className="cp-composer" onSubmit={event => { event.preventDefault(); void run(() => send()) }}><label htmlFor="cp-message">Message Copilot</label><textarea id="cp-message" ref={composer} value={text} maxLength={4000} rows={3} disabled={busy || !current || current.status === 'ARCHIVED'} onChange={event => setText(event.target.value)} onKeyDown={event => { if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); void run(() => send()) } }} placeholder="What would make planning easier today?" /><div><small>{text.length}/4000 · Enter to send · Shift+Enter for a new line</small><button disabled={busy || !text.trim() || !current || current.status === 'ARCHIVED'}>Send</button></div></form>
  </aside>
}

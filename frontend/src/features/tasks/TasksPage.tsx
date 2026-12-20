import { useEffect, useMemo, useState } from 'react'
import { onboardingApi, type WeddingMember } from '../onboarding/onboardingApi'
import { eventsApi, type WeddingEvent } from '../events/eventsApi'
import { tasksApi, type TaskInput, type TaskPriority, type TaskStatus, type WeddingTask } from './tasksApi'
import './tasksPage.css'

type Modal = 'create' | 'edit' | 'assign' | null

const statusLabels: Record<TaskStatus, string> = {
  PENDING: 'To do', IN_PROGRESS: 'In progress', COMPLETED: 'Completed',
}

function displayDate(value: string | null) {
  return value ? new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }).format(new Date(`${value}T00:00:00`)) : 'No due date'
}

function organiserName(member: WeddingMember, currentUserId: string, currentUserName: string) {
  return member.user_id === currentUserId ? `${currentUserName} (you)` : `Organiser ${member.user_id.slice(0, 8)}`
}

export function TasksPage({ weddingId, currentUserId, currentUserName, canManage, onBack, onChanged }: { weddingId: string; currentUserId: string; currentUserName: string; canManage: boolean; onBack: () => void; onChanged: () => void }) {
  const [tasks, setTasks] = useState<WeddingTask[]>([])
  const [events, setEvents] = useState<WeddingEvent[]>([])
  const [members, setMembers] = useState<WeddingMember[]>([])
  const [selected, setSelected] = useState<WeddingTask | null>(null)
  const [page, setPage] = useState(1)
  const [total, setTotal] = useState(0)
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState<TaskStatus | ''>('')
  const [priority, setPriority] = useState<TaskPriority | ''>('')
  const [myTasksOnly, setMyTasksOnly] = useState(false)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [modal, setModal] = useState<Modal>(null)
  const [error, setError] = useState('')
  const [formError, setFormError] = useState('')
  const memberById = useMemo(() => new Map(members.map((item) => [item.user_id, item])), [members])

  async function loadTasks() {
    setLoading(true); setError('')
    try {
      const result = await tasksApi.list(weddingId, { page, limit: 12, search, status: status || undefined, priority: priority || undefined, assigned_to: myTasksOnly ? currentUserId : undefined })
      setTasks(result.data); setTotal(result.meta.total_items)
      if (selected && !result.data.some((item) => item.id === selected.id)) setSelected(null)
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'We could not load tasks.') }
    finally { setLoading(false) }
  }

  useEffect(() => { void loadTasks() }, [weddingId, page, myTasksOnly])
  useEffect(() => {
    void eventsApi.list(weddingId, { limit: 100 }).then((result) => setEvents(result.data)).catch(() => setEvents([]))
    if (canManage) void onboardingApi.taskAssignees(weddingId).then(setMembers).catch(() => setMembers([]))
  }, [weddingId, canManage])

  function closeModal() { setModal(null); setFormError('') }
  function assignmentNames(task: WeddingTask) {
    return task.assignments.map((assignment) => {
      const member = memberById.get(assignment.user_id)
      return member ? organiserName(member, currentUserId, currentUserName) : `Organiser ${assignment.user_id.slice(0, 8)}`
    }).join(', ') || 'Unassigned'
  }
  function taskInput(form: FormData): TaskInput {
    const value = (name: string) => String(form.get(name) || '').trim()
    return {
      title: value('title'), description: value('description') || null, due_date: value('due_date') || null,
      event_id: value('event_id') || null, priority: value('priority') as TaskPriority,
      status: value('status') as TaskStatus,
      assigned_organiser_ids: members.filter((member) => form.get(`assignee-${member.user_id}`) === 'on').map((member) => member.user_id),
    }
  }
  async function saveTask(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); setSaving(true); setFormError('')
    const input = taskInput(new FormData(event.currentTarget))
    try {
      let task = modal === 'edit' && selected ? await tasksApi.update(weddingId, selected.id, input) : await tasksApi.create(weddingId, input, crypto.randomUUID())
      if (modal === 'edit' && selected) task = await tasksApi.replaceAssignments(weddingId, selected.id, input.assigned_organiser_ids || [])
      setSelected(task); closeModal(); await loadTasks(); onChanged()
    } catch (cause) { setFormError(cause instanceof Error ? cause.message : 'We could not save this task.') }
    finally { setSaving(false) }
  }
  async function saveAssignments(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!selected) return
    setSaving(true); setFormError('')
    const form = new FormData(event.currentTarget)
    const ids = members.filter((member) => form.get(`assignee-${member.user_id}`) === 'on').map((member) => member.user_id)
    try { setSelected(await tasksApi.replaceAssignments(weddingId, selected.id, ids)); closeModal(); await loadTasks(); onChanged() }
    catch (cause) { setFormError(cause instanceof Error ? cause.message : 'We could not update assignees.') }
    finally { setSaving(false) }
  }
  async function changeStatus(next: TaskStatus) {
    if (!selected) return
    const canUpdateProgress = canManage || selected.assignments.some((assignment) => assignment.user_id === currentUserId)
    if (!canUpdateProgress) return
    try { setSelected(canManage ? await tasksApi.update(weddingId, selected.id, { status: next }) : await tasksApi.updateMyProgress(weddingId, selected.id, next)); await loadTasks(); onChanged() }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'We could not update this task.') }
  }
  async function removeTask() {
    if (!selected || !window.confirm(`Delete “${selected.title}”?`)) return
    try { await tasksApi.remove(weddingId, selected.id); setSelected(null); await loadTasks(); onChanged() }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'We could not delete this task.') }
  }

  const canUpdateSelectedProgress = Boolean(
    selected && (
      canManage || selected.assignments.some((assignment) => assignment.user_id === currentUserId)
    ),
  )

  return <section className="tasks-page">
    <header className="tasks-page-header"><div><p className="workspace-kicker">PLANNING</p><h1>Tasks &amp; responsibilities</h1><p>Keep every decision, deadline, and shared responsibility in one clear place.</p></div><div><button className="tasks-secondary" onClick={onBack}>Back to dashboard</button>{canManage && <button className="tasks-primary" onClick={() => setModal('create')}>+ Create task</button>}</div></header>
    <section className="tasks-toolbar"><input value={search} placeholder="Search tasks" onChange={(event) => setSearch(event.target.value)} onKeyDown={(event) => { if (event.key === 'Enter') { setPage(1); void loadTasks() } }} /><select value={status} onChange={(event) => { setStatus(event.target.value as TaskStatus | ''); setPage(1) }}><option value="">All statuses</option><option value="PENDING">To do</option><option value="IN_PROGRESS">In progress</option><option value="COMPLETED">Completed</option></select><select value={priority} onChange={(event) => { setPriority(event.target.value as TaskPriority | ''); setPage(1) }}><option value="">All priorities</option><option value="HIGH">High priority</option><option value="MEDIUM">Medium priority</option><option value="LOW">Low priority</option></select><button className={`tasks-scope ${myTasksOnly ? 'is-active' : ''}`} onClick={() => { setMyTasksOnly((value) => !value); setPage(1) }}>My tasks</button><button className="tasks-secondary" onClick={() => { setPage(1); void loadTasks() }}>Apply</button><span>{total} task{total === 1 ? '' : 's'}</span></section>
    {error && <p className="tasks-error">{error}</p>}
    <div className="tasks-layout"><section className="tasks-list">{loading ? <p className="tasks-empty">Loading tasks…</p> : tasks.length ? tasks.map((task) => <button className={`task-row ${selected?.id === task.id ? 'is-selected' : ''}`} key={task.id} onClick={() => setSelected(task)}><span className={`task-status task-status-${task.status.toLowerCase()}`}>{task.status === 'COMPLETED' ? '✓' : '○'}</span><div><strong>{task.title}</strong><small>{displayDate(task.due_date)} · {assignmentNames(task)}</small></div><em className={`priority-${task.priority.toLowerCase()}`}>{task.priority.toLowerCase()}</em></button>) : <div className="tasks-empty"><h2>No tasks yet</h2><p>Create a task to turn your wedding plans into shared responsibilities.</p>{canManage && <button className="tasks-primary" onClick={() => setModal('create')}>Create a task</button>}</div>}{total > 12 && <footer className="tasks-pagination"><button disabled={page === 1} onClick={() => setPage((value) => value - 1)}>Previous</button><span>Page {page}</span><button disabled={page * 12 >= total} onClick={() => setPage((value) => value + 1)}>Next</button></footer>}</section>
      <section className="task-detail">{selected ? <><header><div><p className="workspace-kicker">TASK DETAILS</p><h2>{selected.title}</h2><p>Due {displayDate(selected.due_date)}</p></div>{canManage && <div className="task-detail-actions"><button onClick={() => setModal('edit')}>Edit</button><button className="tasks-danger" onClick={() => void removeTask()}>Delete</button></div>}</header><div className="task-status-actions">{(['PENDING', 'IN_PROGRESS', 'COMPLETED'] as TaskStatus[]).map((item) => <button className={selected.status === item ? 'is-current' : ''} disabled={!canUpdateSelectedProgress || selected.status === item} key={item} onClick={() => void changeStatus(item)}>{statusLabels[item]}</button>)}</div>{!canManage && canUpdateSelectedProgress && <p className="task-progress-note">You are assigned to this task and can update its progress.</p>}<dl><div><dt>Priority</dt><dd>{selected.priority}</dd></div><div><dt>Linked event</dt><dd>{selected.event ? `${selected.event.name}${selected.event.deleted ? ' (deleted)' : ''}` : 'Not linked'}</dd></div><div><dt>Completed</dt><dd>{selected.completed_at ? new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }).format(new Date(selected.completed_at)) : 'Not completed'}</dd></div></dl>{selected.description && <p className="task-description">{selected.description}</p>}<section className="task-assignees"><header><div><h2>Assigned organisers</h2><p>{assignmentNames(selected)}</p></div>{canManage && <button className="tasks-secondary" onClick={() => setModal('assign')}>Manage assignees</button>}</header></section></> : <div className="tasks-empty task-detail-empty"><h2>Select a task</h2><p>Choose a task to view its details, status, and assignees.</p></div>}</section></div>
    {modal && <div className="workspace-dialog-backdrop" role="presentation"><form className="workspace-dialog tasks-dialog" onSubmit={modal === 'assign' ? saveAssignments : saveTask}><header><div><p>{modal === 'assign' ? 'TASK ASSIGNMENTS' : 'TASK DETAILS'}</p><h2>{modal === 'create' ? 'Create a task' : modal === 'edit' ? 'Edit task' : 'Assign organisers'}</h2></div><button type="button" onClick={closeModal}>×</button></header>{modal === 'assign' ? <AssigneeFields members={members} selected={selected?.assignments.map((item) => item.user_id) || []} currentUserId={currentUserId} currentUserName={currentUserName} /> : <><label>Task title<input name="title" defaultValue={modal === 'edit' ? selected?.title : ''} maxLength={200} required /></label><div className="workspace-dialog-grid"><label>Due date <span>(optional)</span><input name="due_date" type="date" defaultValue={modal === 'edit' ? selected?.due_date || '' : ''} /></label><label>Priority<select name="priority" defaultValue={modal === 'edit' ? selected?.priority : 'MEDIUM'}><option value="HIGH">High</option><option value="MEDIUM">Medium</option><option value="LOW">Low</option></select></label></div><div className="workspace-dialog-grid"><label>Status<select name="status" defaultValue={modal === 'edit' ? selected?.status : 'PENDING'}><option value="PENDING">To do</option><option value="IN_PROGRESS">In progress</option><option value="COMPLETED">Completed</option></select></label><label>Linked event <span>(optional)</span><select name="event_id" defaultValue={modal === 'edit' ? selected?.event_id || '' : ''}><option value="">No linked event</option>{events.map((item) => <option value={item.id} key={item.id}>{item.name}</option>)}</select></label></div><label>Description <span>(optional)</span><textarea name="description" rows={4} defaultValue={modal === 'edit' ? selected?.description || '' : ''} /></label><AssigneeFields members={members} selected={modal === 'edit' ? selected?.assignments.map((item) => item.user_id) || [] : []} currentUserId={currentUserId} currentUserName={currentUserName} /></>}{formError && <p className="workspace-dialog-error">{formError}</p>}<footer><button type="button" onClick={closeModal}>Cancel</button><button type="submit" disabled={saving}>{saving ? 'Saving…' : modal === 'assign' ? 'Save assignees' : 'Save task'}</button></footer></form></div>}
  </section>
}

function AssigneeFields({ members, selected, currentUserId, currentUserName }: { members: WeddingMember[]; selected: string[]; currentUserId: string; currentUserName: string }) {
  return <fieldset className="task-assignee-fields"><legend>Assign organisers <span>(optional)</span></legend>{members.length ? members.map((member) => <label key={member.user_id}><input name={`assignee-${member.user_id}`} type="checkbox" defaultChecked={selected.includes(member.user_id)} /><span><strong>{organiserName(member, currentUserId, currentUserName)}</strong><small>{member.role === 'ADMIN' ? 'Administrator' : 'Planner / Manager'}</small></span></label>) : <p>No eligible organisers are available to assign yet.</p>}</fieldset>
}

import { useEffect, useState } from 'react'
import { logout, refreshSession, type AuthenticatedUser } from '../auth/authApi'
import { onboardingApi, type WeddingDetails, type WeddingMember, type WeddingSettings, type Workspace } from '../onboarding/onboardingApi'
import { WeddingMembersPage } from '../invitations/WeddingMembersPage'
import { eventsApi, type EventCreateInput, type WeddingEvent } from '../events/eventsApi'
import { EventsPage } from '../events/EventsPage'
import { TasksPage } from '../tasks/TasksPage'
import { tasksApi, type WeddingTask } from '../tasks/tasksApi'
import { GuestsPage } from '../guests/GuestsPage'
import { guestsApi } from '../guests/guestsApi'
import './workspaceDashboard.css'

type DashboardState = 'loading' | 'ready' | 'error'
type DashboardView = 'dashboard' | 'settings' | 'members' | 'events' | 'tasks' | 'guests'

function initials(value: string) {
  return value.trim().split(/\s+/).slice(0, 2).map((part) => part[0]).join('').toUpperCase() || 'CA'
}

function weddingTitle(wedding: WeddingDetails) {
  return `${wedding.bride_name} & ${wedding.groom_name}'s Wedding`
}

function readableDate(value: string | null) {
  if (!value) return 'Date to be decided'
  return new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'long', year: 'numeric' }).format(new Date(`${value}T00:00:00`))
}

function weddingDate(wedding: WeddingDetails) {
  if (wedding.date_status === 'CONFIRMED') return readableDate(wedding.wedding_date)
  if (wedding.date_status === 'APPROXIMATE') return `${readableDate(wedding.approximate_start_date)} – ${readableDate(wedding.approximate_end_date)}`
  return 'Date to be decided'
}

function daysUntil(value: string | null) {
  if (!value) return null
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  const date = new Date(`${value}T00:00:00`)
  return Math.ceil((date.getTime() - today.getTime()) / 86_400_000)
}

function eventDateTime(value: string | null) {
  if (!value) return 'Date to be decided'
  return new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', year: 'numeric', hour: 'numeric', minute: '2-digit' }).format(new Date(value))
}

function canUseEvents(permissions: Record<string, string>) {
  return permissions.events === 'VIEW' || permissions.events === 'MANAGE'
}

function canUseTasks(permissions: Record<string, string>) {
  return permissions.tasks === 'VIEW' || permissions.tasks === 'MANAGE'
}

function canUseGuests(permissions: Record<string, string>) {
  return permissions.guests === 'VIEW' || permissions.guests === 'MANAGE'
}

function Icon({ name }: { name: 'grid' | 'calendar' | 'check' | 'people' | 'wallet' | 'store' | 'image' | 'settings' | 'menu' | 'edit' | 'arrow' }) {
  const common = { viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 1.7, strokeLinecap: 'round' as const, strokeLinejoin: 'round' as const }
  if (name === 'grid') return <svg {...common}><rect x="4" y="4" width="6" height="6" /><rect x="14" y="4" width="6" height="6" /><rect x="4" y="14" width="6" height="6" /><rect x="14" y="14" width="6" height="6" /></svg>
  if (name === 'calendar') return <svg {...common}><rect x="3" y="5" width="18" height="16" rx="2" /><path d="M8 3v4M16 3v4M3 10h18" /></svg>
  if (name === 'check') return <svg {...common}><circle cx="12" cy="12" r="9" /><path d="m8 12 2.6 2.6L16 9" /></svg>
  if (name === 'people') return <svg {...common}><circle cx="9" cy="8" r="3" /><path d="M3.5 20v-1.4A4.6 4.6 0 0 1 8.1 14h1.8a4.6 4.6 0 0 1 4.6 4.6V20M17 5.5a2.6 2.6 0 0 1 0 5M20.5 20v-1.4a4.6 4.6 0 0 0-2.8-4.2" /></svg>
  if (name === 'wallet') return <svg {...common}><path d="M20 7V5a2 2 0 0 0-2-2H5a3 3 0 0 0 0 6h16v10a2 2 0 0 1-2 2H5a3 3 0 0 1-3-3V6" /><path d="M16 15h2" /></svg>
  if (name === 'store') return <svg {...common}><path d="M4 10h16v10H4zM3 10l2-6h14l2 6M8 14h4v6H8z" /></svg>
  if (name === 'image') return <svg {...common}><rect x="3" y="4" width="18" height="16" rx="2" /><circle cx="8" cy="9" r="1.5" /><path d="m21 15-5-5-9 10" /></svg>
  if (name === 'settings') return <svg {...common}><circle cx="12" cy="12" r="3" /><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.9l.1.1-2.2 2.2-.1-.1a1.7 1.7 0 0 0-1.9-.3 1.7 1.7 0 0 0-1 1.5v.2h-3.2v-.2a1.7 1.7 0 0 0-1-1.5 1.7 1.7 0 0 0-1.9.3l-.1.1-2.2-2.2.1-.1A1.7 1.7 0 0 0 6.6 15a1.7 1.7 0 0 0-1.5-1H5v-3.2h.1a1.7 1.7 0 0 0 1.5-1 1.7 1.7 0 0 0-.3-1.9l-.1-.1 2.2-2.2.1.1a1.7 1.7 0 0 0 1.9.3 1.7 1.7 0 0 0 1-1.5V4h3.2v.2a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.9-.3l.1-.1 2.2 2.2-.1.1a1.7 1.7 0 0 0-.3 1.9 1.7 1.7 0 0 0 1.5 1h.2V14h-.2a1.7 1.7 0 0 0-1.4 1Z" /></svg>
  if (name === 'menu') return <svg {...common}><path d="M4 7h16M4 12h16M4 17h16" /></svg>
  if (name === 'edit') return <svg {...common}><path d="m4 16.5-.8 4.3 4.3-.8L19 8.5 15.5 5 4 16.5ZM13.5 7l3.5 3.5" /></svg>
  return <svg {...common}><path d="M5 12h14M13 6l6 6-6 6" /></svg>
}

const unavailable = [
  ['Finances & Vendors', 'Expense Tracker', 'wallet'], ['Finances & Vendors', 'My Vendors', 'store'], ['Finances & Vendors', 'Discover Vendors', 'store'],
  ['Wedding Experience', 'Wedding Website', 'grid'], ['Wedding Experience', 'Photo Gallery', 'image'], ['Wedding Experience', 'Livestream', 'image'],
]

export function WorkspaceDashboard({ onSignIn, onWelcome }: { onSignIn: () => void; onWelcome: () => void }) {
  const [state, setState] = useState<DashboardState>('loading')
  const [user, setUser] = useState<AuthenticatedUser>()
  const [workspace, setWorkspace] = useState<Workspace>()
  const [wedding, setWedding] = useState<WeddingDetails>()
  const [settings, setSettings] = useState<WeddingSettings>()
  const [members, setMembers] = useState<WeddingMember[]>([])
  const [error, setError] = useState('')
  const [menuOpen, setMenuOpen] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [editing, setEditing] = useState(false)
  const [saving, setSaving] = useState(false)
  const [editError, setEditError] = useState('')
  const [view, setView] = useState<DashboardView>('dashboard')
  const [settingsSaving, setSettingsSaving] = useState(false)
  const [settingsError, setSettingsError] = useState('')
  const [inviteFromDashboard, setInviteFromDashboard] = useState(false)
  const [events, setEvents] = useState<WeddingEvent[]>([])
  const [eventTotal, setEventTotal] = useState(0)
  const [eventsError, setEventsError] = useState('')
  const [eventDialogOpen, setEventDialogOpen] = useState(false)
  const [eventSaving, setEventSaving] = useState(false)
  const [eventError, setEventError] = useState('')
  const [tasks, setTasks] = useState<WeddingTask[]>([])
  const [taskTotal, setTaskTotal] = useState(0)
  const [tasksError, setTasksError] = useState('')
  const [guestTotal, setGuestTotal] = useState(0)
  const [guestCreateRequested, setGuestCreateRequested] = useState(false)

  useEffect(() => {
    let active = true
    async function load() {
      try {
        const session = await refreshSession()
        const current = await onboardingApi.currentWorkspace()
        if (!current) { onWelcome(); return }
        const [details, preferences, team] = await Promise.all([
          onboardingApi.weddingDetails(current.wedding_id),
          onboardingApi.weddingSettings(current.wedding_id),
          current.role === 'ADMIN' ? onboardingApi.members(current.wedding_id) : Promise.resolve([]),
        ])
        let loadedEvents: WeddingEvent[] = []
        let loadedEventTotal = 0
        let loadedEventsError = ''
        if (canUseEvents(current.permissions)) {
          try {
            const eventPage = await eventsApi.list(current.wedding_id)
            loadedEvents = eventPage.data
            loadedEventTotal = eventPage.meta.total_items
          } catch (cause) {
            loadedEventsError = cause instanceof Error ? cause.message : 'We could not load your events.'
          }
        }
        let loadedTasks: WeddingTask[] = []
        let loadedTaskTotal = 0
        let loadedTasksError = ''
        if (canUseTasks(current.permissions)) {
          try {
            const [mine, all] = await Promise.all([
              tasksApi.list(current.wedding_id, { limit: 5, status: 'PENDING', assigned_to: session.user.id }),
              tasksApi.list(current.wedding_id, { limit: 1 }),
            ])
            loadedTasks = mine.data
            loadedTaskTotal = all.meta.total_items
          } catch (cause) {
            loadedTasksError = cause instanceof Error ? cause.message : 'We could not load your tasks.'
          }
        }
        let loadedGuestTotal = 0
        if (canUseGuests(current.permissions)) {
          try {
            const guestPage = await guestsApi.list(current.wedding_id, { limit: 1 })
            loadedGuestTotal = guestPage.meta.total
          } catch (cause) {
            console.warn('Guest household summary could not be loaded.', cause)
          }
        }
        if (!active) return
        setUser(session.user); setWorkspace(current); setWedding(details); setSettings(preferences); setMembers(team); setEvents(loadedEvents); setEventTotal(loadedEventTotal); setEventsError(loadedEventsError); setTasks(loadedTasks); setTaskTotal(loadedTaskTotal); setTasksError(loadedTasksError); setGuestTotal(loadedGuestTotal); setState('ready')
      } catch (cause) {
        if (!active) return
        const message = cause instanceof Error ? cause.message : 'We could not load your wedding workspace.'
        if (message.includes('session has expired')) { onSignIn(); return }
        setError(message); setState('error')
      }
    }
    void load()
    return () => { active = false }
  }, [onSignIn, onWelcome])

  async function signOut() { await logout(); onSignIn() }

  async function saveWeddingDetails(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!wedding) return
    const form = new FormData(event.currentTarget)
    setSaving(true)
    setEditError('')
    try {
      const updated = await onboardingApi.updateWedding(wedding.id, {
        bride_name: String(form.get('bride_name') || '').trim(),
        groom_name: String(form.get('groom_name') || '').trim(),
        primary_location: {
          name: String(form.get('location_name') || '').trim(),
          address: String(form.get('location_address') || '').trim() || null,
        },
        welcome_message: String(form.get('welcome_message') || '').trim() || null,
      })
      setWedding(updated)
      setEditing(false)
    } catch (cause) {
      setEditError(cause instanceof Error ? cause.message : 'We could not update your wedding details.')
    } finally {
      setSaving(false)
    }
  }

  async function saveSettings(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!wedding) return
    const form = new FormData(event.currentTarget)
    setSettingsSaving(true)
    setSettingsError('')
    try {
      const updated = await onboardingApi.updateWeddingSettings(wedding.id, {
        timezone: String(form.get('timezone')),
        currency_code: String(form.get('currency_code')),
        date_format: String(form.get('date_format')),
        time_format: String(form.get('time_format')),
        rsvp_submissions_open: form.get('rsvp_submissions_open') === 'on',
        default_language: String(form.get('default_language')),
        gallery_visibility: String(form.get('gallery_visibility')),
      })
      setSettings(updated)
    } catch (cause) {
      setSettingsError(cause instanceof Error ? cause.message : 'We could not save your workspace settings.')
    } finally {
      setSettingsSaving(false)
    }
  }

  function openMembers(openInvite = false) {
    setView('members')
    setInviteFromDashboard(openInvite)
    setMobileOpen(false)
  }

  async function createEvent(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!workspace) return
    const form = new FormData(event.currentTarget)
    const text = (field: string) => String(form.get(field) || '').trim()
    const startAt = text('start_at')
    const endAt = text('end_at')
    const data: EventCreateInput = {
      name: text('name'),
      description: text('description') || null,
      start_at: startAt ? new Date(startAt).toISOString() : null,
      end_at: endAt ? new Date(endAt).toISOString() : null,
      venue_name: text('venue_name') || null,
      city: text('city') || null,
      country_code: text('country_code').toUpperCase() || null,
      dress_code: text('dress_code') || null,
      display_order: eventTotal,
    }
    setEventSaving(true)
    setEventError('')
    try {
      const created = await eventsApi.create(workspace.wedding_id, data, crypto.randomUUID())
      setEvents((current) => [...current, created].sort((left, right) => (left.start_at || '').localeCompare(right.start_at || '')))
      setEventTotal((total) => total + 1)
      setEventDialogOpen(false)
    } catch (cause) {
      setEventError(cause instanceof Error ? cause.message : 'We could not create your event.')
    } finally {
      setEventSaving(false)
    }
  }

  async function refreshEventSummary() {
    if (!workspace || !canUseEvents(workspace.permissions)) return
    try {
      const eventPage = await eventsApi.list(workspace.wedding_id)
      setEvents(eventPage.data)
      setEventTotal(eventPage.meta.total_items)
      setEventsError('')
    } catch (cause) {
      setEventsError(cause instanceof Error ? cause.message : 'We could not load your events.')
    }
  }

  async function refreshTaskSummary() {
    if (!workspace || !canUseTasks(workspace.permissions)) return
    try {
      const [mine, all] = await Promise.all([
        tasksApi.list(workspace.wedding_id, { limit: 5, status: 'PENDING', assigned_to: user?.id }),
        tasksApi.list(workspace.wedding_id, { limit: 1 }),
      ])
      setTasks(mine.data); setTaskTotal(all.meta.total_items); setTasksError('')
    } catch (cause) { setTasksError(cause instanceof Error ? cause.message : 'We could not load your tasks.') }
  }

  async function refreshGuestSummary() {
    if (!workspace || !canUseGuests(workspace.permissions)) return
    try {
      const guestPage = await guestsApi.list(workspace.wedding_id, { limit: 1 })
      setGuestTotal(guestPage.meta.total)
    } catch (cause) {
      console.warn('Guest household summary could not be loaded.', cause)
    }
  }

  if (state === 'loading') return <main className="workspace-status"><span className="gateway-loader" />Loading your wedding workspace…</main>
  if (state === 'error' || !wedding || !user || !workspace || !settings) return <main className="workspace-status"><section><p className="workspace-kicker">COTERIEAI WORKSPACE</p><h1>We could not open your workspace.</h1><p>{error}</p><button onClick={() => window.location.reload()}>Try again</button><button className="workspace-text-button" onClick={signOut}>Sign out</button></section></main>

  const countdown = daysUntil(wedding.wedding_date)
  const canManageDetails = workspace.permissions.wedding_details === 'MANAGE'
  const canManageEvents = workspace.permissions.events === 'MANAGE'
  const canViewEvents = canUseEvents(workspace.permissions)
  const canViewTasks = canUseTasks(workspace.permissions)
  const canManageTasks = workspace.permissions.tasks === 'MANAGE'
  const title = weddingTitle(wedding)
  const location = wedding.primary_location?.name || 'Location to be decided'

  return <div className="workspace-shell">
    <aside className={`workspace-sidebar ${mobileOpen ? 'is-open' : ''}`}>
      <a className="workspace-logo" href="#/dashboard">coterie<span>AI</span></a>
      <div className="workspace-identity"><span>{initials(`${wedding.bride_name} ${wedding.groom_name}`)}</span><div><strong title={title}>{title}</strong><small>{weddingDate(wedding)}</small></div></div>
      <nav aria-label="Wedding workspace navigation">
        <p>Workspace</p><a className={view === 'dashboard' ? 'is-active' : ''} href="#/dashboard" onClick={() => setView('dashboard')}><Icon name="grid" />Dashboard</a>
        <button className={`workspace-nav-button ${view === 'events' ? 'is-active' : ''}`} onClick={() => { setView('events'); setMobileOpen(false) }}><Icon name="calendar" />Events & Schedule</button>
        <button className={`workspace-nav-button ${view === 'tasks' ? 'is-active' : ''}`} onClick={() => { setView('tasks'); setMobileOpen(false) }}><Icon name="check" />Tasks & Responsibilities</button>
        {canUseGuests(workspace.permissions) && <button className={`workspace-nav-button ${view === 'guests' ? 'is-active' : ''}`} onClick={() => { setView('guests'); setMobileOpen(false) }}><Icon name="people" />Guests & Invitations</button>}
        {unavailable.map(([group, label, icon], index) => <div className="workspace-nav-item" key={label}>{index === 0 || unavailable[index - 1][0] !== group ? <p>{group}</p> : null}<span title={`${label} will be available after its service is implemented.`}><Icon name={icon as 'calendar'} />{label}<em>Later</em></span></div>)}
        <p>Workspace Management</p>
        <span className="workspace-nav-disabled"><Icon name="grid" />Activity Log<em>Later</em></span>
        <button className="workspace-nav-button" onClick={() => document.getElementById('workspace-details')?.scrollIntoView({ behavior: 'smooth' })}><Icon name="edit" />Wedding Details</button>
        {workspace.role === 'ADMIN' && <button className={`workspace-nav-button ${view === 'members' ? 'is-active' : ''}`} onClick={() => openMembers()}><Icon name="people" />Members & Permissions</button>}
        <p>Account</p>
        <button className={`workspace-nav-button ${view === 'settings' ? 'is-active' : ''}`} onClick={() => setView('settings')}><Icon name="settings" />Account Settings</button>
      </nav>
    </aside>
    {mobileOpen && <button className="workspace-scrim" aria-label="Close navigation" onClick={() => setMobileOpen(false)} />}
    <section className="workspace-main">
      <header className="workspace-header"><button className="workspace-menu" aria-label="Open navigation" onClick={() => setMobileOpen(true)}><Icon name="menu" /></button><strong>{view === 'settings' ? 'Account Settings' : view === 'members' ? 'Members & Permissions' : view === 'events' ? 'Events & Schedule' : view === 'tasks' ? 'Tasks & Responsibilities' : view === 'guests' ? 'Guests & Invitations' : 'Overview'}</strong><div className="workspace-account"><button onClick={() => setMenuOpen(!menuOpen)} aria-expanded={menuOpen}><span>{initials(user.full_name)}</span>{user.full_name}<b>⌄</b></button>{menuOpen && <div><button onClick={signOut}>Sign out</button></div>}</div></header>
      <main className="workspace-content">
        {view === 'settings' && <WorkspaceSettings settings={settings} canManage={canManageDetails} saving={settingsSaving} error={settingsError} onSave={saveSettings} />}
        {view === 'members' && <WeddingMembersPage weddingId={workspace.wedding_id} currentUserId={user.id} currentUserName={user.full_name} isAdmin={workspace.role === 'ADMIN'} startInvite={inviteFromDashboard} onInviteConsumed={() => setInviteFromDashboard(false)} />}
        {view === 'events' && <EventsPage weddingId={workspace.wedding_id} canManage={canManageEvents} onBack={() => setView('dashboard')} onChanged={() => { void refreshEventSummary() }} />}
        {view === 'tasks' && <TasksPage weddingId={workspace.wedding_id} currentUserId={user.id} currentUserName={user.full_name} canManage={canManageTasks} onBack={() => setView('dashboard')} onChanged={() => { void refreshTaskSummary() }} />}
        {view === 'guests' && <GuestsPage weddingId={workspace.wedding_id} canManage={workspace.permissions.guests === 'MANAGE'} onBack={() => setView('dashboard')} onChanged={() => { void refreshGuestSummary() }} startCreate={guestCreateRequested} onCreateConsumed={() => setGuestCreateRequested(false)} />}
        <div hidden={view !== 'dashboard'}>
        <header className="workspace-welcome"><h1>Welcome to your wedding workspace.</h1><p>{wedding.welcome_message || 'Your beautiful beginning starts here. Let’s bring every detail together.'}</p></header>
        <section className="workspace-banner" id="workspace-details"><div><small>Wedding Workspace</small><h2>{title}</h2><p><Icon name="calendar" />{weddingDate(wedding)} <i>•</i> {location}</p></div><div className="workspace-countdown">{countdown === null ? <><b>Dates</b><span>to be decided</span></> : <><b>{countdown <= 0 ? 'Today' : `${countdown} Days to go`}</b><span>Until the celebration begins</span></>}</div>{canManageDetails && <button onClick={() => setEditing(true)}><Icon name="edit" />Edit wedding details</button>}</section>
        <section className="workspace-actions"><button onClick={() => setEventDialogOpen(true)} disabled={!canManageEvents}><Icon name="calendar" />Add event</button><button onClick={() => setView('tasks')} disabled={!canManageTasks}><Icon name="check" />Create task</button><button onClick={() => { setGuestCreateRequested(true); setView('guests') }} disabled={workspace.permissions.guests !== 'MANAGE'}><Icon name="people" />Add guest</button><button disabled><Icon name="wallet" />Add expense</button></section>
        <section className="workspace-getting"><header><div><h2>Let’s bring your wedding to life.</h2><p>Start with a few simple steps to make your workspace your own.</p></div><span>1 of 5 completed</span></header><div>{[['calendar', 'Add your first wedding event'], ['check', 'Create your first planning task'], ['people', 'Start building your guest list'], ['people', 'Invite your partner or planning team'], ['store', 'Add your first vendor']].map(([icon, label]) => <article key={label}><Icon name={icon as 'calendar'} /><span>{label}</span><b>→</b></article>)}</div></section>
        <section className="workspace-metrics">
          <article><small>Events</small><strong>{canViewEvents ? eventTotal : '—'}</strong><button className="workspace-metric-link" disabled={!canViewEvents} onClick={() => setView('events')}>View all events</button></article>
          <article><small>Tasks</small><strong>{canViewTasks ? taskTotal : '—'}</strong><button className="workspace-metric-link" disabled={!canViewTasks} onClick={() => setView('tasks')}>View all tasks</button></article>
          <article><small>Guest Households</small><strong>{canUseGuests(workspace.permissions) ? guestTotal : '—'}</strong><button className="workspace-metric-link" disabled={!canUseGuests(workspace.permissions)} onClick={() => setView('guests')}>View guests</button></article>
          <article><small>RSVP Responses</small><strong>—</strong><span>Available in the RSVP phase</span></article>
          <article><small>Recorded Costs</small><strong>{settings.currency_code === 'INR' ? '₹0' : '—'}</strong><span>Available in a later phase</span></article>
          <article><small>Vendors</small><strong>—</strong><span>Available in a later phase</span></article>
        </section>
        <section className="workspace-grid"><article className="workspace-card" id="upcoming-events"><header><h2>Upcoming events</h2><Icon name="calendar" /></header>{eventsError ? <p>{eventsError}</p> : events.length ? <ul className="workspace-event-list">{events.slice(0, 3).map((item) => <li key={item.id}><strong>{item.name}</strong><span>{eventDateTime(item.start_at)}{item.venue_name ? ` · ${item.venue_name}` : ''}</span></li>)}</ul> : <p>{canViewEvents ? 'No events added yet. Start building your wedding schedule.' : 'You do not have permission to view events.'}</p>}<div className="workspace-card-actions">{canManageEvents && <button onClick={() => setEventDialogOpen(true)}><Icon name="calendar" />Add event</button>}{canViewEvents && <button onClick={() => setView('events')}>View all events</button>}</div></article><article className="workspace-card"><header><h2>Tasks & responsibilities</h2><Icon name="check" /></header>{tasksError ? <p>{tasksError}</p> : tasks.length ? <ul className="workspace-event-list">{tasks.slice(0, 3).map((task) => <li key={task.id}><strong>{task.status === 'COMPLETED' ? '✓ ' : ''}{task.title}</strong><span>{task.due_date ? `Due ${task.due_date}` : 'No due date'} · {task.priority.toLowerCase()}</span></li>)}</ul> : <p>{canViewTasks ? 'No planning tasks yet. Create a task and start sharing responsibilities.' : 'You do not have permission to view tasks.'}</p>}<div className="workspace-card-actions">{canManageTasks && <button onClick={() => setView('tasks')}><Icon name="check" />Create a task</button>}{canViewTasks && <button onClick={() => setView('tasks')}>View all tasks</button>}</div></article><DashboardCard title="Guest & RSVP overview" icon="people" text="Your guest list and RSVP information will appear here once the Guest Service is available." action="Guests & Invitations" /><DashboardCard title="Expense overview" icon="wallet" text="Costs and vendor expenses will appear here once the Vendor & Expense Service is available." action="Expense Tracker" /><DashboardCard title="Your vendors" icon="store" text="Your selected vendors will appear here once the Vendor & Expense Service is available." action="My Vendors" />
          <article className="workspace-card workspace-team"><header><h2>Planning together</h2><Icon name="people" /></header>{members.length ? members.map((member) => <div className="workspace-member" key={member.id}><span>{member.user_id === user.id ? initials(user.full_name) : 'CO'}</span><div><strong>{member.user_id === user.id ? user.full_name : 'Workspace member'}</strong><small>{member.user_id === user.id ? 'You' : 'Organiser'}</small></div><em>{member.role === 'ADMIN' ? 'Admin' : 'Manager'}</em></div>) : <p>Members and invitations will appear here as your planning team grows.</p>}{workspace.role === 'ADMIN' && <button onClick={() => openMembers(true)}><Icon name="people" />Invite a member</button>}</article>
        </section>
        <section className="workspace-activity"><header><h2>Recent activity</h2><span>Activity log will be available later</span></header><p><i />Your wedding workspace was created. <small>Welcome to CoterieAI</small></p></section>
        </div>
      </main>
      {editing && <div className="workspace-dialog-backdrop" role="presentation"><form className="workspace-dialog" onSubmit={saveWeddingDetails}><header><div><p>WEDDING DETAILS</p><h2>Edit your workspace</h2></div><button type="button" aria-label="Close" onClick={() => setEditing(false)}>×</button></header><label>Bride's name<input name="bride_name" defaultValue={wedding.bride_name} required /></label><label>Groom's name<input name="groom_name" defaultValue={wedding.groom_name} required /></label><label>Wedding location<input name="location_name" defaultValue={wedding.primary_location?.name || ''} required /></label><label>Address <span>(optional)</span><input name="location_address" defaultValue={wedding.primary_location?.address || ''} /></label><label>Welcome message <span>(optional)</span><textarea name="welcome_message" defaultValue={wedding.welcome_message || ''} rows={3} /></label>{editError && <p className="workspace-dialog-error">{editError}</p>}<footer><button type="button" onClick={() => setEditing(false)}>Cancel</button><button type="submit" disabled={saving}>{saving ? 'Saving…' : 'Save changes'}</button></footer></form></div>}
      {eventDialogOpen && <div className="workspace-dialog-backdrop" role="presentation"><form className="workspace-dialog" onSubmit={createEvent}><header><div><p>EVENTS & SCHEDULE</p><h2>Add a wedding event</h2></div><button type="button" aria-label="Close" onClick={() => setEventDialogOpen(false)}>×</button></header><label>Event name<input name="name" placeholder="e.g. Mehendi Evening" maxLength={150} required /></label><div className="workspace-dialog-grid"><label>Starts <span>(optional)</span><input name="start_at" type="datetime-local" /></label><label>Ends <span>(optional)</span><input name="end_at" type="datetime-local" /></label></div><label>Venue <span>(optional)</span><input name="venue_name" placeholder="Venue name" maxLength={200} /></label><div className="workspace-dialog-grid"><label>City <span>(optional)</span><input name="city" placeholder="Udaipur" maxLength={100} /></label><label>Country code <span>(optional)</span><input name="country_code" placeholder="IN" maxLength={2} /></label></div><label>Dress code <span>(optional)</span><input name="dress_code" placeholder="Pastel Indian wear" maxLength={150} /></label><label>Description <span>(optional)</span><textarea name="description" placeholder="A few details about this celebration" rows={3} /></label>{eventError && <p className="workspace-dialog-error">{eventError}</p>}<footer><button type="button" onClick={() => setEventDialogOpen(false)} disabled={eventSaving}>Cancel</button><button type="submit" disabled={eventSaving}>{eventSaving ? 'Creating…' : 'Create event'}</button></footer></form></div>}
    </section>
  </div>
}

function DashboardCard({ title, icon, text, action }: { title: string; icon: 'calendar' | 'check' | 'people' | 'wallet' | 'store'; text: string; action: string }) {
  return <article className="workspace-card"><header><h2>{title}</h2><Icon name={icon} /></header><p>{text}</p><button disabled><Icon name={icon} />{action}</button></article>
}

function WorkspaceSettings({ settings, canManage, saving, error, onSave }: { settings: WeddingSettings; canManage: boolean; saving: boolean; error: string; onSave: (event: React.FormEvent<HTMLFormElement>) => void }) {
  return <section className="workspace-settings-page">
    <header><p className="workspace-kicker">WORKSPACE PREFERENCES</p><h1>Account settings</h1><p>Choose how dates, times, RSVP responses and your photo gallery work in this wedding workspace.</p></header>
    <form className="workspace-settings-card" onSubmit={onSave}>
      <section><h2>Regional preferences</h2><p>These preferences shape how information is shown throughout your workspace.</p><div className="workspace-settings-grid"><label>Timezone<select name="timezone" defaultValue={settings.timezone} disabled={!canManage}><option value="Asia/Kolkata">Asia/Kolkata</option><option value="Asia/Dubai">Asia/Dubai</option><option value="Europe/London">Europe/London</option><option value="America/New_York">America/New_York</option></select></label><label>Currency<select name="currency_code" defaultValue={settings.currency_code} disabled={!canManage}><option value="INR">INR — Indian Rupee</option><option value="USD">USD — US Dollar</option><option value="GBP">GBP — British Pound</option><option value="AED">AED — UAE Dirham</option></select></label><label>Date format<select name="date_format" defaultValue={settings.date_format} disabled={!canManage}><option value="DD_MMM_YYYY">14 February 2027</option><option value="DD_MM_YYYY">14/02/2027</option></select></label><label>Time format<select name="time_format" defaultValue={settings.time_format} disabled={!canManage}><option value="12H">12-hour clock</option><option value="24H">24-hour clock</option></select></label><label>Default language<input name="default_language" defaultValue={settings.default_language} maxLength={10} disabled={!canManage} /></label></div></section>
      <section><h2>Guest and gallery access</h2><p>Control when guests can respond and who can see your photo gallery.</p><div className="workspace-settings-grid"><label>Gallery visibility<select name="gallery_visibility" defaultValue={settings.gallery_visibility} disabled={!canManage}><option value="PRIVATE">Private — workspace members only</option><option value="LINK_ONLY">Link only — people with the link</option><option value="PUBLIC">Public — anyone can view</option></select></label><label className="workspace-toggle"><input name="rsvp_submissions_open" type="checkbox" defaultChecked={settings.rsvp_submissions_open} disabled={!canManage} /><span><strong>Accept RSVP responses</strong><small>Guests can submit or update an RSVP once invitations are available.</small></span></label></div></section>
      {error && <p className="workspace-dialog-error">{error}</p>}
      {canManage ? <footer><button type="submit" disabled={saving}>{saving ? 'Saving…' : 'Save settings'}</button></footer> : <p className="workspace-settings-note">You can view these settings, but only a member with wedding-details management permission can change them.</p>}
    </form>
  </section>
}

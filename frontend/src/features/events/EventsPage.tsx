import { useEffect, useState } from 'react'
import { eventsApi, type EventCreateInput, type EventSchedule, type ScheduleInput, type WeddingEvent } from './eventsApi'
import './eventsPage.css'

type Modal = 'event-create' | 'event-edit' | 'schedule-create' | 'schedule-edit' | null

function eventTime(value: string | null) {
  if (!value) return 'Date to be decided'
  return new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'short', year: 'numeric', hour: 'numeric', minute: '2-digit' }).format(new Date(value))
}

function datetimeLocal(value: string | null) {
  return value ? new Date(value).toISOString().slice(0, 16) : ''
}

function asIso(value: string) {
  return value ? new Date(value).toISOString() : null
}

export function EventsPage({ weddingId, canManage, onBack, onChanged }: { weddingId: string; canManage: boolean; onBack: () => void; onChanged: () => void }) {
  const [events, setEvents] = useState<WeddingEvent[]>([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [selected, setSelected] = useState<WeddingEvent | null>(null)
  const [schedules, setSchedules] = useState<EventSchedule[]>([])
  const [scheduleLoading, setScheduleLoading] = useState(false)
  const [modal, setModal] = useState<Modal>(null)
  const [editingSchedule, setEditingSchedule] = useState<EventSchedule | null>(null)
  const [saving, setSaving] = useState(false)
  const [replacingAgenda, setReplacingAgenda] = useState(false)
  const [formError, setFormError] = useState('')

  async function loadEvents() {
    setLoading(true)
    setError('')
    try {
      const result = await eventsApi.list(weddingId, { page, limit: 12, search })
      setEvents(result.data)
      setTotal(result.meta.total_items)
      if (selected && !result.data.some((item) => item.id === selected.id)) setSelected(null)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'We could not load events.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { void loadEvents() }, [weddingId, page])

  async function openEvent(event: WeddingEvent) {
    setSelected(event)
    setScheduleLoading(true)
    try {
      const result = await eventsApi.listSchedule(weddingId, event.id)
      setSchedules(result.data)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'We could not load this event agenda.')
      setSchedules([])
    } finally {
      setScheduleLoading(false)
    }
  }

  function closeModal() {
    setModal(null)
    setEditingSchedule(null)
    setFormError('')
  }

  function eventPayload(form: FormData): EventCreateInput {
    const text = (field: string) => String(form.get(field) || '').trim()
    return {
      name: text('name'),
      description: text('description') || null,
      start_at: asIso(text('start_at')),
      end_at: asIso(text('end_at')),
      venue_name: text('venue_name') || null,
      formatted_address: text('formatted_address') || null,
      city: text('city') || null,
      state: text('state') || null,
      country_code: text('country_code').toUpperCase() || null,
      dress_code: text('dress_code') || null,
      display_order: selected?.display_order || total,
    }
  }

  async function saveEvent(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = eventPayload(new FormData(event.currentTarget))
    setSaving(true)
    setFormError('')
    try {
      if (modal === 'event-edit' && selected) {
        const updated = await eventsApi.update(weddingId, selected.id, data)
        setSelected(updated)
      } else {
        const created = await eventsApi.create(weddingId, data, crypto.randomUUID())
        await openEvent(created)
      }
      closeModal()
      await loadEvents()
      onChanged()
    } catch (cause) {
      setFormError(cause instanceof Error ? cause.message : 'We could not save this event.')
    } finally {
      setSaving(false)
    }
  }

  async function deleteEvent() {
    if (!selected || !window.confirm(`Delete “${selected.name}”? Its agenda will be hidden too.`)) return
    try {
      await eventsApi.remove(weddingId, selected.id)
      setSelected(null)
      setSchedules([])
      await loadEvents()
      onChanged()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'We could not delete this event.')
    }
  }

  async function saveSchedule(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!selected) return
    const form = new FormData(event.currentTarget)
    const text = (field: string) => String(form.get(field) || '').trim()
    const data: ScheduleInput = {
      title: text('title'),
      description: text('description') || null,
      start_at: new Date(text('start_at')).toISOString(),
      end_at: asIso(text('end_at')),
      display_order: schedules.length,
    }
    setSaving(true)
    setFormError('')
    try {
      if (modal === 'schedule-edit' && editingSchedule) {
        await eventsApi.updateSchedule(weddingId, selected.id, editingSchedule.id, data)
      } else {
        await eventsApi.createSchedule(weddingId, selected.id, data, crypto.randomUUID())
      }
      await openEvent(selected)
      closeModal()
    } catch (cause) {
      setFormError(cause instanceof Error ? cause.message : 'We could not save this agenda item.')
    } finally {
      setSaving(false)
    }
  }

  async function deleteSchedule(schedule: EventSchedule) {
    if (!selected || !window.confirm(`Delete “${schedule.title}” from this agenda?`)) return
    try {
      await eventsApi.removeSchedule(weddingId, selected.id, schedule.id)
      await openEvent(selected)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'We could not delete this agenda item.')
    }
  }

  function moveSchedule(scheduleId: string, direction: -1 | 1) {
    setSchedules((current) => {
      const index = current.findIndex((schedule) => schedule.id === scheduleId)
      const nextIndex = index + direction
      if (index < 0 || nextIndex < 0 || nextIndex >= current.length) return current
      const next = [...current]
      ;[next[index], next[nextIndex]] = [next[nextIndex], next[index]]
      return next.map((schedule, displayOrder) => ({ ...schedule, display_order: displayOrder }))
    })
  }

  async function saveAgendaOrder() {
    if (!selected) return
    setReplacingAgenda(true)
    setError('')
    try {
      const updated = await eventsApi.replaceSchedule(weddingId, selected.id, schedules.map((schedule, displayOrder) => ({
        id: schedule.id,
        title: schedule.title,
        description: schedule.description,
        start_at: schedule.start_at,
        end_at: schedule.end_at,
        display_order: displayOrder,
      })))
      setSchedules(updated)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'We could not save the agenda order.')
    } finally {
      setReplacingAgenda(false)
    }
  }

  const selectedEvent = (selected && events.find((item) => item.id === selected.id)) || selected
  const eventFormValues = modal === 'event-edit' ? selectedEvent : null

  return <section className="events-page">
    <header className="events-page-header"><div><p className="workspace-kicker">PLANNING</p><h1>Events &amp; Schedule</h1><p>Plan every ceremony and keep its details and agenda together.</p></div><div><button className="events-secondary-button" onClick={onBack}>Back to dashboard</button>{canManage && <button className="events-primary-button" onClick={() => setModal('event-create')}>+ Add event</button>}</div></header>
    <section className="events-toolbar"><input value={search} placeholder="Search events" onChange={(event) => setSearch(event.target.value)} onKeyDown={(event) => { if (event.key === 'Enter') { setPage(1); void loadEvents() } }} /><button className="events-secondary-button" onClick={() => { setPage(1); void loadEvents() }}>Search</button><span>{total} event{total === 1 ? '' : 's'}</span></section>
    {error && <p className="events-error">{error}</p>}
    <div className="events-layout"><section className="events-list">{loading ? <p className="events-empty">Loading events…</p> : events.length ? events.map((event) => <button className={`event-row ${selectedEvent?.id === event.id ? 'is-selected' : ''}`} key={event.id} onClick={() => void openEvent(event)}><strong>{event.name}</strong><span>{eventTime(event.start_at)}</span><small>{event.venue_name || event.city || 'Location to be decided'}</small></button>) : <div className="events-empty"><h2>No events yet</h2><p>Create your first ceremony, celebration, or gathering.</p>{canManage && <button className="events-primary-button" onClick={() => setModal('event-create')}>Add an event</button>}</div>}{total > 12 && <footer className="events-pagination"><button disabled={page === 1} onClick={() => setPage((value) => value - 1)}>Previous</button><span>Page {page}</span><button disabled={page * 12 >= total} onClick={() => setPage((value) => value + 1)}>Next</button></footer>}</section>
      <section className="event-detail">{selectedEvent ? <><header><div><p className="workspace-kicker">EVENT DETAILS</p><h2>{selectedEvent.name}</h2><p>{eventTime(selectedEvent.start_at)}{selectedEvent.end_at ? ` – ${eventTime(selectedEvent.end_at)}` : ''}</p></div>{canManage && <div className="event-detail-actions"><button onClick={() => setModal('event-edit')}>Edit</button><button className="events-danger-button" onClick={() => void deleteEvent()}>Delete</button></div>}</header><dl><div><dt>Venue</dt><dd>{selectedEvent.venue_name || 'Not added'}</dd></div><div><dt>Location</dt><dd>{[selectedEvent.city, selectedEvent.state, selectedEvent.country_code].filter(Boolean).join(', ') || 'Not added'}</dd></div><div><dt>Dress code</dt><dd>{selectedEvent.dress_code || 'Not added'}</dd></div></dl>{selectedEvent.description && <p className="event-description">{selectedEvent.description}</p>}<section className="event-agenda"><header><div><h2>Agenda</h2><p>Activities within {selectedEvent.name}.</p></div>{canManage && <div className="event-agenda-actions"><button className="events-secondary-button" disabled={schedules.length < 2 || replacingAgenda} onClick={() => void saveAgendaOrder()}>{replacingAgenda ? 'Saving order…' : 'Save agenda order'}</button><button className="events-primary-button" onClick={() => setModal('schedule-create')}>+ Add agenda item</button></div>}</header>{scheduleLoading ? <p>Loading agenda…</p> : schedules.length ? <ol>{schedules.map((schedule, index) => <li key={schedule.id}><time>{eventTime(schedule.start_at)}</time><div><strong>{schedule.title}</strong>{schedule.description && <p>{schedule.description}</p>}{schedule.end_at && <small>Ends {eventTime(schedule.end_at)}</small>}</div>{canManage && <span><button disabled={index === 0} onClick={() => moveSchedule(schedule.id, -1)}>↑</button><button disabled={index === schedules.length - 1} onClick={() => moveSchedule(schedule.id, 1)}>↓</button><button onClick={() => { setEditingSchedule(schedule); setModal('schedule-edit') }}>Edit</button><button onClick={() => void deleteSchedule(schedule)}>Delete</button></span>}</li>)}</ol> : <p className="events-empty">No agenda items have been added yet.</p>}</section></> : <div className="events-empty events-detail-empty"><h2>Select an event</h2><p>Choose an event to view every detail and its agenda.</p></div>}</section></div>
    {modal && <div className="workspace-dialog-backdrop" role="presentation"><form className="workspace-dialog events-dialog" onSubmit={modal.startsWith('schedule') ? saveSchedule : saveEvent}><header><div><p>{modal.startsWith('schedule') ? 'EVENT AGENDA' : 'EVENT DETAILS'}</p><h2>{modal === 'event-create' ? 'Add event' : modal === 'event-edit' ? 'Edit event' : modal === 'schedule-create' ? 'Add agenda item' : 'Edit agenda item'}</h2></div><button type="button" onClick={closeModal}>×</button></header>{modal.startsWith('schedule') ? <><label>Title<input name="title" defaultValue={editingSchedule?.title || ''} required maxLength={200} /></label><div className="workspace-dialog-grid"><label>Starts<input name="start_at" type="datetime-local" defaultValue={datetimeLocal(editingSchedule?.start_at || null)} required /></label><label>Ends <span>(optional)</span><input name="end_at" type="datetime-local" defaultValue={datetimeLocal(editingSchedule?.end_at || null)} /></label></div><label>Description <span>(optional)</span><textarea name="description" defaultValue={editingSchedule?.description || ''} rows={3} /></label></> : <><label>Event name<input name="name" defaultValue={eventFormValues?.name || ''} required maxLength={150} /></label><div className="workspace-dialog-grid"><label>Starts <span>(optional)</span><input name="start_at" type="datetime-local" defaultValue={datetimeLocal(eventFormValues?.start_at || null)} /></label><label>Ends <span>(optional)</span><input name="end_at" type="datetime-local" defaultValue={datetimeLocal(eventFormValues?.end_at || null)} /></label></div><label>Venue <span>(optional)</span><input name="venue_name" defaultValue={eventFormValues?.venue_name || ''} maxLength={200} /></label><div className="workspace-dialog-grid"><label>City <span>(optional)</span><input name="city" defaultValue={eventFormValues?.city || ''} maxLength={100} /></label><label>Country code <span>(optional)</span><input name="country_code" defaultValue={eventFormValues?.country_code || ''} maxLength={2} /></label></div><label>State <span>(optional)</span><input name="state" defaultValue={eventFormValues?.state || ''} maxLength={100} /></label><label>Dress code <span>(optional)</span><input name="dress_code" defaultValue={eventFormValues?.dress_code || ''} maxLength={150} /></label><label>Description <span>(optional)</span><textarea name="description" defaultValue={eventFormValues?.description || ''} rows={3} /></label></>}{formError && <p className="workspace-dialog-error">{formError}</p>}<footer><button type="button" onClick={closeModal}>Cancel</button><button type="submit" disabled={saving}>{saving ? 'Saving…' : 'Save'}</button></footer></form></div>}
  </section>
}

import { useEffect, useState } from 'react'
import { eventsApi, type WeddingEvent } from '../events/eventsApi'
import { guestsApi, type GuestHousehold, type GuestInput, type RsvpStatus } from './guestsApi'
import './guestsPage.css'
import './guestsInvitation.css'

type Modal = 'create' | 'edit' | null

function rsvpStatus(guest: GuestHousehold): RsvpStatus {
  return guest.rsvp?.status || 'PENDING'
}

function assignedEventNames(guest: GuestHousehold, events: WeddingEvent[]) {
  const names = events.filter((event) => guest.invited_event_ids.includes(event.id)).map((event) => event.name)
  return names.length ? names.join(', ') : 'No events selected'
}

export function GuestsPage({ weddingId, canManage, onBack, onChanged, startCreate = false, onCreateConsumed }: {
  weddingId: string
  canManage: boolean
  onBack: () => void
  onChanged: () => void
  startCreate?: boolean
  onCreateConsumed?: () => void
}) {
  const [guests, setGuests] = useState<GuestHousehold[]>([])
  const [events, setEvents] = useState<WeddingEvent[]>([])
  const [selected, setSelected] = useState<GuestHousehold | null>(null)
  const [page, setPage] = useState(1)
  const [total, setTotal] = useState(0)
  const [search, setSearch] = useState('')
  const [eventId, setEventId] = useState('')
  const [status, setStatus] = useState<RsvpStatus | ''>('')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [formError, setFormError] = useState('')
  const [modal, setModal] = useState<Modal>(null)
  const [invitationUrl, setInvitationUrl] = useState('')
  const [invitationSaving, setInvitationSaving] = useState(false)

  async function loadGuests() {
    setLoading(true); setError('')
    try {
      const result = await guestsApi.list(weddingId, { page, limit: 12, search, event_id: eventId || undefined, rsvp_status: status || undefined })
      setGuests(result.data); setTotal(result.meta.total)
      if (selected && !result.data.some((guest) => guest.id === selected.id)) setSelected(null)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'We could not load guest households.')
    } finally { setLoading(false) }
  }

  useEffect(() => { void loadGuests() }, [weddingId, page])
  useEffect(() => { void eventsApi.list(weddingId, { limit: 100 }).then((result) => setEvents(result.data)).catch(() => setEvents([])) }, [weddingId])
  useEffect(() => {
    if (startCreate && canManage) { setModal('create'); onCreateConsumed?.() }
  }, [startCreate, canManage, onCreateConsumed])

  function closeModal() { setModal(null); setFormError('') }

  function inputFrom(form: FormData): GuestInput {
    const text = (name: string) => String(form.get(name) || '').trim()
    return {
      contact_name: text('contact_name'),
      email: text('email') || null,
      phone_number: text('phone_number') || null,
      permitted_attendees: Number(text('permitted_attendees')),
      notes: text('notes') || null,
      invited_event_ids: form.getAll('event_ids').map(String),
    }
  }

  async function saveGuest(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const input = inputFrom(new FormData(event.currentTarget))
    if (!input.email && !input.phone_number) { setFormError('Provide an email address or phone number.'); return }
    setSaving(true); setFormError('')
    try {
      let saved: GuestHousehold
      if (modal === 'edit' && selected) {
        saved = await guestsApi.update(weddingId, selected.id, {
          contact_name: input.contact_name, email: input.email, phone_number: input.phone_number,
          permitted_attendees: input.permitted_attendees, notes: input.notes,
        })
        saved = await guestsApi.replaceEvents(weddingId, selected.id, input.invited_event_ids)
      } else {
        saved = await guestsApi.create(weddingId, input)
      }
      setSelected(saved); closeModal(); await loadGuests(); onChanged()
    } catch (cause) {
      setFormError(cause instanceof Error ? cause.message : 'We could not save this guest household.')
    } finally { setSaving(false) }
  }

  async function removeGuest() {
    if (!selected || !window.confirm(`Remove ${selected.contact_name} from this guest list?`)) return
    try {
      await guestsApi.remove(weddingId, selected.id)
      setSelected(null); await loadGuests(); onChanged()
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'We could not remove this guest household.') }
  }

  async function createOrResendInvitation(resend: boolean) {
    if (!selected) return
    setInvitationSaving(true); setError('')
    try {
      const invitation = resend
        ? await guestsApi.resendInvitation(weddingId, selected.id)
        : await guestsApi.createInvitation(weddingId, selected.id)
      setInvitationUrl(invitation.invitation_url)
      await loadGuests(); onChanged()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'We could not create this invitation.')
    } finally { setInvitationSaving(false) }
  }

  async function revokeInvitation() {
    if (!selected || !window.confirm(`Revoke the active invitation for ${selected.contact_name}?`)) return
    setInvitationSaving(true); setError('')
    try {
      await guestsApi.revokeInvitation(weddingId, selected.id)
      setInvitationUrl('')
      await loadGuests(); onChanged()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'We could not revoke this invitation.')
    } finally { setInvitationSaving(false) }
  }

  async function copyInvitationLink() {
    if (!invitationUrl) return
    try { await navigator.clipboard.writeText(invitationUrl) }
    catch { setError('We could not copy the invitation link. Please copy it from the field below.') }
  }

  const selectedGuest = (selected && guests.find((guest) => guest.id === selected.id)) || selected

  return <section className="guests-page">
    <header className="guests-page-header"><div><p className="workspace-kicker">GUEST MANAGEMENT</p><h1>Guests &amp; Invitations</h1><p>Keep every household, their event access, and their RSVP in one thoughtful place.</p></div><div><button className="guests-secondary-button" onClick={onBack}>Back to dashboard</button>{canManage && <button className="guests-primary-button" onClick={() => setModal('create')}>+ Add guest</button>}</div></header>
    <section className="guests-toolbar"><input value={search} placeholder="Search name, email, or phone" onChange={(event) => setSearch(event.target.value)} onKeyDown={(event) => { if (event.key === 'Enter') { setPage(1); void loadGuests() } }} /><select value={eventId} onChange={(event) => { setEventId(event.target.value); setPage(1) }}><option value="">All events</option>{events.map((event) => <option key={event.id} value={event.id}>{event.name}</option>)}</select><select value={status} onChange={(event) => { setStatus(event.target.value as RsvpStatus | ''); setPage(1) }}><option value="">All RSVP statuses</option><option value="PENDING">Pending</option><option value="ACCEPTED">Accepted</option><option value="DECLINED">Declined</option></select><button className="guests-secondary-button" onClick={() => { setPage(1); void loadGuests() }}>Search</button><span>{total} household{total === 1 ? '' : 's'}</span></section>
    {error && <p className="guests-error">{error}</p>}
    <div className="guests-layout"><section className="guests-list">{loading ? <p className="guests-empty">Loading guest households…</p> : guests.length ? guests.map((guest) => <button className={`guest-row ${selectedGuest?.id === guest.id ? 'is-selected' : ''}`} key={guest.id} onClick={() => setSelected(guest)}><span>{guest.contact_name.slice(0, 1).toUpperCase()}</span><div><strong>{guest.contact_name}</strong><small>{guest.email || guest.phone_number}</small></div><em className={`rsvp-${rsvpStatus(guest).toLowerCase()}`}>{rsvpStatus(guest).toLowerCase()}</em></button>) : <div className="guests-empty"><h2>No guests yet</h2><p>Start your guest list by adding a household or family.</p>{canManage && <button className="guests-primary-button" onClick={() => setModal('create')}>Add a guest</button>}</div>}{total > 12 && <footer className="guests-pagination"><button disabled={page === 1} onClick={() => setPage((value) => value - 1)}>Previous</button><span>Page {page}</span><button disabled={page * 12 >= total} onClick={() => setPage((value) => value + 1)}>Next</button></footer>}</section>
      <section className="guest-detail">{selectedGuest ? <><header><div><p className="workspace-kicker">GUEST HOUSEHOLD</p><h2>{selectedGuest.contact_name}</h2><p>{selectedGuest.email || selectedGuest.phone_number}</p></div>{canManage && <div className="guest-detail-actions"><button onClick={() => setModal('edit')}>Edit</button><button className="guests-danger-button" onClick={() => void removeGuest()}>Remove</button></div>}</header><dl><div><dt>Permitted attendees</dt><dd>{selectedGuest.permitted_attendees}</dd></div><div><dt>RSVP</dt><dd className={`rsvp-${rsvpStatus(selectedGuest).toLowerCase()}`}>{rsvpStatus(selectedGuest).toLowerCase()}</dd></div><div><dt>Events</dt><dd>{selectedGuest.invited_event_ids.length}</dd></div></dl><section className="guest-detail-section"><h3>Contact details</h3><p>{selectedGuest.email || 'No email address'}<br />{selectedGuest.phone_number || 'No phone number'}</p></section><section className="guest-detail-section"><h3>Invited events</h3><p>{assignedEventNames(selectedGuest, events)}</p></section>{selectedGuest.notes && <section className="guest-detail-section"><h3>Notes</h3><p>{selectedGuest.notes}</p></section>}<section className="guest-rsvp-note"><strong>RSVP responses will appear here.</strong><span>Guest invitation links and public RSVP submission are part of the next phase.</span></section></> : <div className="guests-empty guest-detail-empty"><h2>Select a household</h2><p>Choose a guest household to view their details and event invitations.</p></div>}</section></div>
    {selectedGuest && <section className="guest-invitation-panel"><div><p className="workspace-kicker">GUEST INVITATION</p><h2>{selectedGuest.invitation ? selectedGuest.invitation.status === 'ACTIVE' ? 'Invitation is active' : 'Invitation has expired' : 'Invite this household'}</h2><p>{selectedGuest.invitation ? `Expires ${new Intl.DateTimeFormat('en-IN', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(selectedGuest.invitation.expires_at))}. ${selectedGuest.invitation.notification_state === 'PENDING' ? 'Email delivery is waiting to be queued.' : selectedGuest.invitation.notification_state === 'ENQUEUED' ? 'Invitation email is queued for delivery.' : selectedGuest.email ? 'Link created; email delivery was not enabled when it was issued.' : 'Share the link manually.'}` : 'Create a secure link. Email delivery is queued only when this household has an email address.'}</p></div>{canManage && <div className="guest-invitation-panel-actions">{selectedGuest.invitation ? <><button disabled={invitationSaving} onClick={() => void createOrResendInvitation(true)}>Resend / replace</button><button disabled={invitationSaving} onClick={() => void revokeInvitation()}>Revoke</button></> : <button className="guests-primary-button" disabled={invitationSaving} onClick={() => void createOrResendInvitation(false)}>Create invitation</button>}</div>}{invitationUrl && <div className="guest-invitation-link"><label>Shareable invitation link<input readOnly value={invitationUrl} /></label><button onClick={() => void copyInvitationLink()}>Copy link</button></div>}</section>}
    {modal && <div className="workspace-dialog-backdrop" role="presentation"><form className="workspace-dialog guest-dialog" onSubmit={saveGuest}><header><div><p>GUEST HOUSEHOLD</p><h2>{modal === 'create' ? 'Add a guest' : 'Edit guest'}</h2></div><button type="button" onClick={closeModal}>×</button></header><label>Contact or family name<input name="contact_name" defaultValue={selectedGuest?.contact_name || ''} maxLength={150} required /></label><div className="workspace-dialog-grid"><label>Email address <span>(optional)</span><input name="email" type="email" defaultValue={selectedGuest?.email || ''} maxLength={255} /></label><label>Phone number <span>(optional)</span><input name="phone_number" defaultValue={selectedGuest?.phone_number || ''} maxLength={40} /></label></div><label>Permitted attendees<input name="permitted_attendees" type="number" min="1" max="1000" defaultValue={selectedGuest?.permitted_attendees || 1} required /></label><label>Invited events <span>(optional)</span><select className="guest-event-select" name="event_ids" multiple defaultValue={selectedGuest?.invited_event_ids || []}>{events.map((event) => <option key={event.id} value={event.id}>{event.name}</option>)}</select><small className="guest-form-note">Hold Ctrl/Cmd to select more than one event.</small></label><label>Notes <span>(optional)</span><textarea name="notes" defaultValue={selectedGuest?.notes || ''} rows={3} maxLength={2000} /></label>{formError && <p className="workspace-dialog-error">{formError}</p>}<footer><button type="button" onClick={closeModal} disabled={saving}>Cancel</button><button type="submit" disabled={saving}>{saving ? 'Saving…' : modal === 'create' ? 'Add guest' : 'Save changes'}</button></footer></form></div>}
  </section>
}

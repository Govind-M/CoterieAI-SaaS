import { useEffect, useState } from 'react'
import { publicInvitationApi, type PublicInvitation, type RsvpResult } from './publicInvitationApi'
import './guestInvitationPage.css'

function formatDate(value: string | null, timezone: string) {
  if (!value) return 'Timing to be confirmed'
  return new Intl.DateTimeFormat('en-IN', { dateStyle: 'medium', timeStyle: 'short', timeZone: timezone }).format(new Date(value))
}

export function GuestInvitationPage({ token }: { token: string | null }) {
  const [invitation, setInvitation] = useState<PublicInvitation>()
  const [result, setResult] = useState<RsvpResult>()
  const [status, setStatus] = useState<'ACCEPTED' | 'DECLINED'>('ACCEPTED')
  const [attendees, setAttendees] = useState(1)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!token) { setError('Invitation not found.'); setLoading(false); return }
    let active = true
    void publicInvitationApi.get(token).then((data) => {
      if (!active) return
      setInvitation(data)
      if (data.rsvp) { setStatus(data.rsvp.response_status); setAttendees(data.rsvp.attendee_count || 1) }
    }).catch((cause) => active && setError(cause instanceof Error ? cause.message : 'Invitation not found.')).finally(() => active && setLoading(false))
    return () => { active = false }
  }, [token])

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!token || !invitation) return
    setSaving(true); setError('')
    try {
      const value = status === 'DECLINED' ? 0 : attendees
      const saved = await publicInvitationApi.rsvp(token, status, value)
      setResult(saved)
      setInvitation({ ...invitation, rsvp: saved })
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'We could not save your RSVP.')
    } finally { setSaving(false) }
  }

  if (loading) return <main className="guest-invitation-status"><div><i /><p>Loading your invitation…</p></div></main>
  if (error && !invitation) return <main className="guest-invitation-status"><section><p className="guest-invitation-kicker">COTERIEAI WEDDING</p><h1>We could not find this invitation.</h1><p>{error}</p></section></main>
  if (!invitation) return null
  const saved = result || invitation.rsvp
  const declined = status === 'DECLINED'
  return <main className="guest-invitation-page"><header><a href="#/">coterie<span>AI</span></a></header><section className="guest-invitation-hero"><p className="guest-invitation-kicker">YOU ARE INVITED</p><h1>{invitation.wedding.title}</h1><p>{invitation.wedding.welcome_message || 'We would be delighted to celebrate this beautiful occasion with you.'}</p></section><section className="guest-invitation-card"><div className="guest-invitation-welcome"><p className="guest-invitation-kicker">PERSONAL INVITATION</p><h2>Hello, {invitation.household.contact_name}.</h2><p>Your household is invited for up to <strong>{invitation.household.permitted_attendees}</strong> attendee{invitation.household.permitted_attendees === 1 ? '' : 's'}.</p></div><section className="guest-invitation-events"><h2>Celebration details</h2>{invitation.events.length ? invitation.events.map((event) => <article key={event.id}><strong>{event.name}</strong><span>{formatDate(event.start_at, invitation.wedding.timezone)}</span>{event.venue_name && <span>{event.venue_name}</span>}{event.formatted_address && <small>{event.formatted_address}</small>}</article>) : <p>Event details will be shared shortly.</p>}</section><section className="guest-rsvp-form"><h2>{saved ? 'Your RSVP' : 'Will you be joining us?'}</h2>{saved && <p className="guest-rsvp-current">Currently recorded as <strong>{saved.response_status === 'ACCEPTED' ? `Attending · ${saved.attendee_count} attendee${saved.attendee_count === 1 ? '' : 's'}` : 'Not attending'}</strong>.</p>}{!invitation.rsvp_submissions_open ? <p className="guest-rsvp-closed">RSVP submissions are currently closed. Your existing response is preserved.</p> : <form onSubmit={submit}><fieldset disabled={saving}><label className="guest-rsvp-choice"><input type="radio" checked={status === 'ACCEPTED'} onChange={() => { setStatus('ACCEPTED'); if (attendees < 1) setAttendees(1) }} /> <span><strong>We’ll be there</strong><small>We are looking forward to celebrating with you.</small></span></label><label className="guest-rsvp-choice"><input type="radio" checked={declined} onChange={() => setStatus('DECLINED')} /> <span><strong>We can’t attend</strong><small>Thank you for letting the couple know.</small></span></label>{!declined && <label className="guest-rsvp-count">Number of attendees<select value={attendees} onChange={(event) => setAttendees(Number(event.target.value))}>{Array.from({ length: invitation.household.permitted_attendees }, (_, index) => index + 1).map((value) => <option key={value} value={value}>{value}</option>)}</select></label>}</fieldset>{error && <p className="guest-rsvp-error">{error}</p>}<button type="submit" disabled={saving}>{saving ? 'Saving your RSVP…' : saved ? 'Update RSVP' : 'Submit RSVP'}</button></form>}<small className="guest-rsvp-expiry">Invitation link expires {formatDate(invitation.expires_at, invitation.wedding.timezone)}.</small></section></section></main>
}

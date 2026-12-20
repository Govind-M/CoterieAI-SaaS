import { useEffect, useState } from 'react'
import { AuthLayout } from '../auth/components/AuthLayout'
import { invitationApi, InvitationApiError, type PendingInvitation } from './invitationApi'
import './invitations.css'

type Screen = 'loading' | 'ready' | 'working' | 'error'

function formatDate(value: string | null) {
  if (!value) return 'Date to be confirmed'
  return new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'long', year: 'numeric' }).format(new Date(`${value}T00:00:00`))
}

export function PendingInvitationsPage({ onAccepted, onEmpty, onSignIn }: { onAccepted: () => Promise<void>; onEmpty: () => void; onSignIn: () => void }) {
  const [screen, setScreen] = useState<Screen>('loading')
  const [invitations, setInvitations] = useState<PendingInvitation[]>([])
  const [message, setMessage] = useState('Looking for wedding workspace invitations…')

  async function load() {
    setScreen('loading')
    try {
      const result = await invitationApi.myPendingInvitations()
      if (!result.data.length) { onEmpty(); return }
      setInvitations(result.data)
      setScreen('ready')
      setMessage('Choose whether you would like to join one of these shared wedding workspaces.')
    } catch (cause) {
      const error = cause instanceof InvitationApiError ? cause : undefined
      setScreen('error')
      setMessage(error?.message || 'We could not load your invitations. Please try again.')
    }
  }

  useEffect(() => { void load() }, [])

  async function decide(invitationId: string, accept: boolean) {
    setScreen('working')
    setMessage(accept ? 'Joining the wedding workspace…' : 'Declining the invitation…')
    try {
      if (accept) { await invitationApi.acceptMyInvitation(invitationId); await onAccepted(); return }
      await invitationApi.declineMyInvitation(invitationId)
      await load()
    } catch (cause) {
      const error = cause instanceof InvitationApiError ? cause.message : 'We could not update this invitation. Please try again.'
      setScreen('error')
      setMessage(error)
    }
  }

  return <AuthLayout variant="login" onHome={() => { window.location.hash = '#/' }}>
    <div className="auth-heading"><p>Shared wedding workspace</p><h1>You have a wedding<br /><i>invitation.</i></h1><span>Review the invitation sent to your verified email address before joining the workspace.</span></div>
    <section className="invitation-accept-card pending-invitations-card">
      <h2>{screen === 'error' ? 'We could not open your invitations' : 'Wedding workspace invitations'}</h2>
      <p role="status">{message}</p>
      {(screen === 'loading' || screen === 'working') && <div className="pending-invitations-loading" aria-label="Loading" />}
      {screen === 'ready' && <div className="pending-invitations-list">{invitations.map((invitation) => <article className="pending-invitation" key={invitation.id}>
        <p className="pending-invitation-kicker">Wedding workspace invitation</p><h3>{invitation.wedding.title}</h3>
        <dl><div><dt>Celebration</dt><dd>{formatDate(invitation.wedding.wedding_date)}</dd></div><div><dt>Location</dt><dd>{invitation.wedding.location || 'To be confirmed'}</dd></div><div><dt>Your role</dt><dd>{invitation.intended_role === 'ADMIN' ? 'Administrator' : 'Planner / Manager'}</dd></div></dl>
        <div className="invitation-accept-actions"><button className="auth-submit" onClick={() => void decide(invitation.id, true)}>Accept and join</button><button className="invitation-decline" onClick={() => void decide(invitation.id, false)}>Decline invitation</button></div>
      </article>)}</div>}
      {screen === 'error' && <div className="invitation-accept-actions"><button className="auth-submit" onClick={() => void load()}>Try again</button><button className="invitation-decline" onClick={onSignIn}>Sign in again</button></div>}
    </section>
  </AuthLayout>
}

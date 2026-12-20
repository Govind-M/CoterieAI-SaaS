import { useEffect, useState } from 'react'
import { AuthLayout } from '../auth/components/AuthLayout'
import { refreshSession } from '../auth/authApi'
import { invitationApi, InvitationApiError } from './invitationApi'
import './invitations.css'

type InvitationScreen = 'checking' | 'sign-in' | 'ready' | 'working' | 'success' | 'error'

export function InvitationAcceptPage({
  token,
  onSignIn,
  onRegister,
  onComplete,
}: {
  token: string | null
  onSignIn: () => void
  onRegister: () => void
  onComplete: () => Promise<void>
}) {
  const [screen, setScreen] = useState<InvitationScreen>(token ? 'checking' : 'error')
  const [message, setMessage] = useState(token ? 'Checking your invitation…' : 'This invitation link is incomplete.')

  useEffect(() => {
    if (!token) return
    let active = true
    void refreshSession().then(() => {
      if (!active) return
      setScreen('ready')
      setMessage('You are ready to review this wedding workspace invitation.')
    }).catch(() => {
      if (!active) return
      setScreen('sign-in')
      setMessage('Sign in or create an account using the invited email address to continue.')
    })
    return () => { active = false }
  }, [token])

  async function decide(accept: boolean) {
    if (!token) return
    setScreen('working')
    setMessage(accept ? 'Accepting your invitation…' : 'Declining your invitation…')
    try {
      const result = accept
        ? await invitationApi.acceptInvitation(token)
        : await invitationApi.declineInvitation(token)
      if (accept && result.data.status === 'ACCEPTED') {
        setScreen('success')
        setMessage('You are now part of this wedding workspace. Opening your dashboard…')
        await onComplete()
        return
      }
      setScreen('success')
      setMessage('This invitation has been declined.')
      await onComplete()
    } catch (cause) {
      const error = cause instanceof InvitationApiError ? cause.message : 'We could not update this invitation. Please try again.'
      setScreen('error')
      setMessage(error)
    }
  }

  return <AuthLayout variant="login" onHome={() => { window.location.hash = '#/' }}>
    <div className="auth-heading">
      <p>Shared wedding workspace</p>
      <h1>You’re invited<br /><i>to plan together.</i></h1>
      <span>Join a shared CoterieAI wedding workspace and keep every beautiful detail in one place.</span>
    </div>
    <section className="invitation-accept-card">
      <h2>{screen === 'success' ? 'All set.' : screen === 'error' ? 'Invitation unavailable' : 'Wedding workspace invitation'}</h2>
      <p role="status">{message}</p>
      {screen === 'sign-in' && <div className="invitation-accept-actions"><button className="auth-submit" onClick={onSignIn}>Sign in to continue</button><button className="invitation-decline" onClick={onRegister}>Create an account</button></div>}
      {screen === 'ready' && <div className="invitation-accept-actions"><button className="auth-submit" onClick={() => void decide(true)}>Accept invitation</button><button className="invitation-decline" onClick={() => void decide(false)}>Decline invitation</button></div>}
      {screen === 'error' && token && <button className="auth-submit" onClick={() => setScreen('ready')}>Try again</button>}
    </section>
  </AuthLayout>
}

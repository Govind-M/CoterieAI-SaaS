import { useEffect, useState } from 'react'
import { AuthLayout } from './components/AuthLayout'
import { AuthApiError, verifyEmail } from './authApi'

interface VerifyEmailPageProps { onHome: () => void; onLogin: () => void }

export function VerifyEmailPage({ onHome, onLogin }: VerifyEmailPageProps) {
  const [message, setMessage] = useState('Verifying your email address…')
  const [complete, setComplete] = useState(false)

  useEffect(() => {
    const token = new URLSearchParams(window.location.search).get('token')
    if (!token) {
      setMessage('This verification link is incomplete. Please request a new email.')
      return
    }
    void verifyEmail(token)
      .then(() => { setComplete(true); setMessage('Your email is verified. You can now sign in.') })
      .catch((error) => setMessage(error instanceof AuthApiError ? error.message : 'We could not verify this email. Please request a new link.'))
  }, [])

  return <AuthLayout variant="register" onHome={onHome}><div className="auth-heading"><p>Almost there</p><h1>Verify your<br /><i>email address.</i></h1><span>We are confirming your account securely.</span></div><div className="verification-card"><h2>{complete ? 'You’re verified.' : 'Verification'}</h2><p role="status">{message}</p>{complete && <button className="auth-submit" onClick={onLogin}>Sign in</button>}<p className="auth-switch">Need a new link? Return to registration and request another verification email.</p></div></AuthLayout>
}

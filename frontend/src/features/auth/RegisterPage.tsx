import { useState } from 'react'
import type { FormEvent } from 'react'
import { AuthLayout } from './components/AuthLayout'
import { PasswordField } from './components/PasswordField'
import { AuthApiError, register, resendVerification } from './authApi'
import { validateRegistration, type FieldErrors } from './validation'

interface RegisterPageProps { onLogin: () => void; onHome: () => void }

export function RegisterPage({ onLogin, onHome }: RegisterPageProps) {
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmation, setConfirmation] = useState('')
  const [errors, setErrors] = useState<FieldErrors>({})
  const [message, setMessage] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [registered, setRegistered] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const nextErrors = validateRegistration(fullName, email, password, confirmation)
    setErrors(nextErrors); setMessage('')
    if (Object.keys(nextErrors).length) return
    setSubmitting(true)
    try {
      const result = await register(fullName.trim(), email.trim(), password, confirmation)
      setRegistered(true); setMessage(result.message)
    } catch (error) { setMessage(error instanceof AuthApiError ? error.message : 'Something went wrong. Please try again.') } finally { setSubmitting(false) }
  }

  async function resend() {
    setSubmitting(true)
    try { setMessage((await resendVerification(email.trim())).message) } catch (error) { setMessage(error instanceof AuthApiError ? error.message : 'Something went wrong. Please try again.') } finally { setSubmitting(false) }
  }

  return <AuthLayout variant="register" onHome={onHome}><div className="auth-heading"><p>Begin your journey</p><h1>Let's begin something<br /><i>beautiful.</i></h1><span>Create your CoterieAI account and begin planning your wedding, together.</span></div>{registered ? <div className="verification-card"><h2>Check your inbox.</h2><p>{message}</p><button className="auth-submit" onClick={resend} disabled={submitting}>{submitting ? 'Sending...' : 'Resend verification email'}</button><p className="auth-switch">Already verified? <button type="button" onClick={onLogin}>Sign in</button></p></div> : <form className="auth-form" onSubmit={submit} noValidate><label className="auth-field" htmlFor="register-name"><span>Full name</span><input id="register-name" value={fullName} onChange={(event) => setFullName(event.target.value)} autoComplete="name" placeholder="Enter your full name" aria-invalid={Boolean(errors.fullName)} aria-describedby={errors.fullName ? 'register-name-error' : undefined} />{errors.fullName && <small id="register-name-error" role="alert">{errors.fullName}</small>}</label><label className="auth-field" htmlFor="register-email"><span>Email address</span><input id="register-email" type="email" value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="email" placeholder="Enter your email address" aria-invalid={Boolean(errors.email)} aria-describedby={errors.email ? 'register-email-error' : undefined} />{errors.email && <small id="register-email-error" role="alert">{errors.email}</small>}</label><PasswordField id="register-password" label="Password" value={password} onChange={setPassword} autoComplete="new-password" placeholder="Create a password" error={errors.password} /><p className="password-help">At least 8 characters. No mandatory character classes.</p><PasswordField id="register-confirmation" label="Confirm password" value={confirmation} onChange={setConfirmation} autoComplete="new-password" placeholder="Confirm your password" error={errors.confirmation} /><button className="auth-submit" disabled={submitting}>{submitting ? 'Creating account...' : 'Create my account'}</button>{message && <p className="auth-message" role="status">{message}</p>}</form>}<p className="auth-switch">Already have an account? <button type="button" onClick={onLogin}>Sign in</button></p></AuthLayout>
}

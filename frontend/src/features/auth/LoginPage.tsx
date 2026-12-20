import { useState } from 'react'
import type { FormEvent } from 'react'
import { AuthLayout } from './components/AuthLayout'
import { PasswordField } from './components/PasswordField'
import { AuthApiError, login, resendVerification, type LoginData } from './authApi'
import { validateLogin, type FieldErrors } from './validation'

interface LoginPageProps { onRegister: () => void; onHome: () => void; onAuthenticated?: (result: LoginData) => void }

export function LoginPage({ onRegister, onHome, onAuthenticated }: LoginPageProps) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [errors, setErrors] = useState<FieldErrors>({})
  const [message, setMessage] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [resending, setResending] = useState(false)
  const [needsVerification, setNeedsVerification] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const nextErrors = validateLogin(email, password)
    setErrors(nextErrors); setMessage(''); setNeedsVerification(false)
    if (Object.keys(nextErrors).length) return
    setSubmitting(true)
    try {
      const result = await login(email.trim(), password)
      setMessage(`Welcome back, ${result.user.full_name}. Your workspace is ready.`)
      onAuthenticated?.(result)
    } catch (error) {
      setMessage(error instanceof AuthApiError ? error.message : 'Something went wrong. Please try again.')
      setNeedsVerification(error instanceof AuthApiError && error.code === 'EMAIL_NOT_VERIFIED')
    } finally { setSubmitting(false) }
  }

  async function resend() {
    setResending(true)
    try {
      setMessage((await resendVerification(email.trim())).message)
    } catch (error) {
      setMessage(error instanceof AuthApiError ? error.message : 'Something went wrong. Please try again.')
    } finally { setResending(false) }
  }

  return <AuthLayout variant="login" onHome={onHome}><div className="auth-heading"><p>Your wedding workspace</p><h1>Welcome back.</h1><span>Your beautiful beginning awaits. Sign in to continue planning your wedding.</span></div><form className="auth-form" onSubmit={submit} noValidate><label className="auth-field" htmlFor="login-email"><span>Email address</span><input id="login-email" type="email" value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="email" placeholder="Enter your email address" aria-invalid={Boolean(errors.email)} aria-describedby={errors.email ? 'login-email-error' : undefined} />{errors.email && <small id="login-email-error" role="alert">{errors.email}</small>}</label><div className="password-heading"><span>Password</span><a href="#/forgot-password">Forgot password?</a></div><PasswordField id="login-password" label="" value={password} onChange={setPassword} autoComplete="current-password" placeholder="Enter your password" error={errors.password} /><button className="auth-submit" disabled={submitting}>{submitting ? 'Signing in...' : 'Sign in'}</button>{message && <p className="auth-message" role="status">{message}</p>}{needsVerification && <button type="button" className="auth-submit" onClick={resend} disabled={resending}>{resending ? 'Sending...' : 'Resend verification email'}</button>}</form><p className="auth-switch">New to CoterieAI? <button type="button" onClick={onRegister}>Create an account</button></p></AuthLayout>
}

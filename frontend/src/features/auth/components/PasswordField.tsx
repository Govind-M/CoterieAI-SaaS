import { useState } from 'react'

interface PasswordFieldProps {
  id: string
  label: string
  value: string
  error?: string
  onChange: (value: string) => void
  autoComplete: string
  placeholder: string
}

export function PasswordField({ id, label, value, error, onChange, autoComplete, placeholder }: PasswordFieldProps) {
  const [shown, setShown] = useState(false)
  return <label className="auth-field" htmlFor={id}>
    <span>{label}</span>
    <div className="password-control">
      <input id={id} type={shown ? 'text' : 'password'} value={value} onChange={(event) => onChange(event.target.value)} autoComplete={autoComplete} placeholder={placeholder} aria-invalid={Boolean(error)} aria-describedby={error ? `${id}-error` : undefined} />
      <button type="button" onClick={() => setShown(!shown)} aria-label={shown ? 'Hide password' : 'Show password'}>{shown ? 'Hide' : 'Show'}</button>
    </div>
    {error && <small id={`${id}-error`} role="alert">{error}</small>}
  </label>
}

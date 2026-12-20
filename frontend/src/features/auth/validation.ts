export type FieldErrors = Record<string, string>

const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

export function validateLogin(email: string, password: string): FieldErrors {
  const errors: FieldErrors = {}
  if (!email.trim()) errors.email = 'Enter your email address.'
  else if (!emailPattern.test(email.trim())) errors.email = 'Enter a valid email address.'
  if (!password) errors.password = 'Enter your password.'
  return errors
}

export function validateRegistration(fullName: string, email: string, password: string, confirmation: string): FieldErrors {
  const errors = validateLogin(email, password)
  if (!fullName.trim()) errors.fullName = 'Enter your full name.'
  else if (fullName.trim().length > 150) errors.fullName = 'Use 150 characters or fewer.'
  if (password && password.length < 8) errors.password = 'Use at least 8 characters.'
  else if (password.length > 128) errors.password = 'Use 128 characters or fewer.'
  if (!confirmation) errors.confirmation = 'Confirm your password.'
  else if (password !== confirmation) errors.confirmation = 'Passwords do not match.'
  return errors
}

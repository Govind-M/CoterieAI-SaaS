import { useEffect, useRef, useState } from 'react'
import { logout, refreshSession, type AuthenticatedUser } from '../auth/authApi'
import { onboardingApi, type DateStatus, type WeddingCreateInput } from './onboardingApi'
import './manualWeddingCreation.css'

type Step = 1 | 2 | 3
type FormState = {
  brideName: string
  groomName: string
  dateStatus: DateStatus
  weddingDate: string
  approximateStartDate: string
  approximateEndDate: string
  locationName: string
  locationAddress: string
  welcomeMessage: string
  description: string
}

const initialForm: FormState = {
  brideName: '',
  groomName: '',
  dateStatus: 'CONFIRMED',
  weddingDate: '',
  approximateStartDate: '',
  approximateEndDate: '',
  locationName: '',
  locationAddress: '',
  welcomeMessage: '',
  description: '',
}

const steps = ['Wedding Essentials', 'Personalise', 'Review & Create']

function initials(name: string) {
  return name.trim().split(/\s+/).slice(0, 2).map(part => part[0]).join('').toUpperCase() || 'CA'
}

function displayDate(value: string) {
  if (!value) return 'Not decided yet'
  return new Intl.DateTimeFormat('en-IN', { day: 'numeric', month: 'long', year: 'numeric' }).format(new Date(`${value}T00:00:00`))
}

function displayWeddingDate(form: FormState) {
  if (form.dateStatus === 'CONFIRMED') return displayDate(form.weddingDate)
  if (form.dateStatus === 'APPROXIMATE') return `${displayDate(form.approximateStartDate)} – ${displayDate(form.approximateEndDate)}`
  return 'Not decided yet'
}

function buildPayload(form: FormState): WeddingCreateInput {
  return {
    bride_name: form.brideName.trim(),
    groom_name: form.groomName.trim(),
    date_status: form.dateStatus,
    wedding_date: form.dateStatus === 'CONFIRMED' ? form.weddingDate : null,
    approximate_start_date: form.dateStatus === 'APPROXIMATE' ? form.approximateStartDate : null,
    approximate_end_date: form.dateStatus === 'APPROXIMATE' ? form.approximateEndDate : null,
    primary_location: {
      name: form.locationName.trim(),
      address: form.locationAddress.trim() || null,
    },
    welcome_message: form.welcomeMessage.trim() || null,
    description: form.description.trim() || null,
  }
}

export function ManualWeddingCreationPage({ onExit, onCreated, onSignIn }: { onExit: () => void; onCreated: () => void; onSignIn: () => void }) {
  const [user, setUser] = useState<AuthenticatedUser>()
  const [step, setStep] = useState<Step>(1)
  const [form, setForm] = useState<FormState>(initialForm)
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [message, setMessage] = useState('')
  const keyRef = useRef<string | null>(null)

  useEffect(() => {
    let active = true
    async function prepare() {
      try {
        const session = await refreshSession()
        const workspace = await onboardingApi.currentWorkspace()
        if (!active) return
        if (!session.user.is_email_verified) { window.location.hash = '#/verify-email-required'; return }
        if (workspace) { onCreated(); return }
        setUser(session.user)
      } catch {
        if (active) onSignIn()
      } finally {
        if (active) setLoading(false)
      }
    }
    void prepare()
    return () => { active = false }
  }, [onCreated, onSignIn])

  function update<K extends keyof FormState>(name: K, value: FormState[K]) {
    keyRef.current = null
    setForm(current => ({ ...current, [name]: value }))
    setErrors(current => ({ ...current, [name]: '' }))
    setMessage('')
  }

  function validateEssentials() {
    const next: Record<string, string> = {}
    if (!form.brideName.trim()) next.brideName = "Bride's name is required."
    if (!form.groomName.trim()) next.groomName = "Groom's name is required."
    if (!form.locationName.trim()) next.locationName = 'Wedding location is required.'
    if (form.dateStatus === 'CONFIRMED' && !form.weddingDate) next.weddingDate = 'Wedding date is required.'
    if (form.dateStatus === 'APPROXIMATE' && !form.approximateStartDate) next.approximateStartDate = 'Start date is required.'
    if (form.dateStatus === 'APPROXIMATE' && !form.approximateEndDate) next.approximateEndDate = 'End date is required.'
    if (form.dateStatus === 'APPROXIMATE' && form.approximateStartDate && form.approximateEndDate && form.approximateStartDate > form.approximateEndDate) next.approximateEndDate = 'End date must be on or after the start date.'
    setErrors(next)
    return Object.keys(next).length === 0
  }

  function continueFromEssentials() {
    if (validateEssentials()) setStep(2)
  }

  function leaveSetup() {
    const changed = JSON.stringify(form) !== JSON.stringify(initialForm)
    if (!changed || window.confirm("Leave wedding setup? Your wedding workspace has not been created yet and your entered information will be discarded.")) onExit()
  }

  async function signOut() {
    await logout()
    onSignIn()
  }

  async function createWorkspace() {
    setSubmitting(true)
    setMessage('')
    try {
      keyRef.current ??= crypto.randomUUID()
      await onboardingApi.createWedding(buildPayload(form), keyRef.current)
      onCreated()
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'We could not create your wedding workspace. Please try again.')
    } finally {
      setSubmitting(false)
    }
  }

  if (loading) return <main className="gateway-status" aria-live="polite"><span className="gateway-loader" />Preparing wedding creation…</main>

  const title = form.brideName || form.groomName ? `${form.brideName || 'Bride'} & ${form.groomName || 'Groom'}’s Wedding` : 'Your wedding workspace'

  return <div className="manual-wedding-page">
    <header className="manual-wedding-header"><a className="gateway-logo" href="#/welcome">coterie<span>AI</span></a><div className="manual-account"><span>{initials(user?.full_name || '')}</span><strong>{user?.full_name || 'Account'}</strong><button onClick={signOut}>Sign out</button></div></header>
    <main className="manual-wedding-main">
      <button className="manual-back-options" onClick={leaveSetup}>← Back to setup options</button>
      <nav className="manual-progress" aria-label="Wedding setup progress">
        {steps.map((name, index) => { const number = index + 1; const complete = number < step; const active = number === step; return <div className="manual-progress-item" key={name}><div className={`manual-progress-label ${active ? 'is-active' : ''} ${complete ? 'is-complete' : ''}`}><span>{complete ? '✓' : number}</span><strong>{name}</strong></div>{number < 3 && <i className={complete ? 'is-complete' : ''} />}</div> })}
      </nav>
      <p className="manual-step-count">Step {step} of 3</p>
      {step === 1 && <EssentialsStep form={form} errors={errors} update={update} onContinue={continueFromEssentials} />}
      {step === 2 && <PersonaliseStep form={form} update={update} onBack={() => setStep(1)} onContinue={() => setStep(3)} />}
      {step === 3 && <ReviewStep form={form} title={title} onEdit={setStep} onBack={() => setStep(2)} onCreate={createWorkspace} submitting={submitting} message={message} />}
    </main>
    <footer className="manual-wedding-footer">Every detail. One beautiful beginning.</footer>
  </div>
}

function Chapter({ eyebrow, title, children }: { eyebrow: string; title: string; children: React.ReactNode }) {
  return <><section className="manual-chapter"><p>{eyebrow}</p><h1>{title}</h1>{children}</section></>
}

function EssentialsStep({ form, errors, update, onContinue }: { form: FormState; errors: Record<string, string>; update: <K extends keyof FormState>(name: K, value: FormState[K]) => void; onContinue: () => void }) {
  return <><Chapter eyebrow="CHAPTER ONE — THE ESSENTIALS" title="Every story has a beginning."><span>Let’s start with a few details about the beautiful celebration ahead.</span></Chapter><section className="manual-card"><header><h2>Tell us about the wedding</h2><p>Start with the essentials. You can always update these details later.</p></header><div className="manual-form-grid"><Field label="Bride's name" error={errors.brideName}><input value={form.brideName} onChange={event => update('brideName', event.target.value)} autoComplete="name" placeholder="Enter bride’s name" /></Field><Field label="Groom's name" error={errors.groomName}><input value={form.groomName} onChange={event => update('groomName', event.target.value)} autoComplete="name" placeholder="Enter groom’s name" /></Field><Field label="Wedding date status"><select value={form.dateStatus} onChange={event => update('dateStatus', event.target.value as DateStatus)}><option value="CONFIRMED">Confirmed date</option><option value="APPROXIMATE">Approximate dates</option><option value="UNDECIDED">Not decided yet</option></select></Field><Field label="Wedding city / location" error={errors.locationName}><input value={form.locationName} onChange={event => update('locationName', event.target.value)} placeholder="Enter city or location" /></Field>{form.dateStatus === 'CONFIRMED' && <Field label="Wedding date" error={errors.weddingDate}><input type="date" value={form.weddingDate} onChange={event => update('weddingDate', event.target.value)} /></Field>}{form.dateStatus === 'APPROXIMATE' && <><Field label="Approximate start date" error={errors.approximateStartDate}><input type="date" value={form.approximateStartDate} onChange={event => update('approximateStartDate', event.target.value)} /></Field><Field label="Approximate end date" error={errors.approximateEndDate}><input type="date" value={form.approximateEndDate} onChange={event => update('approximateEndDate', event.target.value)} /></Field></>}<Field label="Location address" optional full><input value={form.locationAddress} onChange={event => update('locationAddress', event.target.value)} placeholder="Venue, area, or address" /></Field></div><footer><p>You can update these details later in your wedding workspace.</p><button className="manual-primary" onClick={onContinue}>Continue <span>→</span></button></footer></section></>
}

function PersonaliseStep({ form, update, onBack, onContinue }: { form: FormState; update: <K extends keyof FormState>(name: K, value: FormState[K]) => void; onBack: () => void; onContinue: () => void }) {
  const title = form.brideName || form.groomName ? `${form.brideName || 'Bride'} & ${form.groomName || 'Groom'}’s Wedding` : 'Your wedding workspace'
  return <><Chapter eyebrow="CHAPTER TWO — PERSONALISE" title="Make it beautifully yours."><span>Give your wedding workspace a personal touch. You can always add or change these details later.</span></Chapter><section className="manual-card"><header><h2>Personalise your workspace</h2><p>Add optional details to make your celebration feel uniquely yours.</p></header><div className="manual-identity"><small>WEDDING IDENTITY</small><strong>{title}</strong><span>Your title is created from the couple names entered in Step 1.</span></div><div className="manual-form-grid"><Field label="Welcome message" optional full><textarea value={form.welcomeMessage} onChange={event => update('welcomeMessage', event.target.value)} maxLength={4000} placeholder="A little something about the celebration..." /></Field><Field label="Wedding description" optional full><textarea value={form.description} onChange={event => update('description', event.target.value)} maxLength={8000} placeholder="Share a few details about your celebration..." /></Field></div><p className="manual-supporting-note">Cover images and couple photographs will be available after media upload support is added to the Wedding Service.</p><footer><button className="manual-text-button" onClick={onBack}>← Back</button><div><button className="manual-text-button" onClick={onContinue}>Skip for now</button><button className="manual-primary" onClick={onContinue}>Continue <span>→</span></button></div></footer></section></>
}

function ReviewStep({ form, title, onEdit, onBack, onCreate, submitting, message }: { form: FormState; title: string; onEdit: (step: Step) => void; onBack: () => void; onCreate: () => void; submitting: boolean; message: string }) {
  return <><Chapter eyebrow="CHAPTER THREE — THE BEGINNING" title="A beautiful beginning awaits."><span>Take a moment to review the wedding details before creating your shared planning workspace.</span></Chapter><section className="manual-card"><div className="manual-preview"><small>WEDDING IDENTITY PREVIEW</small><h2>{title}</h2><p>{form.brideName} & {form.groomName}<b>•</b>{displayWeddingDate(form)}<b>•</b>{form.locationName}</p></div><Summary title="Wedding Essentials" onEdit={() => onEdit(1)}><SummaryItem label="Bride's name" value={form.brideName} /><SummaryItem label="Groom's name" value={form.groomName} /><SummaryItem label="Wedding date" value={displayWeddingDate(form)} /><SummaryItem label="Wedding city / location" value={form.locationName} /></Summary><Summary title="Personalisation" onEdit={() => onEdit(2)}><SummaryItem label="Wedding title" value={title} full /><SummaryItem label="Welcome message" value={form.welcomeMessage || 'Not added yet'} full muted={!form.welcomeMessage} /><SummaryItem label="Wedding description" value={form.description || 'Not added yet'} full muted={!form.description} /></Summary><div className="manual-notice">◈ You’re about to create your shared wedding workspace. You’ll become the first Admin and can invite additional organisers after your workspace is created.</div>{message && <p className="manual-error" role="alert">{message}</p>}<footer><button className="manual-text-button" onClick={onBack}>← Back</button><button className="manual-primary" onClick={onCreate} disabled={submitting}>{submitting ? 'Creating workspace…' : 'Create my wedding workspace'} <span>→</span></button></footer></section></>
}

function Field({ label, error, optional = false, full = false, children }: { label: string; error?: string; optional?: boolean; full?: boolean; children: React.ReactNode }) {
  return <label className={`manual-field ${full ? 'is-full' : ''}`}><span>{label} {!optional && <b>*</b>}{optional && <em>(Optional)</em>}</span>{children}{error && <small role="alert">{error}</small>}</label>
}

function Summary({ title, onEdit, children }: { title: string; onEdit: () => void; children: React.ReactNode }) {
  return <section className="manual-summary"><header><h3>{title}</h3><button onClick={onEdit}>Edit</button></header><div>{children}</div></section>
}

function SummaryItem({ label, value, full = false, muted = false }: { label: string; value: string; full?: boolean; muted?: boolean }) {
  return <p className={full ? 'is-full' : ''}><small>{label}</small><span className={muted ? 'is-muted' : ''}>{value}</span></p>
}

import { useEffect, useRef, useState } from 'react'
import type { AuthenticatedUser } from '../auth/authApi'
import { logout, refreshSession } from '../auth/authApi'
import { onboardingApi, type SetupSession, type Workspace } from './onboardingApi'
import editorialImage from '../../assets/auth-wedding-editorial.png'
import moodboardImage from '../../assets/auth-wedding-editorial-alt.png'
import './welcomeGateway.css'

type GatewayState = 'loading' | 'ready' | 'error'
type Destination = 'manual' | 'ai' | null

function firstName(name: string) { return name.trim().split(/\s+/)[0] || '' }
function initials(name: string) { return name.trim().split(/\s+/).slice(0, 2).map(part => part[0]).join('').toUpperCase() || 'CA' }

function Tick() { return <svg aria-hidden="true" viewBox="0 0 24 24"><path d="m5 12 4.2 4L19 6.5" /></svg> }
function Arrow() { return <span aria-hidden="true" className="gateway-arrow">→</span> }

export function WelcomeGateway({ initialUser, onDashboard, onSignIn }: { initialUser?: AuthenticatedUser; onDashboard: (workspace: Workspace) => void; onSignIn: (replaceHistory?: boolean) => void }) {
  const [state, setState] = useState<GatewayState>('loading')
  const [user, setUser] = useState<AuthenticatedUser | undefined>(initialUser)
  const [menuOpen, setMenuOpen] = useState(false)
  const [destination, setDestination] = useState<Destination>(null)
  const [error, setError] = useState('')
  const active = useRef(true)

  useEffect(() => {
    active.current = true
    async function resolve() {
      setState('loading'); setError('')
      try {
        const organiser = initialUser ?? (await refreshSession()).user
        if (!organiser.is_email_verified) { window.location.hash = '#/verify-email-required'; return }
        const workspace = await onboardingApi.currentWorkspace()
        if (!active.current) return
        if (workspace) { onDashboard(workspace); return }
        setUser(organiser); setState('ready')
      } catch (cause) {
        if (!active.current) return
        const message = cause instanceof Error ? cause.message : 'We could not prepare your welcome page.'
        if (message.includes('session has expired')) { onSignIn(true); return }
        setError(message); setState('error')
      }
    }
    void resolve()
    return () => { active.current = false }
  }, [initialUser, onDashboard, onSignIn])

  async function signOut() { setUser(undefined); await logout(); onSignIn(true) }
  async function beginAi() {
    setDestination('ai'); setError('')
    try {
      const session: SetupSession = await onboardingApi.startOrResumeAiSetup()
      window.location.hash = `#/wedding-setup/${encodeURIComponent(session.id)}`
    } catch (cause) { setDestination(null); setError(cause instanceof Error ? cause.message : 'We could not start your AI setup.') }
  }
  function beginManual() { setDestination('manual'); window.location.hash = '#/wedding-create' }

  if (state === 'loading') return <main className="gateway-status" aria-live="polite"><span className="gateway-loader" />Preparing your wedding space…</main>
  if (state === 'error') return <main className="gateway-status"><section><p className="gateway-kicker">WELCOME TO COTERIEAI</p><h1>Let’s try that again.</h1><p role="alert">{error}</p><button onClick={() => window.location.reload()}>Try again</button><button className="gateway-text-button" onClick={() => onSignIn()}>Sign in again</button></section></main>

  const name = user?.full_name ? firstName(user.full_name) : ''
  const displayName = name ? `Welcome, ${name}.` : 'Welcome to CoterieAI.'
  return <div className="welcome-gateway">
    <header className="gateway-nav"><a className="gateway-logo" href="#/" aria-label="CoterieAI home">coterie<span>AI</span></a><div className="gateway-account"><button aria-expanded={menuOpen} aria-haspopup="menu" onClick={() => setMenuOpen(open => !open)}><span className="gateway-avatar">{initials(user?.full_name || '')}</span><span>{name || 'Account'}</span><span aria-hidden="true" className={menuOpen ? 'is-open' : ''}>⌄</span></button>{menuOpen && <div className="gateway-menu" role="menu"><button role="menuitem" onClick={signOut}>Sign out</button></div>}</div></header>
    <main className="gateway-main">
      <section className="gateway-hero"><p className="gateway-kicker">THE BEGINNING OF SOMETHING BEAUTIFUL</p><h1>{displayName}</h1><p className="gateway-editorial">Your forever starts here.</p><p>Every wedding has a story. Let’s start planning yours, in a way that feels right for you.</p></section>
      <section className="gateway-options" aria-label="Choose how to start planning">
        <article className="gateway-card"><div><img src={editorialImage} alt="An editorial wedding planning notebook and stationery" /><h2><span aria-hidden="true">≡</span> Create your own plan</h2><p>Start from scratch and bring your wedding vision to life, one detail at a time.</p><ul><li><Tick />Complete creative control.</li><li><Tick />Custom events and tasks.</li><li><Tick />Plan at your own pace.</li></ul></div><button className="gateway-outline" onClick={beginManual} disabled={destination !== null}>Start manually <Arrow /></button></article>
        <article className="gateway-card gateway-card--ai"><div><img src={moodboardImage} alt="A curated wedding moodboard with textures and celebration details" /><h2><span aria-hidden="true">✦</span> Plan with CoterieAI</h2><p>Share your vision and let our intelligent assistant help you create a personalised wedding plan.</p><ul><li><Tick />Guided conversation.</li><li><Tick />Personalised planning suggestions.</li><li><Tick />Review and approve your plan.</li></ul><small>AI assistance is optional. You review and approve every suggestion.</small></div><button className="gateway-primary" onClick={beginAi} disabled={destination !== null}>{destination === 'ai' ? 'Preparing your setup…' : <>Start with AI <Arrow /></>}</button></article>
      </section>
      {error && <p className="gateway-action-error" role="alert">{error}</p>}
      <p className="gateway-invitations">Already invited to a wedding? <span>✉</span> <a href="#/invitations">View your invitations <Arrow /></a></p>
    </main>
    <footer>Every detail. One beautiful beginning.</footer>
  </div>
}

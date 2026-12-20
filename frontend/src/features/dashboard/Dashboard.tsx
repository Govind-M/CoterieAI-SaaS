import { useCallback, useEffect, useState } from 'react'
import App from '../../App'
import { LoginPage } from '../auth/LoginPage'
import { WelcomeGateway } from '../onboarding/WelcomeGateway'
import { ManualWeddingCreationPage } from '../onboarding/ManualWeddingCreationPage'
import { WorkspaceDashboard } from './WorkspaceDashboard'
import { InvitationAcceptPage } from '../invitations/InvitationAcceptPage'
import { PendingInvitationsPage } from '../invitations/PendingInvitationsPage'
import { onboardingApi, type Workspace } from '../onboarding/onboardingApi'
import { refreshSession, type LoginData } from '../auth/authApi'
import { GuestInvitationPage } from '../guests/GuestInvitationPage'

export function ApplicationRouter() {
  const [hash, setHash] = useState(window.location.hash)
  const [login, setLogin] = useState<LoginData | undefined>()

  const navigate = useCallback((destination: string, replaceHistory = false) => {
    setHash(destination)
    if (replaceHistory) {
      window.location.replace(destination)
      return
    }
    window.location.hash = destination
  }, [])

  const invitationReturnKey = 'coterie.invitation-return'

  const invitationReturnDestination = useCallback(() => {
    const saved = sessionStorage.getItem(invitationReturnKey)
    return saved?.startsWith('#/organiser-invitations/accept?token=') ? saved : null
  }, [])

  useEffect(() => {
    const change = () => setHash(window.location.hash)
    window.addEventListener('hashchange', change)
    return () => window.removeEventListener('hashchange', change)
  }, [])

  useEffect(() => {
    if (hash && hash !== '#/') return
    let active = true
    async function resumeWorkspace() {
      try {
        const session = await refreshSession()
        const workspace = await onboardingApi.currentWorkspace()
        if (!active) return
        setLogin(session)
        navigate(workspace ? '#/dashboard' : '#/pending-invitations')
      } catch {}
    }
    void resumeWorkspace()
    return () => { active = false }
  }, [hash, navigate])

  const showDashboard = useCallback((_workspace: Workspace) => {
    navigate('#/dashboard')
  }, [navigate])

  const showCreationComplete = useCallback(() => {
    navigate('#/dashboard')
  }, [navigate])

  const showSignIn = useCallback((replaceHistory = false) => {
    setLogin(undefined)
    navigate('#/login', replaceHistory)
  }, [navigate])

  const showDashboardSignIn = useCallback(() => showSignIn(true), [showSignIn])
  const showDashboardWelcome = useCallback(() => navigate('#/welcome'), [navigate])

  const continueAfterLogin = useCallback(async (result: LoginData) => {
    setLogin(result)
    const invitationDestination = invitationReturnDestination()
    if (invitationDestination) {
      navigate(invitationDestination, true)
      return
    }
    try {
      const workspace = await onboardingApi.currentWorkspace()
      navigate(workspace ? '#/dashboard' : '#/pending-invitations')
    } catch {
      navigate('#/pending-invitations')
    }
  }, [invitationReturnDestination, navigate])

  if (hash.startsWith('#/organiser-invitations/accept')) {
    const token = new URLSearchParams(hash.split('?')[1] || '').get('token')
    return <InvitationAcceptPage token={token} onSignIn={() => {
      if (token) sessionStorage.setItem(invitationReturnKey, hash)
      navigate('#/login')
    }} onRegister={() => {
      if (token) sessionStorage.setItem(invitationReturnKey, hash)
      navigate('#/register')
    }} onComplete={async () => {
      sessionStorage.removeItem(invitationReturnKey)
      try {
        const workspace = await onboardingApi.currentWorkspace()
        navigate(workspace ? '#/dashboard' : '#/welcome', true)
      } catch {
        navigate('#/welcome', true)
      }
    }} />
  }

  if (hash.startsWith('#/guest-invitations/')) {
    return <GuestInvitationPage token={hash.slice('#/guest-invitations/'.length) || null} />
  }

  if (hash === '#/pending-invitations') {
    return <PendingInvitationsPage onEmpty={() => navigate('#/welcome', true)} onSignIn={showDashboardSignIn} onAccepted={async () => {
      try {
        const workspace = await onboardingApi.currentWorkspace()
        navigate(workspace ? '#/dashboard' : '#/welcome', true)
      } catch {
        navigate('#/welcome', true)
      }
    }} />
  }

  if (hash === '#/welcome') {
    return <WelcomeGateway initialUser={login?.user} onDashboard={showDashboard} onSignIn={showSignIn} />
  }

  if (hash === '#/login') {
    return <LoginPage onHome={() => { window.location.hash = '#/' }} onRegister={() => { window.location.hash = '#/register' }} onAuthenticated={continueAfterLogin} />
  }

  if (hash === '#/workspace-ready' || hash === '#/dashboard') {
    return <WorkspaceDashboard onSignIn={showDashboardSignIn} onWelcome={showDashboardWelcome} />
  }

  if (hash === '#/wedding-create') {
    return <ManualWeddingCreationPage onExit={() => navigate('#/welcome')} onCreated={showCreationComplete} onSignIn={showSignIn} />
  }

  if (hash.startsWith('#/wedding-setup/')) {
    return <OnboardingBoundary title="Your AI setup is ready" detail="Your private setup session has been created or resumed. The guided conversation interface is the next onboarding phase and is not yet available in this frontend." onBack={() => navigate('#/welcome')} />
  }

  if (hash === '#/invitations') {
    return <OnboardingBoundary title="Wedding invitations" detail="Invitation review requires the existing secure invitation link. Open the invitation email to review and explicitly accept or decline it." onBack={() => navigate('#/welcome')} />
  }

  if (hash === '#/verify-email-required') {
    return <OnboardingBoundary title="Verify your email first" detail="Please use the verification link sent to your inbox before starting or joining a wedding workspace." onBack={showSignIn} action="Return to sign in" />
  }

  return <App />
}

function OnboardingBoundary({ title, detail, onBack, action = 'Back to welcome' }: { title: string; detail: string; onBack: () => void; action?: string }) {
  return <main className="gateway-status"><section><p className="gateway-kicker">COTERIEAI ONBOARDING</p><h1>{title}</h1><p>{detail}</p><button onClick={onBack}>{action}</button></section></main>
}

import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import weddingImage from '../../../assets/auth-wedding-editorial.png'
import alternateWeddingImage from '../../../assets/auth-wedding-editorial-alt.png'

interface AuthLayoutProps {
  children: ReactNode
  variant: 'login' | 'register'
  onHome: () => void
}

export function AuthLayout({ children, variant, onHome }: AuthLayoutProps) {
  const isLogin = variant === 'login'
  const [activeSlide, setActiveSlide] = useState(0)

  useEffect(() => {
    const media = window.matchMedia('(prefers-reduced-motion: reduce)')
    if (media.matches) return
    const interval = window.setInterval(() => setActiveSlide((current) => (current + 1) % 2), 6500)
    return () => window.clearInterval(interval)
  }, [])

  return <main className={`auth-page auth-page--${variant}`}>
    <section className="auth-story" aria-label="CoterieAI welcome">
      <div className="auth-story__slides" aria-hidden="true">
        <img className={activeSlide === 0 ? 'is-active' : ''} src={weddingImage} alt="" />
        <img className={activeSlide === 1 ? 'is-active' : ''} src={alternateWeddingImage} alt="" />
      </div>
      <div className="auth-story__veil" />
      <a className="auth-logo auth-logo--overlay" href="#/" onClick={onHome}>coterie<span>AI</span></a>
      <div className="auth-story__copy"><p>{isLogin ? 'Every detail. One' : 'A lifetime of'}<br /><i>{isLogin ? 'beautiful beginning.' : 'memories.'}</i></p><small>{isLogin ? 'Your wedding planning, beautifully organised.' : 'Make every moment beautifully yours.'}</small></div>
      <small className="auth-story__tag">Plan together. Celebrate together.</small>
    </section>
    <section className="auth-panel">
      <a className="auth-logo auth-logo--panel" href="#/" onClick={onHome}>coterie<span>AI</span></a>
      <button type="button" className="back-home" onClick={onHome}>Back to home</button>
      <div className="auth-form-wrap">{children}</div>
    </section>
  </main>
}
